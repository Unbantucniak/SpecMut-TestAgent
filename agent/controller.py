"""
Closed-loop Testing Agent Controller supporting:
  - oneshot_code_only
  - oneshot_code_spec
  - v1_cov_code_only   (Coverage-guided iterative Agent, Code-Only)
  - v1_cov_code_spec   (Coverage-guided iterative Agent, Code+Spec; standard repair loop)
  - v2_specmut_code_spec (SpecMut-TestAgent v2: Coverage + AST Mutation + Oracle Guard + Reflexion)
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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
    ) -> None:
        self.llm = llm
        self.max_rounds = max_rounds
        self.mutation_budget = mutation_budget
        self.cov_target = cov_target
        self.mut_target = mut_target
        self.enable_rollback_guard = enable_rollback_guard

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
        if not is_iterative:
            _save_round_snapshot(1, current_code)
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
            for f in exec_res.failures:
                base_name = f.test_name.split("[", 1)[0]
                if f.category == "SPEC_ASSERTION_FAILURE":
                    if base_name in quarantined:
                        func_map.pop(base_name, None)
                        continue
                    if base_name in func_map:
                        verdict, clause, reason = self._judge_spec_failure(
                            sut_name, spec_text, base_name, func_map[base_name], f
                        )
                        if verdict == "SUT_DEFECT":
                            quarantined[base_name] = QuarantinedBugTest(
                                test_name=base_name,
                                source_code=func_map[base_name],
                                spec_clause=clause,
                                reason=reason,
                                failure_message=f.message,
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

            # Monotonic Passing-Pool Rollback Guard: never let a syntax-broken or regressed round clobber verified progress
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
                elif clean_exec.syntax_valid and clean_exec.passed_count > 0:
                    pool_metric = (clean_exec.branch_coverage, mut_score_this_round or 0.0, clean_exec.passed_count)
                    if best_clean_exec is None or (
                        pool_metric[0] >= best_pool_metric[0] - 0.01 and pool_metric[1] >= best_pool_metric[1] - 0.01
                    ) or (pool_metric[:2] > best_pool_metric[:2]):
                        best_passing_code = passing_code
                        best_clean_exec = clean_exec
                        best_surviving_mutants = surviving_mutants_for_prompt
                        best_mut_score = mut_score_this_round
                        best_pool_metric = pool_metric
                    elif best_clean_exec is not None and (
                        clean_exec.branch_coverage < best_clean_exec.branch_coverage - 1.0
                        or (mut_score_this_round or 0.0) < (best_mut_score or 0.0) - 2.0
                    ):
                        passing_code = best_passing_code
                        clean_exec = best_clean_exec
                        surviving_mutants_for_prompt = best_surviving_mutants
                        mut_score_this_round = best_mut_score
                        rolled_back = True
                        rollback_reason = "metric_regression"
                        reflexion_notes.append(
                            f"Round {r_idx}: Rolled back regressed suite to best verified passing pool (BranchCov={clean_exec.branch_coverage}%, MutScore={mut_score_this_round}%)."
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
                    if stagnation >= 2 and not repairable_failures:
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
