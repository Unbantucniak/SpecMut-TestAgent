"""
AST-based Mutation Testing Engine for Python SUTs.
Generates deterministic mutants across 5 operator families (ROR, AOR, LCR, BVR, SVR),
and evaluates Mutation Score strictly on tests that pass on the unmutated SUT so that
pre-existing bug-exposing failing tests never cause false mutant kills.
"""

from __future__ import annotations

import ast
import concurrent.futures
import copy
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class Mutant:
    mutant_id: str
    operator: str  # ROR | AOR | LCR | BVR | SVR
    lineno: int
    col_offset: int
    description: str
    mutated_source: str
    diff_snippet: str


@dataclass
class MutationReport:
    sut_name: str
    total_mutants: int
    killed: int
    survived: int
    timeout: int
    mutation_score: float
    baseline_passing_count: int
    baseline_failing_count: int
    errors: int = 0
    surviving_mutants: List[Dict] = field(default_factory=list)
    killed_ids: List[str] = field(default_factory=list)
    elapsed_seconds: float = 0.0

    def to_dict(self) -> Dict:
        return asdict(self)


def _unified_diff(orig: str, mut: str, filename: str) -> str:
    lines = list(
        difflib.unified_diff(
            orig.splitlines(),
            mut.splitlines(),
            fromfile=f"{filename} (orig)",
            tofile=f"{filename} (mutant)",
            n=1,
            lineterm="",
        )
    )
    return "\n".join(lines[:10])


