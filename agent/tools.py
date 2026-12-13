"""
Tool layer for SpecMut-TestAgent.
Provides sandboxed pytest + branch coverage execution, uncovered focal context extraction,
AST mutation feedback, failure triage, and AST-based test-function splitting/merging.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from agent.mutation_engine import ASTMutationEngine, MutationReport


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SUT_DIR = PROJECT_ROOT / "sut"
SPECS_DIR = PROJECT_ROOT / "specs"

SUT_FILES: Dict[str, Tuple[str, str]] = {
    "order_processor": ("order_processor.py", "order_processor_spec.md"),
    "calculator": ("calculator.py", "calculator_spec.md"),
    "next_date": ("next_date.py", "next_date_spec.md"),
}


@dataclass
class TestCaseFailure:
    nodeid: str
    test_name: str
    phase: str  # collection | setup | call | teardown
    category: str  # HARNESS_OR_SYNTAX_ERROR | SPEC_ASSERTION_FAILURE
    exception_type: str
    message: str
    traceback_excerpt: str
    param_index: Optional[int] = None


@dataclass
class ExecutionResult:
    sut_name: str
    syntax_valid: bool
    syntax_error: str = ""
    returncode: int = -1
    collected_count: int = 0
    total_tests: int = 0
    passed_count: int = 0
    failed_count: int = 0
    error_count: int = 0
    skipped_count: int = 0
    xfail_count: int = 0
    xpass_count: int = 0
    passed_names: List[str] = field(default_factory=list)
    skipped_names: List[str] = field(default_factory=list)
    xfail_names: List[str] = field(default_factory=list)
    xpass_names: List[str] = field(default_factory=list)
    failures: List[TestCaseFailure] = field(default_factory=list)
    statement_coverage: float = 0.0
    branch_coverage: float = 0.0
    covered_lines: List[int] = field(default_factory=list)
    missing_lines: List[int] = field(default_factory=list)
    missing_branches: List[List[int]] = field(default_factory=list)
    raw_output: str = ""

    def to_dict(self) -> Dict:
        d = asdict(self)
        return d


def get_sut_path(sut_name: str, sut_dir: Path = SUT_DIR) -> Path:
    if sut_name not in SUT_FILES:
        raise ValueError(f"Unknown SUT '{sut_name}'. Expected one of {list(SUT_FILES.keys())}")
    return sut_dir / SUT_FILES[sut_name][0]


def get_spec_path(sut_name: str) -> Path:
    if sut_name not in SUT_FILES:
        raise ValueError(f"Unknown SUT '{sut_name}'. Expected one of {list(SUT_FILES.keys())}")
    return SPECS_DIR / SUT_FILES[sut_name][1]


def read_source_with_lines(sut_name: str) -> str:
    src = get_sut_path(sut_name).read_text(encoding="utf-8")
    numbered = [f"{i:3d} | {line}" for i, line in enumerate(src.splitlines(), start=1)]
    return "\n".join(numbered)


def read_spec(sut_name: str) -> str:
    return get_spec_path(sut_name).read_text(encoding="utf-8")


def extract_python_code(raw_response: str) -> str:
    """Extract Python source code from an LLM markdown response cleanly."""
    fenced = re.findall(r"```(?:python|py)?\s*\n(.*?)```", raw_response, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        return max(fenced, key=len).strip() + "\n"
    text = raw_response.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:python|py)?\s*\n?", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\n?```\s*$", "", text)
    return text.strip() + "\n"


def check_syntax(code: str) -> Tuple[bool, str]:
    try:
        ast.parse(code)
        return True, ""
    except SyntaxError as exc:
        return False, f"SyntaxError at line {exc.lineno}, col {exc.offset}: {exc.msg}"


def _classify_failure(phase: str, exc_type: str, longrepr: str) -> str:
    if phase in ("collection", "setup"):
        return "HARNESS_OR_SYNTAX_ERROR"
    harness_types = (
        "SyntaxError",
        "IndentationError",
        "ImportError",
        "ModuleNotFoundError",
        "NameError",
        "AttributeError",
    )
    if exc_type in harness_types:
        return "HARNESS_OR_SYNTAX_ERROR"
    if exc_type == "TypeError" and ("positional argument" in longrepr or "unexpected keyword" in longrepr):
        return "HARNESS_OR_SYNTAX_ERROR"
    return "SPEC_ASSERTION_FAILURE"


def run_pytest_coverage(
    test_code: str,
    sut_name: str,
    sut_dir: Path = SUT_DIR,
    timeout_sec: float = 30.0,
    runxfail: bool = False,
) -> ExecutionResult:
    """
    Execute a pytest test suite against the target SUT in an isolated temporary workspace
    with branch coverage instrumentation.
    """
    ok_syn, syn_err = check_syntax(test_code)
    if not ok_syn:
        return ExecutionResult(
            sut_name=sut_name,
            syntax_valid=False,
            syntax_error=syn_err,
            error_count=1,
            failures=[
                TestCaseFailure(
                    nodeid="test_generated.py",
                    test_name="<syntax>",
                    phase="collection",
                    category="HARNESS_OR_SYNTAX_ERROR",
                    exception_type="SyntaxError",
                    message=syn_err,
                    traceback_excerpt=syn_err,
                )
            ],
        )

    sut_path = get_sut_path(sut_name, sut_dir=sut_dir)
    tmp_dir = Path(tempfile.mkdtemp(prefix=f"specmut_exec_{sut_name}_"))
    try:
        sut_pkg = tmp_dir / "sut"
        sut_pkg.mkdir(parents=True, exist_ok=True)
        (sut_pkg / "__init__.py").write_text("", encoding="utf-8")
        shutil.copy2(sut_path, sut_pkg / sut_path.name)

        test_file = tmp_dir / f"test_{sut_name}.py"
        test_file.write_text(test_code, encoding="utf-8")

        runner = tmp_dir / "_exec_runner.py"
        pytest_args = "['-q', '--tb=short', '--runxfail', " + f"'test_{sut_name}.py']" if runxfail else f"['-q', '--tb=short', 'test_{sut_name}.py']"
        runner.write_text(
            "import json, sys, pytest\n"
            "import coverage\n"
            "\n"
            "class OutcomeCollector:\n"
            "    def __init__(self):\n"
            "        self.collected = 0\n"
            "        self.param_indices = {}\n"
            "        self.passed = []\n"
            "        self.skipped = []\n"
            "        self.xfail = []\n"
            "        self.xpass = []\n"
            "        self.failures = []\n"
            "    def pytest_collection_modifyitems(self, items):\n"
            "        self.collected = len(items)\n"
            "        for it in items:\n"
            "            cs = getattr(it, 'callspec', None)\n"
            "            if cs is not None and getattr(cs, 'indices', None):\n"
            "                vals = list(cs.indices.values())\n"
            "                if vals and len(set(vals)) == 1:\n"
            "                    self.param_indices[it.nodeid] = int(vals[0])\n"
            "    def pytest_collectreport(self, report):\n"
            "        if report.failed:\n"
            "            self.failures.append({\n"
            "                'nodeid': report.nodeid or 'collection',\n"
            "                'test_name': report.nodeid or 'collection',\n"
            "                'phase': 'collection',\n"
            "                'exc_type': 'CollectionError',\n"
            "                'message': str(report.longrepr)[:400],\n"
            "                'traceback': str(report.longrepr)[-1200:],\n"
            "                'param_index': None,\n"
            "            })\n"
            "    def pytest_runtest_logreport(self, report):\n"
            "        wasxfail = getattr(report, 'wasxfail', None) is not None\n"
            "        if report.when == 'call':\n"
            "            if wasxfail:\n"
            "                if report.skipped:\n"
            "                    self.xfail.append(report.nodeid)\n"
            "                elif report.passed:\n"
            "                    self.xpass.append(report.nodeid)\n"
            "                elif report.failed:\n"
            "                    self.xpass.append(report.nodeid)\n"
            "                    lr = str(report.longrepr)\n"
            "                    self.failures.append({\n"
            "                        'nodeid': report.nodeid,\n"
            "                        'test_name': report.nodeid.split('::')[-1],\n"
            "                        'phase': 'call',\n"
            "                        'exc_type': 'XPassStrict',\n"
            "                        'message': lr.splitlines()[-1][:400] if lr else 'XPASS(strict)',\n"
            "                        'traceback': lr[-1200:],\n"
            "                        'param_index': self.param_indices.get(report.nodeid),\n"
            "                    })\n"
            "            elif report.skipped:\n"
            "                self.skipped.append(report.nodeid)\n"
            "            elif report.passed:\n"
            "                self.passed.append(report.nodeid)\n"
            "            elif report.failed:\n"
            "                exc_type = ''\n"
            "                msg = ''\n"
            "                lr = str(report.longrepr)\n"
            "                if hasattr(report.longrepr, 'reprcrash') and report.longrepr.reprcrash:\n"
            "                    msg = report.longrepr.reprcrash.message\n"
            "                for line in reversed(lr.splitlines()):\n"
            "                    if line.startswith('E   '):\n"
            "                        cand = line[4:].split(':', 1)[0].strip()\n"
            "                        if cand.isidentifier():\n"
            "                            exc_type = cand\n"
            "                            break\n"
            "                if not exc_type:\n"
            "                    exc_type = 'AssertionError' if 'AssertionError' in lr else 'RuntimeError'\n"
            "                self.failures.append({\n"
            "                    'nodeid': report.nodeid,\n"
            "                    'test_name': report.nodeid.split('::')[-1],\n"
            "                    'phase': 'call',\n"
            "                    'exc_type': exc_type,\n"
            "                    'message': msg[:400] if msg else lr.splitlines()[-1][:400],\n"
            "                    'traceback': lr[-1200:],\n"
            "                    'param_index': self.param_indices.get(report.nodeid),\n"
            "                })\n"
            "        elif report.when == 'setup' and report.skipped:\n"
            "            if wasxfail:\n"
            "                self.xfail.append(report.nodeid)\n"
            "            else:\n"
            "                self.skipped.append(report.nodeid)\n"
            "        elif report.when in ('setup', 'teardown') and report.failed:\n"
            "            lr = str(report.longrepr)\n"
            "            self.failures.append({\n"
            "                'nodeid': report.nodeid,\n"
            "                'test_name': report.nodeid.split('::')[-1],\n"
            "                'phase': report.when,\n"
            "                'exc_type': 'FixtureOrSetupError',\n"
            "                'message': lr.splitlines()[-1][:400] if lr else 'Setup error',\n"
            "                'traceback': lr[-1200:],\n"
            "                'param_index': self.param_indices.get(report.nodeid),\n"
            "            })\n"
            "\n"
            f"cov = coverage.Coverage(branch=True, source=['sut'])\n"
            "cov.start()\n"
            "collector = OutcomeCollector()\n"
            f"rc = pytest.main({pytest_args}, plugins=[collector])\n"
            "cov.stop()\n"
            "cov.save()\n"
            "cov.json_report(outfile='cov.json')\n"
            "with open('results.json', 'w', encoding='utf-8') as f:\n"
            "    json.dump({'rc': rc, 'collected': collector.collected, 'passed': collector.passed, 'skipped': collector.skipped, 'xfail': collector.xfail, 'xpass': collector.xpass, 'failures': collector.failures}, f)\n",
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["PYTHONPATH"] = str(tmp_dir)
        proc = subprocess.run(
            [sys.executable, str(runner)],
            cwd=str(tmp_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            check=False,
        )
        raw_out = (proc.stdout + "\n" + proc.stderr).strip()

        res_file = tmp_dir / "results.json"
        if not res_file.exists():
            return ExecutionResult(
                sut_name=sut_name,
                syntax_valid=True,
                returncode=proc.returncode,
                raw_output=raw_out[-2000:],
                failures=[
                    TestCaseFailure(
                        nodeid="runner",
                        test_name="<runner>",
                        phase="collection",
                        category="HARNESS_OR_SYNTAX_ERROR",
                        exception_type="RunnerFailure",
                        message="Pytest runner failed to emit results.",
                        traceback_excerpt=raw_out[-1200:],
                    )
                ],
            )

        data = json.loads(res_file.read_text(encoding="utf-8"))
        passed = list(dict.fromkeys(data.get("passed", [])))
        skipped = list(dict.fromkeys(data.get("skipped", [])))
        xfail = list(dict.fromkeys(data.get("xfail", [])))
        xpass = list(dict.fromkeys(data.get("xpass", [])))
        collected_count = int(data.get("collected", 0))
        failures: List[TestCaseFailure] = []
        failed_call_count = 0
        error_count = 0
        for item in data.get("failures", []):
            cat = _classify_failure(item["phase"], item["exc_type"], item["traceback"])
            if item["phase"] == "call" and cat == "SPEC_ASSERTION_FAILURE":
                failed_call_count += 1
            elif item["phase"] == "call":
                failed_call_count += 1
            else:
                error_count += 1
            failures.append(
                TestCaseFailure(
                    nodeid=item["nodeid"],
                    test_name=item["test_name"],
                    phase=item["phase"],
                    category=cat,
                    exception_type=item["exc_type"],
                    message=item["message"],
                    traceback_excerpt=item["traceback"],
                    param_index=item.get("param_index"),
                )
            )

        stmt_cov = 0.0
        branch_cov = 0.0
        covered_lines: List[int] = []
        missing_lines: List[int] = []
        missing_branches: List[List[int]] = []

        cov_file = tmp_dir / "cov.json"
        if cov_file.exists():
            cov_data = json.loads(cov_file.read_text(encoding="utf-8"))
            files_map = cov_data.get("files", {})
            target_entry = None
            for fkey, fval in files_map.items():
                if fkey.endswith(sut_path.name):
                    target_entry = fval
                    break
            if target_entry:
                summary = target_entry.get("summary", {})
                num_stmts = summary.get("num_statements", 0)
                cov_stmts = summary.get("covered_lines", 0)
                num_branches = summary.get("num_branches", 0)
                cov_branches = summary.get("covered_branches", 0)
                stmt_cov = round(100.0 * cov_stmts / num_stmts, 2) if num_stmts else 100.0
                branch_cov = round(100.0 * cov_branches / num_branches, 2) if num_branches else 100.0
                covered_lines = target_entry.get("executed_lines", [])
                missing_lines = target_entry.get("missing_lines", [])
                missing_branches = target_entry.get("missing_branches", [])

        observed_total = len(passed) + failed_call_count + len(skipped) + len(xfail) + len(xpass)
        total_tests = max(collected_count, observed_total) if collected_count > 0 else observed_total
        return ExecutionResult(
            sut_name=sut_name,
            syntax_valid=True,
            returncode=int(data.get("rc", proc.returncode)),
            collected_count=collected_count,
            total_tests=total_tests,
            passed_count=len(passed),
            failed_count=failed_call_count,
            error_count=error_count,
            skipped_count=len(skipped),
            xfail_count=len(xfail),
            xpass_count=len(xpass),
            passed_names=[p.split("::")[-1] for p in passed],
            skipped_names=[s.split("::")[-1] for s in skipped],
            xfail_names=[x.split("::")[-1] for x in xfail],
            xpass_names=[x.split("::")[-1] for x in xpass],
            failures=failures,
            statement_coverage=stmt_cov,
            branch_coverage=branch_cov,
            covered_lines=covered_lines,
            missing_lines=missing_lines,
            missing_branches=missing_branches,
            raw_output=raw_out[-2500:],
        )
    except subprocess.TimeoutExpired:
        return ExecutionResult(
            sut_name=sut_name,
            syntax_valid=True,
            returncode=-1,
            failures=[
                TestCaseFailure(
                    nodeid="timeout",
                    test_name="<timeout>",
                    phase="call",
                    category="HARNESS_OR_SYNTAX_ERROR",
                    exception_type="TimeoutExpired",
                    message=f"Test execution timed out after {timeout_sec}s.",
                    traceback_excerpt="",
                )
            ],
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def extract_uncovered_context(
    sut_name: str,
    missing_lines: List[int],
    missing_branches: List[List[int]],
    context_radius: int = 4,
) -> str:
    """Extract focused source code windows around uncovered lines and branches."""
    if not missing_lines and not missing_branches:
        return "All statements and branches are covered."

    lines = get_sut_path(sut_name).read_text(encoding="utf-8").splitlines()
    focus_lines = set(missing_lines)
    for br in missing_branches:
        if br and br[0] > 0:
            focus_lines.add(br[0])

    show_lines = set()
    for ln in focus_lines:
        for d in range(-context_radius, context_radius + 1):
            cand = ln + d
            if 1 <= cand <= len(lines):
                show_lines.add(cand)

    sorted_show = sorted(show_lines)
    out: List[str] = []
    prev = None
    for ln in sorted_show:
        if prev is not None and ln > prev + 1:
            out.append("    ...")
        marker = ">>" if ln in focus_lines else "  "
        out.append(f"{marker} {ln:3d} | {lines[ln - 1]}")
        prev = ln

    if missing_branches:
        br_desc = ", ".join(f"{b[0]}->{b[1]}" for b in missing_branches[:12])
        out.append(f"\nMissing branch arcs (from_line->to_line): {br_desc}")
    return "\n".join(out)


def run_mutation_feedback(
    test_code: str,
    sut_name: str,
    sut_dir: Path = SUT_DIR,
    max_mutants: int = 80,
) -> MutationReport:
    engine = ASTMutationEngine(max_mutants=max_mutants)
    return engine.evaluate(get_sut_path(sut_name, sut_dir=sut_dir), test_code, sut_name=sut_name)


def split_test_functions(test_code: str) -> Tuple[str, Dict[str, str]]:
    """
    Parse a pytest module into (header_and_helpers, {test_func_name: source_code}).
    Preserves all non-test top-level statements (imports, fixtures, constants, helper
    functions/classes) even when defined between or after test functions, while isolating
    `test_*` functions cleanly for Oracle Guard and final suite reassembly.
    """
    tree = ast.parse(test_code)
    lines = test_code.splitlines(keepends=True)
    header_blocks: List[str] = []
    funcs: Dict[str, str] = {}

    if tree.body:
        first_node = tree.body[0]
        first_start = min((d.lineno - 1 for d in getattr(first_node, "decorator_list", [])), default=first_node.lineno - 1)
        leading = "".join(lines[:first_start]).strip()
        if leading:
            header_blocks.append(leading)

    for node in tree.body:
        start = node.lineno - 1
        decs = getattr(node, "decorator_list", None)
        if decs:
            start = min(d.lineno - 1 for d in decs)
        end = node.end_lineno
        snippet = "".join(lines[start:end])
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            funcs[node.name] = snippet
        else:
            if snippet.strip():
                header_blocks.append(snippet.rstrip())

    if not funcs:
        return test_code, {}
    header = "\n\n".join(b.rstrip() for b in header_blocks if b.strip())
    return (header + "\n\n") if header else "", funcs


def assemble_test_module(header: str, funcs: Dict[str, str]) -> str:
    body = "\n\n".join(code.strip() for code in funcs.values() if code.strip())
    return (header.rstrip() + "\n\n" + body).strip() + "\n"


def _extract_attr_assert_names(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> Tuple[Set[str], bool]:
    """
    Collect object attribute names directly asserted on (e.g., `assert obj.attr == ...`)
    and whether the function asserts on any non-attribute expression / pytest.raises / return call.
    """
    asserted_attrs: Set[str] = set()
    has_non_attr_oracle = False
    for node in ast.walk(func_node):
        if isinstance(node, ast.With):
            for item in node.items:
                if "raises" in ast.unparse(item.context_expr):
                    has_non_attr_oracle = True
        elif isinstance(node, ast.Assert):
            direct_attrs: Set[str] = set()
            calls_in_assert = False
            for sub in ast.walk(node.test):
                if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id != "pytest":
                    direct_attrs.add(sub.attr)
                elif isinstance(sub, ast.Call):
                    func = sub.func
                    is_pytest_approx = (
                        isinstance(func, ast.Attribute)
                        and isinstance(func.value, ast.Name)
                        and func.value.id == "pytest"
                        and func.attr == "approx"
                    )
                    if not is_pytest_approx:
                        calls_in_assert = True
            if direct_attrs and not calls_in_assert:
                asserted_attrs.update(direct_attrs)
            else:
                has_non_attr_oracle = True
    return asserted_attrs, has_non_attr_oracle


def identify_passing_whitewash_risks(passing_code: str, quarantined_sources: List[str]) -> List[Dict]:
    """
    Identify high-risk passing tests that assert solely on internal object state attributes
    after invoking SUT methods exercised by quarantined SUT_DEFECT tests.
    Never reads reference fixes or bug catalogs; operates purely on static AST structure.
    """
    if not passing_code.strip() or not quarantined_sources:
        return []

    quarantined_methods: Set[str] = set()
    for q_src in quarantined_sources:
        try:
            qt = ast.parse(q_src)
        except SyntaxError:
            continue
        for node in ast.walk(qt):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if not (isinstance(node.func.value, ast.Name) and node.func.value.id == "pytest"):
                    quarantined_methods.add(node.func.attr)

    if not quarantined_methods:
        return []

    try:
        mod = ast.parse(passing_code)
    except SyntaxError:
        return []

    candidates: List[Dict] = []
    for node in mod.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith("test_"):
            continue
        called_methods: Set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                if not (isinstance(sub.func.value, ast.Name) and sub.func.value.id == "pytest"):
                    called_methods.add(sub.func.attr)
        shared_methods = sorted(called_methods & quarantined_methods)
        if not shared_methods:
            continue
        asserted_attrs, has_non_attr_oracle = _extract_attr_assert_names(node)
        if asserted_attrs and not has_non_attr_oracle:
            candidates.append(
                {
                    "test_name": node.name,
                    "shared_methods": shared_methods,
                    "asserted_attrs": sorted(asserted_attrs),
                    "reason": (
                        f"Asserts solely on internal state attribute(s) {sorted(asserted_attrs)} "
                        f"after calling quarantined defect-adjacent method(s) {shared_methods} "
                        f"without an end-to-end return oracle."
                    ),
                }
            )
    return candidates
