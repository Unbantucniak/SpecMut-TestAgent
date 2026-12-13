"""
Closed-loop Testing Agent Controller supporting:
  - oneshot_code_only
  - oneshot_code_spec
  - v1_cov_code_only   (Coverage-guided iterative Agent, Code-Only)
  - v1_cov_code_spec   (Coverage-guided iterative Agent, Code+Spec; standard repair loop)
  - v2_specmut_code_spec (SpecMut-TestAgent v2: Coverage + AST Mutation + Oracle Guard + Reflexion)
"""

from __future__ import annotations

import ast
import copy
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from agent.llm_client import LLMClient
from agent.mutation_engine import MutationReport
from agent.prompts import (
    IMPORT_HINT,
    SYSTEM_ORACLE_JUDGE,
    SYSTEM_TEST_GEN,
    build_initial_prompt,
    build_oracle_judge_prompt,
    build_v1_iteration_prompt,
    build_v2_iteration_prompt,
)
from agent.tools import (
    ExecutionResult,
    TestCaseFailure,
    assemble_test_module,
    check_syntax,
    extract_python_code,
    extract_uncovered_context,
    identify_passing_whitewash_risks,
    read_source_with_lines,
    read_spec,
    run_mutation_feedback,
    run_pytest_coverage,
    split_test_functions,
)


VALID_MODES = (
    "oneshot_code_only",
    "oneshot_code_spec",
    "v1_cov_code_only",
    "v1_cov_code_spec",
    "v2_specmut_code_spec",
)


@dataclass
class QuarantinedBugTest:
    test_name: str
    source_code: str
    spec_clause: str
    reason: str
    failure_message: str
    helper_header: str = ""