class _MutantCollector(ast.NodeVisitor):
    """Collect candidate AST mutation sites strictly inside function/method bodies."""

    def __init__(self) -> None:
        self.in_function = 0
        self.sites: List[Tuple[str, Tuple[int, int, str], callable]] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.in_function += 1
        self.generic_visit(node)
        self.in_function -= 1

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.in_function += 1
        self.generic_visit(node)
        self.in_function -= 1

    def visit_Compare(self, node: ast.Compare) -> None:
        if self.in_function > 0:
            ror_map = {
                ast.Eq: (ast.NotEq, "!= "),
                ast.NotEq: (ast.Eq, "== "),
                ast.Lt: (ast.LtE, "<="),
                ast.LtE: (ast.Lt, "<"),
                ast.Gt: (ast.GtE, ">="),
                ast.GtE: (ast.Gt, ">"),
            }
            for idx, op in enumerate(node.ops):
                op_type = type(op)
                if op_type in ror_map:
                    new_cls, sym = ror_map[op_type]
                    key = (node.lineno, node.col_offset + idx, f"ROR_{idx}")
                    def _apply(tree: ast.AST, target_line=node.lineno, target_col=node.col_offset, op_idx=idx, cls=new_cls) -> bool:
                        for n in ast.walk(tree):
                            if isinstance(n, ast.Compare) and getattr(n, "lineno", -1) == target_line and getattr(n, "col_offset", -1) == target_col:
                                if op_idx < len(n.ops):
                                    n.ops[op_idx] = cls()
                                    return True
                        return False
                    self.sites.append(("ROR", key, f"Line {node.lineno}: relational op -> {sym.strip()}", _apply))
                elif isinstance(op, (ast.In, ast.NotIn)):
                    new_cls = ast.NotIn if isinstance(op, ast.In) else ast.In
                    sym = "not in" if new_cls is ast.NotIn else "in"
                    key = (node.lineno, node.col_offset + idx, f"SVR_IN_{idx}")
                    def _apply_in(tree: ast.AST, target_line=node.lineno, target_col=node.col_offset, op_idx=idx, cls=new_cls) -> bool:
                        for n in ast.walk(tree):
                            if isinstance(n, ast.Compare) and getattr(n, "lineno", -1) == target_line and getattr(n, "col_offset", -1) == target_col:
                                if op_idx < len(n.ops):
                                    n.ops[op_idx] = cls()
                                    return True
                        return False
                    self.sites.append(("SVR", key, f"Line {node.lineno}: membership op -> {sym}", _apply_in))
        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if self.in_function > 0:
            aor_map = {
                ast.Add: (ast.Sub, "-"),
                ast.Sub: (ast.Add, "+"),
                ast.Mult: (ast.Div, "/"),
                ast.Div: (ast.Mult, "*"),
                ast.FloorDiv: (ast.Div, "/"),
                ast.Mod: (ast.Mult, "*"),
            }
            op_type = type(node.op)
            if op_type in aor_map:
                new_cls, sym = aor_map[op_type]
                end_line = getattr(node, "end_lineno", -1)
                end_col = getattr(node, "end_col_offset", -1)
                key = (node.lineno, node.col_offset, end_col, "AOR")
                def _apply(
                    tree: ast.AST,
                    target_line=node.lineno,
                    target_col=node.col_offset,
                    target_end_line=end_line,
                    target_end_col=end_col,
                    orig_op=op_type,
                    cls=new_cls,
                ) -> bool:
                    for n in ast.walk(tree):
                        if (
                            isinstance(n, ast.BinOp)
                            and type(n.op) is orig_op
                            and getattr(n, "lineno", -1) == target_line
                            and getattr(n, "col_offset", -1) == target_col
                            and getattr(n, "end_lineno", -1) == target_end_line
                            and getattr(n, "end_col_offset", -1) == target_end_col
                        ):
                            n.op = cls()
                            return True
                    return False
                self.sites.append(("AOR", key, f"Line {node.lineno}: arithmetic op -> {sym}", _apply))
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        if self.in_function > 0:
            op_type = type(node.op)
            new_cls = ast.Or if op_type is ast.And else ast.And
            sym = "or" if new_cls is ast.Or else "and"
            end_line = getattr(node, "end_lineno", -1)
            end_col = getattr(node, "end_col_offset", -1)
            key = (node.lineno, node.col_offset, end_col, "LCR")
            def _apply(
                tree: ast.AST,
                target_line=node.lineno,
                target_col=node.col_offset,
                target_end_line=end_line,
                target_end_col=end_col,
                orig_op=op_type,
                cls=new_cls,
            ) -> bool:
                for n in ast.walk(tree):
                    if (
                        isinstance(n, ast.BoolOp)
                        and type(n.op) is orig_op
                        and getattr(n, "lineno", -1) == target_line
                        and getattr(n, "col_offset", -1) == target_col
                        and getattr(n, "end_lineno", -1) == target_end_line
                        and getattr(n, "end_col_offset", -1) == target_end_col
                    ):
                        n.op = cls()
                        return True
                return False
            self.sites.append(("LCR", key, f"Line {node.lineno}: logical op -> {sym}", _apply))
        self.generic_visit(node)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> None:
        if self.in_function > 0 and isinstance(node.op, ast.Not):
            key = (node.lineno, node.col_offset, "SVR_NOT")
            def _apply(tree: ast.AST, target_line=node.lineno, target_col=node.col_offset) -> bool:
                for parent in ast.walk(tree):
                    for field_name, value in ast.iter_fields(parent):
                        if isinstance(value, ast.UnaryOp) and isinstance(value.op, ast.Not) and getattr(value, "lineno", -1) == target_line and getattr(value, "col_offset", -1) == target_col:
                            setattr(parent, field_name, value.operand)
                            return True
                        if isinstance(value, list):
                            for i, item in enumerate(value):
                                if isinstance(item, ast.UnaryOp) and isinstance(item.op, ast.Not) and getattr(item, "lineno", -1) == target_line and getattr(item, "col_offset", -1) == target_col:
                                    value[i] = item.operand
                                    return True
                return False
            self.sites.append(("SVR", key, f"Line {node.lineno}: remove unary 'not'", _apply))
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if self.in_function > 0:
            val = node.value
            if isinstance(val, bool):
                new_val = not val
                key = (node.lineno, node.col_offset, "SVR_BOOL")
                def _apply_bool(tree: ast.AST, target_line=node.lineno, target_col=node.col_offset, nv=new_val) -> bool:
                    for n in ast.walk(tree):
                        if isinstance(n, ast.Constant) and isinstance(n.value, bool) and getattr(n, "lineno", -1) == target_line and getattr(n, "col_offset", -1) == target_col:
                            n.value = nv
                            return True
                    return False
                self.sites.append(("SVR", key, f"Line {node.lineno}: boolean {val} -> {new_val}", _apply_bool))
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                # Avoid mutating trivial error/constant values inside raise/return strings or huge exponents
                if abs(val) <= 10000:
                    new_val = val + 1 if val != 1 else 0
                    key = (node.lineno, node.col_offset, "BVR")
                    def _apply_num(tree: ast.AST, target_line=node.lineno, target_col=node.col_offset, nv=new_val) -> bool:
                        for n in ast.walk(tree):
                            if isinstance(n, ast.Constant) and type(n.value) is type(val) and n.value == val and getattr(n, "lineno", -1) == target_line and getattr(n, "col_offset", -1) == target_col:
                                n.value = nv
                                return True
                        return False
                    self.sites.append(("BVR", key, f"Line {node.lineno}: constant {val} -> {new_val}", _apply_num))
        self.generic_visit(node)


