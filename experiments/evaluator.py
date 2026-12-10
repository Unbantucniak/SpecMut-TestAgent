"""
Objective Ground-Truth Evaluator for Test Suites.
Evaluates any pytest file on:
  1. Execution stats, Statement Coverage %, Branch Coverage % (on buggy SUT)
  2. Mutation Score % (on buggy SUT, using passing-test-only kill semantics)
  3. 2x2 Bug Classification using benchmarks/reference_fixed/ + single-bug-fix patches:
       - TP (True Positive bug detector): fails on buggy SUT AND passes on fixed reference
         -> attributed to exact bug_id(s) via single-bug isolation!
       - FP (False Positive / hallucinated assertion / harness error): fails on BOTH buggy & fixed
       - Whitewashed (Bug-Locking Test): passes on buggy SUT AND fails on fixed reference
       - TN (Valid Regression Test): passes on BOTH buggy & fixed
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Set, Tuple

from agent.mutation_engine import ASTMutationEngine
from agent.tools import SUT_DIR, SUT_FILES, get_sut_path, run_pytest_coverage
from benchmarks.bug_catalog import BUG_CATALOG


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REF_FIXED_DIR = PROJECT_ROOT / "benchmarks" / "reference_fixed"


@dataclass
class EvaluationReport:
    sut_name: str
    suite_label: str
    syntax_valid: bool
    total_tests: int
    passed_on_buggy: int
    failed_on_buggy: int
    error_count: int
    executable_rate: float
    statement_coverage: float
    branch_coverage: float
    mutation_score: float
    mutants_killed: int
    mutants_total: int
    detected_bug_ids: List[str] = field(default_factory=list)
    total_known_bugs: int = 0
    bug_recall: float = 0.0
    tp_test_count: int = 0
    fp_test_count: int = 0
    whitewashed_test_count: int = 0
    tn_test_count: int = 0
    tp_details: List[Dict] = field(default_factory=list)
    fp_nodes: List[str] = field(default_factory=list)
    whitewashed_nodes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)


def _collect_node_outcomes_on_source(
    sut_filename: str, sut_source: str, test_code: str, timeout_sec: float = 25.0
) -> Tuple[Set[str], Set[str]]:
    """Run pytest against arbitrary SUT source text; return (passed_nodeids, failed_or_error_nodeids)."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="eval_sut_"))
    try:
        sut_pkg = tmp_dir / "sut"
        sut_pkg.mkdir(parents=True, exist_ok=True)
        (sut_pkg / "__init__.py").write_text("", encoding="utf-8")
        (sut_pkg / sut_filename).write_text(sut_source, encoding="utf-8")
        (tmp_dir / "test_eval.py").write_text(test_code, encoding="utf-8")
        runner = tmp_dir / "_eval_runner.py"
        runner.write_text(
            "import json, pytest\n"
            "class C:\n"
            "    def __init__(self):\n"
            "        self.p, self.f = [], []\n"
            "    def pytest_collectreport(self, report):\n"
            "        if report.failed:\n"
            "            self.f.append(report.nodeid or 'collection')\n"
            "    def pytest_runtest_logreport(self, report):\n"
            "        if report.when == 'call':\n"
            "            if report.passed:\n"
            "                self.p.append(report.nodeid)\n"
            "            elif report.failed:\n"
            "                self.f.append(report.nodeid)\n"
            "        elif report.when in ('setup', 'teardown') and report.failed:\n"
            "            self.f.append(report.nodeid)\n"
            "c = C()\n"
            "pytest.main(['-q', '--tb=no', 'test_eval.py'], plugins=[c])\n"
            "with open('out.json', 'w', encoding='utf-8') as f:\n"
            "    json.dump({'p': c.p, 'f': c.f}, f)\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(tmp_dir)
        subprocess.run(
            [sys.executable, str(runner)],
            cwd=str(tmp_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_sec,
            check=False,
        )
        out = tmp_dir / "out.json"
        if not out.exists():
            return set(), set()
        d = json.loads(out.read_text(encoding="utf-8"))
        p = set(d.get("p", []))
        f = set(d.get("f", []))
        return p - f, f
    except Exception:
        return set(), set()
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def evaluate_test_suite(
    test_path: Path,
    sut_name: str,
    suite_label: str,
    mutation_budget: int = 80,
) -> EvaluationReport:
    test_code = Path(test_path).read_text(encoding="utf-8")
    sut_filename = SUT_FILES[sut_name][0]
    buggy_path = get_sut_path(sut_name, sut_dir=SUT_DIR)
    fixed_path = get_sut_path(sut_name, sut_dir=REF_FIXED_DIR)
    buggy_src = buggy_path.read_text(encoding="utf-8")
    fixed_src = fixed_path.read_text(encoding="utf-8")

    # 1. Execution + branch coverage on buggy SUT
    exec_res = run_pytest_coverage(test_code, sut_name, sut_dir=SUT_DIR)
    if not exec_res.syntax_valid or exec_res.total_tests == 0:
        bugs = BUG_CATALOG[sut_name]
        return EvaluationReport(
            sut_name=sut_name,
            suite_label=suite_label,
            syntax_valid=exec_res.syntax_valid,
            total_tests=exec_res.total_tests,
            passed_on_buggy=exec_res.passed_count,
            failed_on_buggy=exec_res.failed_count,
            error_count=exec_res.error_count,
            executable_rate=0.0,
            statement_coverage=0.0,
            branch_coverage=0.0,
            mutation_score=0.0,
            mutants_killed=0,
            mutants_total=0,
            total_known_bugs=len(bugs),
        )

    # 2. Mutation score on buggy SUT (strictly using passing tests)
    mut_engine = ASTMutationEngine(max_mutants=mutation_budget)
    mut_rep = mut_engine.evaluate(buggy_path, test_code, sut_name=sut_name)

    # 3. Node-level outcomes on buggy vs fixed reference
    buggy_pass, buggy_fail = _collect_node_outcomes_on_source(sut_filename, buggy_src, test_code)
    fixed_pass, fixed_fail = _collect_node_outcomes_on_source(sut_filename, fixed_src, test_code)

    tp_nodes = sorted(buggy_fail & fixed_pass)
    fp_nodes = sorted(buggy_fail & fixed_fail)
    whitewashed_nodes = sorted(buggy_pass & fixed_fail)
    tn_nodes = sorted(buggy_pass & fixed_pass)

    # 4. Single-bug-patch attribution for every TP node
    bugs = BUG_CATALOG[sut_name]
    detected_bugs: Set[str] = set()
    tp_details: List[Dict] = []
    if tp_nodes:
        single_patch_passing: Dict[str, Set[str]] = {}
        for b in bugs:
            patched_src = b.patch_fn(buggy_src)
            p_set, _ = _collect_node_outcomes_on_source(sut_filename, patched_src, test_code)
            single_patch_passing[b.bug_id] = p_set

        for node in tp_nodes:
            matched = [b.bug_id for b in bugs if node in single_patch_passing[b.bug_id]]
            for bid in matched:
                detected_bugs.add(bid)
            tp_details.append({"nodeid": node, "attributed_bugs": matched})

    total_n = len(buggy_pass | buggy_fail)
    non_harness_errors = sum(1 for f in exec_res.failures if f.category == "HARNESS_OR_SYNTAX_ERROR")
    exec_rate = round(100.0 * max(0, total_n - non_harness_errors) / total_n, 2) if total_n else 0.0
    recall = round(100.0 * len(detected_bugs) / len(bugs), 2) if bugs else 0.0

    return EvaluationReport(
        sut_name=sut_name,
        suite_label=suite_label,
        syntax_valid=exec_res.syntax_valid,
        total_tests=exec_res.total_tests,
        passed_on_buggy=exec_res.passed_count,
        failed_on_buggy=exec_res.failed_count,
        error_count=exec_res.error_count,
        executable_rate=exec_rate,
        statement_coverage=exec_res.statement_coverage,
        branch_coverage=exec_res.branch_coverage,
        mutation_score=mut_rep.mutation_score,
        mutants_killed=mut_rep.killed,
        mutants_total=mut_rep.total_mutants,
        detected_bug_ids=sorted(detected_bugs),
        total_known_bugs=len(bugs),
        bug_recall=recall,
        tp_test_count=len(tp_nodes),
        fp_test_count=len(fp_nodes),
        whitewashed_test_count=len(whitewashed_nodes),
        tn_test_count=len(tn_nodes),
        tp_details=tp_details,
        fp_nodes=fp_nodes,
        whitewashed_nodes=whitewashed_nodes,
    )