def _split_mixed_parametrized_func(
    func_src: str, failing_indices: Set[int], defect_func_name: str
) -> Optional[Tuple[str, str]]:
    """
    When a single @pytest.mark.parametrize test mixes passing and failing SUT_DEFECT cases,
    split it into (passing_only_func_src, defect_only_func_src) so passing cases remain active.
    Synchronizes explicit inline `ids` lists/tuples and falls back to full-function quarantine
    on stacked parametrize decorators or dynamic/unsupported `ids` expressions.
    """
    if not failing_indices:
        return None
    try:
        mod_pass = ast.parse(func_src)
        mod_fail = copy.deepcopy(mod_pass)
    except SyntaxError:
        return None
    if len(mod_pass.body) != 1 or not isinstance(mod_pass.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None

    fn_pass = mod_pass.body[0]
    fn_fail = mod_fail.body[0]
    param_dec_indices: List[int] = []
    for idx, dec in enumerate(fn_pass.decorator_list):
        if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr == "parametrize":
            param_dec_indices.append(idx)

    # Multi-layer parametrize changes Cartesian product index semantics; fall back safely
    if len(param_dec_indices) != 1:
        return None

    p_idx = param_dec_indices[0]
    dec_pass = fn_pass.decorator_list[p_idx]
    dec_fail = fn_fail.decorator_list[p_idx]

    cases_node_pass = None
    cases_node_fail = None
    if len(dec_pass.args) >= 2 and isinstance(dec_pass.args[1], (ast.List, ast.Tuple)):
        cases_node_pass = dec_pass.args[1]
        cases_node_fail = dec_fail.args[1]
    else:
        for kw, kw_f in zip(dec_pass.keywords, dec_fail.keywords):
            if kw.arg == "argvalues" and isinstance(kw.value, (ast.List, ast.Tuple)):
                cases_node_pass = kw.value
                cases_node_fail = kw_f.value
                break

    if cases_node_pass is None or cases_node_fail is None:
        return None
    n = len(cases_node_pass.elts)
    fail_idxs = sorted(i for i in failing_indices if 0 <= i < n)
    pass_idxs = [i for i in range(n) if i not in fail_idxs]
    if not fail_idxs or not pass_idxs:
        return None

    # Locate optional `ids` argument (keyword `ids=` or 4th positional argument)
    ids_node_pass = None
    ids_node_fail = None
    for kw, kw_f in zip(dec_pass.keywords, dec_fail.keywords):
        if kw.arg == "ids":
            ids_node_pass = kw.value
            ids_node_fail = kw_f.value
            break
    if ids_node_pass is None and len(dec_pass.args) >= 4:
        ids_node_pass = dec_pass.args[3]
        ids_node_fail = dec_fail.args[3]

    if ids_node_pass is not None and ids_node_fail is not None:
        if isinstance(ids_node_pass, (ast.List, ast.Tuple)) and isinstance(ids_node_fail, (ast.List, ast.Tuple)):
            if len(ids_node_pass.elts) != n:
                return None
            ids_node_pass.elts = [ids_node_pass.elts[i] for i in pass_idxs]
            ids_node_fail.elts = [ids_node_fail.elts[i] for i in fail_idxs]
        elif (isinstance(ids_node_pass, ast.Constant) and ids_node_pass.value is None) or isinstance(
            ids_node_pass, ast.Lambda
        ) or (isinstance(ids_node_pass, ast.Name) and ids_node_pass.id in ("str", "repr")):
            pass
        else:
            # Dynamic `ids` (e.g. external list variable or helper call): unsafe to slice blindly
            return None

    cases_node_pass.elts = [cases_node_pass.elts[i] for i in pass_idxs]
    cases_node_fail.elts = [cases_node_fail.elts[i] for i in fail_idxs]
    fn_fail.name = defect_func_name
    ast.fix_missing_locations(mod_pass)
    ast.fix_missing_locations(mod_fail)
    return ast.unparse(mod_pass), ast.unparse(mod_fail)


def _merge_helper_headers(base_header: str, extra_headers: List[str]) -> str:
    """Merge missing imports, constants, fixtures, or helper definitions from frozen defect rounds into anchor header."""
    blocks: List[str] = [base_header.rstrip()] if base_header.strip() else []
    seen_dumps: Set[str] = set()
    seen_defs: Set[str] = set()
    seen_vars: Set[str] = set()
    if base_header.strip():
        try:
            bt = ast.parse(base_header)
            for node in bt.body:
                seen_dumps.add(ast.dump(node))
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    seen_defs.add(node.name)
                elif isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            seen_vars.add(t.id)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    seen_vars.add(node.target.id)
        except SyntaxError:
            pass

    for eh in extra_headers:
        if not eh or not eh.strip():
            continue
        try:
            et = ast.parse(eh)
        except SyntaxError:
            continue
        for node in et.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if node.name in seen_defs:
                    continue
                seen_defs.add(node.name)
                blocks.append(ast.unparse(node))
            elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                if any(nm in seen_vars for nm in names):
                    continue
                seen_vars.update(names)
                blocks.append(ast.unparse(node))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.target.id in seen_vars:
                    continue
                seen_vars.add(node.target.id)
                blocks.append(ast.unparse(node))
            else:
                d = ast.dump(node)
                if d in seen_dumps:
                    continue
                seen_dumps.add(d)
                blocks.append(ast.unparse(node))
    return ("\n\n".join(b for b in blocks if b.strip()) + "\n\n") if blocks else ""


@dataclass
class RoundTrace:
    round_idx: int
    action: str
    syntax_valid: bool
    total_tests: int
    passed_count: int
    failed_count: int
    error_count: int
    quarantined_count: int
    statement_coverage: float
    branch_coverage: float
    mutation_score: Optional[float]
    surviving_mutants_shown: int
    llm_tokens_this_round: int
    elapsed_sec: float
    notes: str = ""
    rolled_back: bool = False


@dataclass
class AgentRunResult:
    mode: str
    sut_name: str
    rounds_executed: int
    termination_reason: str
    final_test_path: str
    bug_report_path: str
    trajectory_path: str
    token_usage: Dict
    total_elapsed_sec: float
    final_execution: Dict
    final_mutation_score: float
    quarantined_bugs: List[Dict] = field(default_factory=list)
    round_traces: List[Dict] = field(default_factory=list)


class SpecMutAgentController:
    """Orchestrates closed-loop automated test generation and defect reporting."""

    def __init__(
        self,
        llm: LLMClient,
        max_rounds: int = 5,
        mutation_budget: int = 80,
        cov_target: float = 98.0,
        mut_target: float = 95.0,
        enable_rollback_guard: bool = True,
        enable_oracle_guard: bool = True,
        enable_passing_audit: bool = False,
    ) -> None:
        self.llm = llm
        self.max_rounds = max_rounds
        self.mutation_budget = mutation_budget
        self.cov_target = cov_target
        self.mut_target = mut_target
        self.enable_rollback_guard = enable_rollback_guard
        self.enable_oracle_guard = enable_oracle_guard
        self.enable_passing_audit = enable_passing_audit

    def _judge_spec_failure(
        self,
        sut_name: str,
        spec_text: str,
        test_name: str,
        test_func_src: str,
        failure: TestCaseFailure,
    ) -> Tuple[str, str, str]:
        """Oracle Guard: distinguish genuine SUT_DEFECT from TEST_BUG."""
        prompt = build_oracle_judge_prompt(
            sut_name=sut_name,
            spec_text=spec_text,
            test_func_source=test_func_src,
            failure_traceback=f"{failure.exception_type}: {failure.message}\n{failure.traceback_excerpt}",
        )
        res = self.llm.chat(SYSTEM_ORACLE_JUDGE, prompt, temperature=0.0)
        raw = res.content.strip()
        try:
            # Strip optional markdown json fences
            if "```" in raw:
                raw = raw.split("```")[1]
                if raw.lstrip().startswith("json"):
                    raw = raw.lstrip()[4:]
            parsed = json.loads(raw.strip())
            verdict = str(parsed.get("verdict", "TEST_BUG")).upper()
            if verdict not in ("SUT_DEFECT", "TEST_BUG"):
                verdict = "TEST_BUG"
            return verdict, str(parsed.get("spec_clause", "")), str(parsed.get("reason", ""))
        except Exception:
            return "TEST_BUG", "", "Oracle judge JSON parse fallback; routing to test repair."

    def _format_failures(self, failures: List[TestCaseFailure]) -> str:
        if not failures:
            return ""
        chunks = []
        for f in failures[:10]:
            chunks.append(
                f"- `{f.nodeid}` [{f.category} | {f.exception_type}]: {f.message}\n"
                f"  Traceback excerpt:\n{f.traceback_excerpt[-500:]}"
            )
        return "\n".join(chunks)

    def _write_bug_report(
        self,
        out_path: Path,
        sut_name: str,
        mode: str,
        quarantined: List[QuarantinedBugTest],
    ) -> None:
        lines = [
            f"# Automated Test Defect Report — `{sut_name}` ({mode})",
            "",
            f"- Total confirmed spec-violating defect tests preserved: **{len(quarantined)}**",
            "",
        ]
        if not quarantined:
            lines.append("No spec-backed SUT defects were quarantined during this run.")
        else:
            for idx, q in enumerate(quarantined, start=1):
                lines.extend([
                    f"## Defect Candidate #{idx}: `{q.test_name}`",
                    f"- **Spec Clause**: {q.spec_clause or 'N/A'}",
                    f"- **Oracle Judge Rationale**: {q.reason}",
                    f"- **Observed Failure**: `{q.failure_message}`",
                    "",
                    "```python",
                    q.source_code.strip(),
                    "```",
                    "",
                ])
        out_path.write_text("\n".join(lines), encoding="utf-8")

    def run(
        self,
        sut_name: str,
        mode: str,
        output_dir: Path,
    ) -> AgentRunResult:
        if mode not in VALID_MODES:
            raise ValueError(f"Unsupported mode '{mode}'. Choose from {VALID_MODES}")

        t_start = time.perf_counter()
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        trajectory_path = output_dir / "trajectory.jsonl"
        final_test_path = output_dir / f"test_{sut_name}_generated.py"
        bug_report_path = output_dir / "bug_report.md"

        use_spec = mode in ("oneshot_code_spec", "v1_cov_code_spec", "v2_specmut_code_spec")
        is_iterative = mode in ("v1_cov_code_only", "v1_cov_code_spec", "v2_specmut_code_spec")
        is_v2 = mode == "v2_specmut_code_spec"

        numbered_src = read_source_with_lines(sut_name)
        spec_text = read_spec(sut_name) if use_spec else None
        sys_prompt = SYSTEM_TEST_GEN.format(import_hint=IMPORT_HINT[sut_name])

        # --- Round 1: Initial Generation ---
        tokens_before = self.llm.tracker.total_tokens
        r1_t0 = time.perf_counter()
        init_prompt = build_initial_prompt(sut_name, numbered_src, spec_text, mode)
        resp = self.llm.chat(sys_prompt, init_prompt)
        current_code = extract_python_code(resp.content)

        exec_res = run_pytest_coverage(current_code, sut_name)
        quarantined: Dict[str, QuarantinedBugTest] = {}
        reflexion_notes: List[str] = []
        round_traces: List[RoundTrace] = []

        # Helper to record trace & save per-round test snapshots for auditability
        rounds_dir = output_dir / "rounds"
        rounds_dir.mkdir(parents=True, exist_ok=True)

        def _save_round_snapshot(r_idx: int, code: str) -> None:
            (rounds_dir / f"round_{r_idx}.py").write_text(code, encoding="utf-8")

        def _log_trace(
            r_idx: int,
            action: str,
            er: ExecutionResult,
            mut_score: Optional[float],
            surv_cnt: int,
            tok_delta: int,
            dt: float,
            notes: str,
            rolled_back: bool = False,
        ) -> None:
            tr = RoundTrace(
                round_idx=r_idx,
                action=action,
                syntax_valid=er.syntax_valid,
                total_tests=er.total_tests,
                passed_count=er.passed_count,
                failed_count=er.failed_count,
                error_count=er.error_count,
                quarantined_count=len(quarantined),
                statement_coverage=er.statement_coverage,
                branch_coverage=er.branch_coverage,
                mutation_score=mut_score,
                surviving_mutants_shown=surv_cnt,
                llm_tokens_this_round=tok_delta,
                elapsed_sec=round(dt, 2),
                notes=notes,
                rolled_back=rolled_back,
            )
            round_traces.append(tr)
            with open(trajectory_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(tr), ensure_ascii=False) + "\n")

        if trajectory_path.exists():
            trajectory_path.unlink()

        if not is_iterative:
            _save_round_snapshot(1, current_code)
            mut_rep = run_mutation_feedback(current_code, sut_name, max_mutants=self.mutation_budget)
            _log_trace(
                1,
                "one_shot_generate",
                exec_res,
                mut_rep.mutation_score,
                len(mut_rep.surviving_mutants),
                self.llm.tracker.total_tokens - tokens_before,
                time.perf_counter() - r1_t0,
                "Single-shot generation complete.",
            )
            final_test_path.write_text(current_code, encoding="utf-8")
            self._write_bug_report(bug_report_path, sut_name, mode, [])
            summary = AgentRunResult(
                mode=mode,
                sut_name=sut_name,
                rounds_executed=1,
                termination_reason="one_shot_complete",
                final_test_path=str(final_test_path),
                bug_report_path=str(bug_report_path),
                trajectory_path=str(trajectory_path),
                token_usage=self.llm.tracker.to_dict(),
                total_elapsed_sec=round(time.perf_counter() - t_start, 2),
                final_execution=exec_res.to_dict(),
                final_mutation_score=mut_rep.mutation_score,
                quarantined_bugs=[],
                round_traces=[asdict(t) for t in round_traces],
            )
            (output_dir / "summary.json").write_text(json.dumps(asdict(summary), indent=2, ensure_ascii=False), encoding="utf-8")
            return summary

        # Iterative modes (v1 or v2)
        if not is_v2:
            # Round 1 trace for v1
            _save_round_snapshot(1, current_code)
            _log_trace(
                1,
                "initial_generate",
                exec_res,
                None,
                0,
                self.llm.tracker.total_tokens - tokens_before,
                time.perf_counter() - r1_t0,
                f"Initial suite: {exec_res.passed_count} passed, {exec_res.failed_count} failed, branch_cov={exec_res.branch_coverage}%.",
            )
            stagnation = 0
            best_cov = exec_res.branch_coverage
            termination_reason = "max_rounds_reached"
            for r_idx in range(2, self.max_rounds + 1):
                if exec_res.branch_coverage >= self.cov_target and exec_res.failed_count == 0 and exec_res.error_count == 0:
                    termination_reason = "coverage_target_reached"
                    break
                r_t0 = time.perf_counter()
                tok_b = self.llm.tracker.total_tokens
                exec_sum = (
                    f"Passed: {exec_res.passed_count}/{exec_res.total_tests}, "
                    f"Failed: {exec_res.failed_count}, Errors: {exec_res.error_count}, "
                    f"Stmt Cov: {exec_res.statement_coverage}%, Branch Cov: {exec_res.branch_coverage}%"
                )
                uncov = extract_uncovered_context(sut_name, exec_res.missing_lines, exec_res.missing_branches)
                fail_txt = self._format_failures(exec_res.failures)
                prompt = build_v1_iteration_prompt(sut_name, current_code, exec_sum, uncov, fail_txt)
                resp = self.llm.chat(sys_prompt, prompt)
                current_code = extract_python_code(resp.content)
                _save_round_snapshot(r_idx, current_code)
                exec_res = run_pytest_coverage(current_code, sut_name)
                _log_trace(
                    r_idx,
                    "v1_coverage_repair",
                    exec_res,
                    None,
                    0,
                    self.llm.tracker.total_tokens - tok_b,
                    time.perf_counter() - r_t0,
                    f"Branch cov -> {exec_res.branch_coverage}%, passed={exec_res.passed_count}, failed={exec_res.failed_count}",
                )
                if exec_res.branch_coverage > best_cov + 0.01:
                    best_cov = exec_res.branch_coverage
                    stagnation = 0
                else:
                    stagnation += 1
                    if stagnation >= 2 and exec_res.failed_count == 0 and exec_res.error_count == 0:
                        termination_reason = "coverage_stagnated"
                        break

            mut_rep = run_mutation_feedback(current_code, sut_name, max_mutants=self.mutation_budget)
            final_test_path.write_text(current_code, encoding="utf-8")
            self._write_bug_report(bug_report_path, sut_name, mode, [])
            summary = AgentRunResult(
                mode=mode,
                sut_name=sut_name,
                rounds_executed=len(round_traces),
                termination_reason=termination_reason,
                final_test_path=str(final_test_path),
                bug_report_path=str(bug_report_path),
                trajectory_path=str(trajectory_path),
                token_usage=self.llm.tracker.to_dict(),
                total_elapsed_sec=round(time.perf_counter() - t_start, 2),
                final_execution=exec_res.to_dict(),
                final_mutation_score=mut_rep.mutation_score,
                quarantined_bugs=[],
                round_traces=[asdict(t) for t in round_traces],
            )
            (output_dir / "summary.json").write_text(json.dumps(asdict(summary), indent=2, ensure_ascii=False), encoding="utf-8")
            return summary

        # --- v2_specmut_code_spec: Oracle Guard + Dual Coverage/Mutation Loop + Reflexion ---
        assert spec_text is not None
        termination_reason = "max_rounds_reached"
        stagnation = 0
        best_score_tuple = (0.0, 0.0, 0)  # (branch_cov, mut_score, len(quarantined))
        best_passing_code = ""
        best_clean_exec: Optional[ExecutionResult] = None
        best_surviving_mutants: List[Dict] = []
        best_mut_score: Optional[float] = None
        best_pool_metric = (-1.0, -1.0, -1)
        surviving_mutants_for_prompt: List[Dict] = []
        last_mut_score: Optional[float] = None
        next_r_t0 = r1_t0
        next_tok_b = tokens_before

        for r_idx in range(1, self.max_rounds + 1):
            r_t0 = next_r_t0
            tok_b = next_tok_b
            _save_round_snapshot(r_idx, current_code)

            # Run Oracle Guard on any SPEC_ASSERTION_FAILURE if test_code parses cleanly
            repairable_failures: List[TestCaseFailure] = []
            if exec_res.syntax_valid:
                header, func_map = split_test_functions(current_code)
            else:
                header, func_map = "", {}

            # Strip any already-quarantined test names if the LLM tried to reintroduce/whitewash them
            reintroduced: List[str] = []
            for qname in list(func_map.keys()):
                if qname in quarantined:
                    func_map.pop(qname, None)
                    reintroduced.append(qname)

            newly_quarantined: List[str] = []
            passing_base_names: Set[str] = {p.split("[", 1)[0] for p in exec_res.passed_names}
            mixed_defects: Dict[str, List[Tuple[TestCaseFailure, str, str]]] = {}

            for f in exec_res.failures:
                base_name = f.test_name.split("[", 1)[0]
                if f.category == "SPEC_ASSERTION_FAILURE" and self.enable_oracle_guard:
                    if base_name in quarantined:
                        func_map.pop(base_name, None)
                        continue
                    if base_name in func_map:
                        verdict, clause, reason = self._judge_spec_failure(
                            sut_name, spec_text, base_name, func_map[base_name], f
                        )
                        if verdict == "SUT_DEFECT":
                            if "[" in f.test_name and base_name in passing_base_names and f.param_index is not None:
                                mixed_defects.setdefault(base_name, []).append((f, clause, reason))
                            else:
                                quarantined[base_name] = QuarantinedBugTest(
                                    test_name=base_name,
                                    source_code=func_map[base_name],
                                    spec_clause=clause,
                                    reason=reason,
                                    failure_message=f.message,
                                    helper_header=header,
                                )
                                newly_quarantined.append(base_name)
                                # Remove from active regression pool so LLM never whitewashes it
                                func_map.pop(base_name, None)
                        else:
                            repairable_failures.append(f)
                    else:
                        repairable_failures.append(f)
                else:
                    repairable_failures.append(f)

            for base_name, items in mixed_defects.items():
                defect_qname = f"{base_name}_defect"
                suffix = 2
                while defect_qname in quarantined or defect_qname in func_map:
                    defect_qname = f"{base_name}_defect_{suffix}"
                    suffix += 1
                fail_indices = {it[0].param_index for it in items if it[0].param_index is not None}
                split_pair = _split_mixed_parametrized_func(func_map[base_name], fail_indices, defect_qname)
                if split_pair is not None:
                    pass_src, fail_src = split_pair
                    func_map[base_name] = pass_src
                    quarantined[defect_qname] = QuarantinedBugTest(
                        test_name=defect_qname,
                        source_code=fail_src,
                        spec_clause=items[0][1],
                        reason=items[0][2],
                        failure_message=items[0][0].message,
                        helper_header=header,
                    )
                    newly_quarantined.append(defect_qname)
                else:
                    quarantined[base_name] = QuarantinedBugTest(
                        test_name=base_name,
                        source_code=func_map[base_name],
                        spec_clause=items[0][1],
                        reason=items[0][2],
                        failure_message=items[0][0].message,
                        helper_header=header,
                    )
                    newly_quarantined.append(base_name)
                    func_map.pop(base_name, None)

            if newly_quarantined:
                reflexion_notes.append(
                    f"Round {r_idx}: Oracle Guard quarantined {len(newly_quarantined)} genuine SUT defect test(s): {', '.join(newly_quarantined)}."
                )

            # Reassemble clean non-quarantined suite if any bug tests were quarantined or reintroduced
            if newly_quarantined or reintroduced:
                if func_map:
                    passing_code = assemble_test_module(header, func_map)
                    clean_exec = run_pytest_coverage(passing_code, sut_name)
                else:
                    passing_code = header.rstrip() + "\n" if header.strip() else ""
                    clean_exec = ExecutionResult(
                        sut_name=sut_name,
                        syntax_valid=True,
                        returncode=5,
                        total_tests=0,
                        passed_count=0,
                        failed_count=0,
                        error_count=0,
                    )
            else:
                passing_code = current_code
                clean_exec = exec_res

            # Decide whether to invoke AST Mutation Engine in this round:
            # Trigger mutation analysis once branch_cov >= 80% OR round >= 2 with no harness errors
            run_mut = clean_exec.syntax_valid and clean_exec.passed_count > 0 and (
                clean_exec.branch_coverage >= 80.0 or r_idx >= 2
            )
            mut_score_this_round: Optional[float] = None
            if run_mut:
                mut_rep = run_mutation_feedback(passing_code, sut_name, max_mutants=self.mutation_budget)
                mut_score_this_round = mut_rep.mutation_score
                last_mut_score = mut_score_this_round
                surviving_mutants_for_prompt = mut_rep.surviving_mutants[:8]
            else:
                surviving_mutants_for_prompt = []

            # Rollback Guard: block metric regressions BEFORE considering best-pool promotion
            rolled_back = False
            rollback_reason = ""
            if self.enable_rollback_guard:
                if (not clean_exec.syntax_valid or clean_exec.passed_count == 0) and best_passing_code and best_clean_exec is not None:
                    passing_code = best_passing_code
                    clean_exec = best_clean_exec
                    surviving_mutants_for_prompt = best_surviving_mutants
                    mut_score_this_round = best_mut_score
                    rolled_back = True
                    rollback_reason = "syntax_invalid_or_empty"
                    reflexion_notes.append(
                        f"Round {r_idx}: Rolled back syntax-invalid/empty output to best verified passing pool (BranchCov={clean_exec.branch_coverage}%, MutScore={mut_score_this_round}%)."
                    )
                else:
                    branch_regressed = (
                        best_clean_exec is not None
                        and clean_exec.branch_coverage < best_clean_exec.branch_coverage - 1.0
                    )
                    mut_regressed = (
                        best_mut_score is not None
                        and mut_score_this_round is not None
                        and mut_score_this_round < best_mut_score - 2.0
                    )
                    if best_clean_exec is not None and (branch_regressed or mut_regressed):
                        passing_code = best_passing_code
                        clean_exec = best_clean_exec
                        surviving_mutants_for_prompt = best_surviving_mutants
                        mut_score_this_round = best_mut_score
                        rolled_back = True
                        rollback_reason = "metric_regression"
                        reflexion_notes.append(
                            f"Round {r_idx}: Rolled back regressed suite to best verified passing pool (BranchCov={clean_exec.branch_coverage}%, MutScore={mut_score_this_round}%)."
                        )
                    elif (
                        clean_exec.syntax_valid
                        and clean_exec.passed_count > 0
                        and clean_exec.failed_count == 0
                        and clean_exec.error_count == 0
                        and not repairable_failures
                    ):
                        pool_metric = (clean_exec.branch_coverage, mut_score_this_round or 0.0, clean_exec.passed_count)
                        if (
                            best_clean_exec is None
                            or (pool_metric[:2] > best_pool_metric[:2])
                            or (
                                pool_metric[0] >= best_pool_metric[0] - 0.01
                                and pool_metric[1] >= best_pool_metric[1] - 0.01
                                and pool_metric[2] >= best_pool_metric[2]
                            )
                        ):
                            best_passing_code = passing_code
                            best_clean_exec = clean_exec
                            best_surviving_mutants = surviving_mutants_for_prompt
                            best_mut_score = mut_score_this_round
                            best_pool_metric = pool_metric

            # Optional selective whitewash-risk audit on internal-state passing assertions adjacent to quarantined defects
            if self.enable_passing_audit and quarantined and clean_exec.syntax_valid and clean_exec.passed_count > 0:
                risks = identify_passing_whitewash_risks(
                    passing_code, [q.source_code for q in quarantined.values()]
                )
                if risks:
                    reflexion_notes.append(
                        f"Round {r_idx}: Flagged {len(risks)} high-risk internal-state passing test(s) for spec audit: "
                        + ", ".join(r["test_name"] for r in risks[:5])
                    )

            trace_notes = f"Quarantined={len(quarantined)}, MutScore={mut_score_this_round}, BranchCov={clean_exec.branch_coverage}%"
            if rolled_back:
                trace_notes += f", RolledBack={rollback_reason}"
            _log_trace(
                r_idx,
                "v2_initial_and_triage" if r_idx == 1 else "v2_dual_guided_step",
                clean_exec,
                mut_score_this_round,
                len(surviving_mutants_for_prompt),
                self.llm.tracker.total_tokens - tok_b,
                time.perf_counter() - r_t0,
                trace_notes,
                rolled_back=rolled_back,
            )

            # Check termination conditions
            cur_tuple = (
                clean_exec.branch_coverage,
                mut_score_this_round or 0.0,
                len(quarantined),
            )
            if (
                clean_exec.branch_coverage >= self.cov_target
                and (mut_score_this_round or 0.0) >= self.mut_target
                and not repairable_failures
                and clean_exec.error_count == 0
            ):
                termination_reason = "coverage_and_mutation_targets_reached"
                current_code = passing_code
                break

            if r_idx > 1:
                if (
                    cur_tuple[0] > best_score_tuple[0] + 0.01
                    or cur_tuple[1] > best_score_tuple[1] + 0.01
                    or cur_tuple[2] > best_score_tuple[2]
                ):
                    best_score_tuple = (
                        max(best_score_tuple[0], cur_tuple[0]),
                        max(best_score_tuple[1], cur_tuple[1]),
                        max(best_score_tuple[2], cur_tuple[2]),
                    )
                    stagnation = 0
                else:
                    stagnation += 1
                    reflexion_notes.append(
                        f"Round {r_idx}: No gain in branch coverage ({clean_exec.branch_coverage}%) or mutation score ({mut_score_this_round}%). Shift focus to uncovered arcs or surviving mutants."
                    )
                    if stagnation >= 2 and not repairable_failures and clean_exec.error_count == 0:
                        termination_reason = "dual_metric_stagnation"
                        current_code = passing_code
                        break
            else:
                best_score_tuple = cur_tuple

            if r_idx == self.max_rounds:
                current_code = passing_code
                break

            # Generate next round improvements (attribute tokens/time to the upcoming round)
            next_r_t0 = time.perf_counter()
            next_tok_b = self.llm.tracker.total_tokens
            exec_sum = (
                f"Active clean suite: Passed {clean_exec.passed_count}/{clean_exec.total_tests}, "
                f"Stmt Cov: {clean_exec.statement_coverage}%, Branch Cov: {clean_exec.branch_coverage}%, "
                f"Mutation Score: {mut_score_this_round if mut_score_this_round is not None else 'pending'}%"
            )
            uncov = extract_uncovered_context(sut_name, clean_exec.missing_lines, clean_exec.missing_branches)
            rep_fail_txt = self._format_failures(repairable_failures)
            next_prompt = build_v2_iteration_prompt(
                sut_name=sut_name,
                passing_code=passing_code,
                quarantined_names=list(quarantined.keys()),
                exec_summary=exec_sum,
                uncovered_ctx=uncov,
                repairable_failures=rep_fail_txt,
                surviving_mutants=surviving_mutants_for_prompt,
                reflexion_notes=reflexion_notes,
            )
            resp = self.llm.chat(sys_prompt, next_prompt)
            current_code = extract_python_code(resp.content)
            exec_res = run_pytest_coverage(current_code, sut_name)

        # Merge quarantined spec-violating bug tests back into the final delivered suite
        anchor_code = (
            best_passing_code
            if (self.enable_rollback_guard and best_passing_code)
            else (
                current_code
                if (self.enable_rollback_guard and current_code and check_syntax(current_code)[0])
                else passing_code
            )
        )
        if quarantined:
            header, final_map = split_test_functions(anchor_code) if (anchor_code and check_syntax(anchor_code)[0]) else (f"{IMPORT_HINT[sut_name]}\nimport pytest\n\n", {})
            header = _merge_helper_headers(header, [q.helper_header for q in quarantined.values()])
            for qname, qobj in quarantined.items():
                final_map[qname] = (
                    f"# [Oracle Guard: Confirmed SUT Defect | {qobj.spec_clause}]\n"
                    + qobj.source_code.strip()
                )
            final_delivered_code = assemble_test_module(header, final_map)
        else:
            final_delivered_code = anchor_code

        final_test_path.write_text(final_delivered_code, encoding="utf-8")
        final_exec = run_pytest_coverage(final_delivered_code, sut_name)
        final_mut = run_mutation_feedback(final_delivered_code, sut_name, max_mutants=self.mutation_budget)
        self._write_bug_report(bug_report_path, sut_name, mode, list(quarantined.values()))

        summary = AgentRunResult(
            mode=mode,
            sut_name=sut_name,
            rounds_executed=len(round_traces),
            termination_reason=termination_reason,
            final_test_path=str(final_test_path),
            bug_report_path=str(bug_report_path),
            trajectory_path=str(trajectory_path),
            token_usage=self.llm.tracker.to_dict(),
            total_elapsed_sec=round(time.perf_counter() - t_start, 2),
            final_execution=final_exec.to_dict(),
            final_mutation_score=final_mut.mutation_score,
            quarantined_bugs=[asdict(q) for q in quarantined.values()],
            round_traces=[asdict(t) for t in round_traces],
        )
        (output_dir / "summary.json").write_text(json.dumps(asdict(summary), indent=2, ensure_ascii=False), encoding="utf-8")
        return summary