class ASTMutationEngine:
    """Deterministic AST-based mutation generator and parallel test-suite evaluator."""

    def __init__(self, max_mutants: int = 80, timeout_sec: float = 5.0, max_workers: int = 4) -> None:
        self.max_mutants = max_mutants
        self.timeout_sec = timeout_sec
        self.max_workers = max_workers

    def generate_mutants(self, source_code: str, filename: str = "sut.py") -> List[Mutant]:
        tree = ast.parse(source_code)
        canonical_orig = ast.unparse(tree)
        collector = _MutantCollector()
        collector.visit(tree)

        # Deterministic sort and balanced sampling across operator families if > max_mutants
        sites = sorted(collector.sites, key=lambda x: (x[1][0], x[1][1], x[0], x[1]))
        if len(sites) > self.max_mutants:
            # Round-robin across operators to retain diversity while capping cost
            buckets: Dict[str, List] = {}
            for s in sites:
                buckets.setdefault(s[0], []).append(s)
            selected: List = []
            while len(selected) < self.max_mutants and any(buckets.values()):
                for op in sorted(buckets.keys()):
                    if buckets[op] and len(selected) < self.max_mutants:
                        selected.append(buckets[op].pop(0))
            sites = sorted(selected, key=lambda x: (x[1][0], x[1][1], x[0], x[1]))

        mutants: List[Mutant] = []
        seen_sources: Set[str] = {source_code, canonical_orig}
        for idx, (op, key, desc, apply_fn) in enumerate(sites, start=1):
            mut_tree = copy.deepcopy(tree)
            if not apply_fn(mut_tree):
                continue
            ast.fix_missing_locations(mut_tree)
            try:
                mut_src = ast.unparse(mut_tree)
                ast.parse(mut_src)
            except Exception:
                continue
            if mut_src in seen_sources:
                continue
            seen_sources.add(mut_src)
            diff = _unified_diff(canonical_orig, mut_src, filename)
            mutants.append(
                Mutant(
                    mutant_id=f"M{idx:03d}",
                    operator=op,
                    lineno=key[0],
                    col_offset=key[1],
                    description=desc,
                    mutated_source=mut_src,
                    diff_snippet=diff,
                )
            )
        return mutants

    @staticmethod
    def _collect_baseline_outcomes(
        sut_path: Path, test_code: str, work_parent: Path, runxfail: bool = False
    ) -> Tuple[Set[str], Set[str]]:
        """Run pytest on the unmutated SUT and return (passing_nodeids, failing_nodeids)."""
        tmp_dir = Path(tempfile.mkdtemp(prefix="mut_base_", dir=str(work_parent)))
        try:
            sut_pkg = tmp_dir / "sut"
            sut_pkg.mkdir(parents=True, exist_ok=True)
            (sut_pkg / "__init__.py").write_text("", encoding="utf-8")
            shutil.copy2(sut_path, sut_pkg / sut_path.name)
            test_file = tmp_dir / "test_target.py"
            test_file.write_text(test_code, encoding="utf-8")

            runner = tmp_dir / "_base_runner.py"
            args_str = "['-q', '--tb=no', '--runxfail', 'test_target.py']" if runxfail else "['-q', '--tb=no', 'test_target.py']"
            runner.write_text(
                "import json, pytest\n"
                "class Tracker:\n"
                "    def __init__(self):\n"
                "        self.passed, self.failed = [], []\n"
                "    def pytest_runtest_logreport(self, report):\n"
                "        wasxfail = getattr(report, 'wasxfail', None) is not None\n"
                "        if report.when == 'call':\n"
                "            if not wasxfail:\n"
                "                if report.passed: self.passed.append(report.nodeid)\n"
                "                elif report.failed: self.failed.append(report.nodeid)\n"
                "            elif report.failed:\n"
                "                self.failed.append(report.nodeid)\n"
                "        elif report.when in ('setup', 'teardown') and report.failed:\n"
                "            self.failed.append(report.nodeid)\n"
                "t = Tracker()\n"
                f"pytest.main({args_str}, plugins=[t])\n"
                "with open('outcomes.json', 'w', encoding='utf-8') as f:\n"
                "    json.dump({'passed': t.passed, 'failed': t.failed}, f)\n",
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
                timeout=20,
                check=False,
            )
            outcomes_file = tmp_dir / "outcomes.json"
            if not outcomes_file.exists():
                return set(), set()
            data = json.loads(outcomes_file.read_text(encoding="utf-8"))
            passed = set(data.get("passed", []))
            failed = set(data.get("failed", []))
            # If a test failed in teardown after passing call, treat as non-passing baseline
            passed -= failed
            return passed, failed
        except Exception:
            return set(), set()
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @staticmethod
    def _eval_single_mutant(
        mutant: Mutant,
        sut_filename: str,
        test_code: str,
        passing_nodeids: Set[str],
        timeout_sec: float,
        work_parent: Path,
        runxfail: bool = False,
    ) -> Tuple[str, str]:
        """Returns (mutant_id, status) where status in {'KILLED', 'SURVIVED', 'TIMEOUT', 'ERROR'}."""
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"mut_{mutant.mutant_id}_", dir=str(work_parent)))
        try:
            sut_pkg = tmp_dir / "sut"
            sut_pkg.mkdir(parents=True, exist_ok=True)
            (sut_pkg / "__init__.py").write_text("", encoding="utf-8")
            (sut_pkg / sut_filename).write_text(mutant.mutated_source, encoding="utf-8")
            (tmp_dir / "test_target.py").write_text(test_code, encoding="utf-8")
            (tmp_dir / "passing.json").write_text(
                json.dumps(sorted(passing_nodeids)), encoding="utf-8"
            )
            runner = tmp_dir / "_mut_runner.py"
            args_str = "['-q', '--tb=no', '-x', '--runxfail', 'test_target.py']" if runxfail else "['-q', '--tb=no', '-x', 'test_target.py']"
            runner.write_text(
                "import json, sys, pytest\n"
                "allowed = set(json.load(open('passing.json', encoding='utf-8')))\n"
                "class Filter:\n"
                "    def pytest_collection_modifyitems(self, items):\n"
                "        kept = [it for it in items if it.nodeid in allowed]\n"
                "        items[:] = kept\n"
                f"rc = pytest.main({args_str}, plugins=[Filter()])\n"
                "sys.exit(rc)\n",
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
                timeout=timeout_sec,
                check=False,
            )
            if proc.returncode == 0:
                return mutant.mutant_id, "SURVIVED"
            if proc.returncode == 1:
                return mutant.mutant_id, "KILLED"
            return mutant.mutant_id, "ERROR"
        except subprocess.TimeoutExpired:
            return mutant.mutant_id, "TIMEOUT"
        except Exception:
            return mutant.mutant_id, "ERROR"
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def evaluate(
        self,
        sut_path: Path,
        test_code: str,
        sut_name: Optional[str] = None,
        top_k_surviving: int = 12,
        runxfail: bool = False,
        allowed_nodeids: Optional[Set[str]] = None,
    ) -> MutationReport:
        t0 = time.perf_counter()
        sut_path = Path(sut_path).resolve()
        name = sut_name or sut_path.stem
        source_code = sut_path.read_text(encoding="utf-8")
        mutants = self.generate_mutants(source_code, filename=sut_path.name)

        work_parent = Path(tempfile.mkdtemp(prefix="specmut_work_"))
        try:
            raw_passing, failing = self._collect_baseline_outcomes(sut_path, test_code, work_parent, runxfail=runxfail)
            passing = set(raw_passing)
            if allowed_nodeids is not None:
                allowed_suffixes = {n.split("::", 1)[-1] for n in allowed_nodeids}
                passing = {p for p in raw_passing if p.split("::", 1)[-1] in allowed_suffixes}
                if len(allowed_nodeids) > 0 and len(raw_passing) > 0 and len(passing) == 0:
                    raise ValueError(
                        f"allowed_nodeids matched 0 of {len(raw_passing)} baseline passing tests for '{name}'. "
                        "Refusing to silently report 0.0% mutation score."
                    )
            if not passing or not mutants:
                return MutationReport(
                    sut_name=name,
                    total_mutants=len(mutants),
                    killed=0,
                    survived=len(mutants),
                    timeout=0,
                    errors=0,
                    mutation_score=0.0,
                    baseline_passing_count=len(passing),
                    baseline_failing_count=len(failing),
                    surviving_mutants=[
                        {
                            "mutant_id": m.mutant_id,
                            "operator": m.operator,
                            "lineno": m.lineno,
                            "description": m.description,
                            "diff": m.diff_snippet,
                        }
                        for m in mutants[:top_k_surviving]
                    ],
                    killed_ids=[],
                    elapsed_seconds=round(time.perf_counter() - t0, 3),
                )

            outcomes: Dict[str, str] = {}
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as pool:
                futs = [
                    pool.submit(
                        self._eval_single_mutant,
                        m,
                        sut_path.name,
                        test_code,
                        passing,
                        self.timeout_sec,
                        work_parent,
                        runxfail,
                    )
                    for m in mutants
                ]
                for fut in concurrent.futures.as_completed(futs):
                    mid, status = fut.result()
                    outcomes[mid] = status

            killed_ids = [m.mutant_id for m in mutants if outcomes.get(m.mutant_id) in ("KILLED", "TIMEOUT")]
            timeouts = sum(1 for m in mutants if outcomes.get(m.mutant_id) == "TIMEOUT")
            errors = sum(1 for m in mutants if outcomes.get(m.mutant_id) == "ERROR")
            surviving = [m for m in mutants if outcomes.get(m.mutant_id) == "SURVIVED"]
            score = round(100.0 * len(killed_ids) / len(mutants), 2) if mutants else 0.0

            # Prioritize surviving mutants across diverse operators & lines
            surviving_payload = [
                {
                    "mutant_id": m.mutant_id,
                    "operator": m.operator,
                    "lineno": m.lineno,
                    "description": m.description,
                    "diff": m.diff_snippet,
                }
                for m in surviving[:top_k_surviving]
            ]

            return MutationReport(
                sut_name=name,
                total_mutants=len(mutants),
                killed=len(killed_ids),
                survived=len(surviving),
                timeout=timeouts,
                errors=errors,
                mutation_score=score,
                baseline_passing_count=len(passing),
                baseline_failing_count=len(failing),
                surviving_mutants=surviving_payload,
                killed_ids=killed_ids,
                elapsed_seconds=round(time.perf_counter() - t0, 3),
            )
        finally:
            shutil.rmtree(work_parent, ignore_errors=True)
