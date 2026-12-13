"""Unit and integration tests for SpecMut-TestAgent infrastructure (no LLM API calls)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.mutation_engine import ASTMutationEngine
from agent.tools import (
    SUT_DIR,
    assemble_test_module,
    check_syntax,
    extract_python_code,
    extract_uncovered_context,
    run_pytest_coverage,
    split_test_functions,
)
from benchmarks.bug_catalog import BUG_CATALOG
from experiments.evaluator import REF_FIXED_DIR, _collect_node_outcomes_on_source, evaluate_test_suite


MANUAL_FILES = {
    "order_processor": PROJECT_ROOT / "baselines" / "manual_course" / "test_order_manual_lab5.py",
    "calculator": PROJECT_ROOT / "baselines" / "manual_course" / "test_calculator_manual_lab2.py",
    "next_date": PROJECT_ROOT / "baselines" / "manual_course" / "test_next_date_manual_hw1.py",
}


@pytest.mark.parametrize("sut_name", ["order_processor", "calculator", "next_date"])
def test_manual_suites_pass_100_percent_on_fixed_reference(sut_name):
    res = run_pytest_coverage(
        MANUAL_FILES[sut_name].read_text(encoding="utf-8"),
        sut_name,
        sut_dir=REF_FIXED_DIR,
    )
    assert res.syntax_valid
    assert res.failed_count == 0, f"Unexpected failure on fixed {sut_name}: {res.failures}"
    assert res.error_count == 0


@pytest.mark.parametrize("sut_name", ["order_processor", "calculator", "next_date"])
def test_single_bug_patches_are_valid_and_effective(sut_name):
    src = (SUT_DIR / f"{sut_name}.py").read_text(encoding="utf-8")
    for bug in BUG_CATALOG[sut_name]:
        patched = bug.patch_fn(src)
        assert patched != src, f"Patch for {bug.bug_id} did not modify {sut_name}.py"
        ast.parse(patched)


def test_mutation_engine_ignores_baseline_failing_tests():
    # A test that fails on the unmutated SUT must NOT inflate mutation score by falsely "killing" mutants
    failing_only_test = (
        "from sut.next_date import next_date\n"
        "def test_exposes_bug_only():\n"
        "    assert next_date(2000, 2, 28) == '2000-02-29'\n"
    )
    engine = ASTMutationEngine(max_mutants=25)
    rep = engine.evaluate(SUT_DIR / "next_date.py", failing_only_test, sut_name="next_date")
    assert rep.total_mutants > 0
    assert rep.baseline_passing_count == 0
    assert rep.baseline_failing_count == 1
    assert rep.mutation_score == 0.0


def test_tools_coverage_and_failure_triage():
    code = (
        "from sut.next_date import next_date\n"
        "def test_ok():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
        "def test_spec_fail():\n"
        "    assert next_date(2000, 2, 28) == '2000-02-29'\n"
        "def test_harness_err():\n"
        "    assert nonexistent_symbol == 1\n"
    )
    res = run_pytest_coverage(code, "next_date")
    assert res.passed_count == 1
    assert res.failed_count == 2
    assert 0.0 < res.statement_coverage < 100.0
    cats = {f.test_name: f.category for f in res.failures}
    assert cats["test_spec_fail"] == "SPEC_ASSERTION_FAILURE"
    assert cats["test_harness_err"] == "HARNESS_OR_SYNTAX_ERROR"
    ctx = extract_uncovered_context("next_date", res.missing_lines, res.missing_branches)
    assert ">>" in ctx


def test_split_and_reassemble_tests():
    sample = (
        "import pytest\n"
        "from sut.next_date import next_date\n\n"
        "def test_one():\n"
        "    assert next_date(2024, 1, 1) == '2024-01-02'\n\n"
        "def test_two():\n"
        "    assert next_date(2024, 1, 2) == '2024-01-03'\n"
    )
    header, funcs = split_test_functions(sample)
    assert set(funcs.keys()) == {"test_one", "test_two"}
    rebuilt = assemble_test_module(header, {"test_one": funcs["test_one"]})
    assert "test_one" in rebuilt and "test_two" not in rebuilt
    assert check_syntax(rebuilt)[0]
    assert extract_python_code("```python\nx = 1\n```") == "x = 1\n"


def test_evaluator_2x2_classification(tmp_path):
    # One TN, one TP (ND-B2), one FP, one Whitewashed (locks ND-B2 buggy behavior)
    suite = tmp_path / "test_mix.py"
    suite.write_text(
        "from sut.next_date import next_date\n"
        "def test_tn():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
        "def test_tp():\n"
        "    assert next_date(2000, 2, 28) == '2000-02-29'\n"
        "def test_fp():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-99'\n"
        "def test_whitewashed():\n"
        "    assert next_date(2000, 2, 28) == '2000-03-01'\n",
        encoding="utf-8",
    )
    rep = evaluate_test_suite(suite, "next_date", "synthetic_mix", mutation_budget=20)
    assert rep.tn_test_count == 1
    assert rep.tp_test_count == 1
    assert rep.fp_test_count == 1
    assert rep.whitewashed_test_count == 1
    assert rep.detected_bug_ids == ["ND-B2"]


def test_oracle_guard_all_tests_quarantined(tmp_path):
    """When every test in a round fails as SUT_DEFECT, quarantined tests must be removed even if func_map empties."""
    import json
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.step = 0
            self.prompts = []

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.step += 1
            self.prompts.append(user_prompt)
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Leap year 400","reason":"2000 is leap."}',
                    stats=self.tracker.calls[-1],
                )
            if self.step == 1:
                # Round 1 produces ONLY a failing defect test
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_only_bug():\n"
                    "    assert next_date(2000, 2, 28) == '2000-02-29'\n"
                    "```"
                )
            else:
                # Round 2 adds a passing regression test
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_normal_day():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
                    "```"
                )
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    fake_llm = _FakeLLM()
    ctrl = SpecMutAgentController(llm=fake_llm, max_rounds=2, mutation_budget=10)
    res = ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)

    # Round 1 trace must show 0 tests in active regression pool and 1 quarantined (NOT leaving test_only_bug in active pool)
    assert res.round_traces[0]["total_tests"] == 0
    assert res.round_traces[0]["quarantined_count"] == 1
    assert len(res.quarantined_bugs) == 1
    assert res.quarantined_bugs[0]["test_name"] == "test_only_bug"
    # Second generation prompt must NOT include test_only_bug inside passing_code
    gen_prompts = [p for p in fake_llm.prompts if "Current Clean Passing Regression Tests" in p]
    assert gen_prompts and "def test_only_bug" not in gen_prompts[0].split("### Current Clean Passing Regression Tests")[1]
    # Final merged suite preserves both the clean test and the quarantined defect test
    final_code = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    assert "def test_normal_day" in final_code
    assert "def test_only_bug" in final_code


def test_v2_round_tokens_sum_to_total_and_logs_rollback(tmp_path):
    """Verify per-round LLM tokens telescope to summary total_tokens and rollback events set rolled_back."""
    import json
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.step = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.step += 1
            tok_map = {1: 100, 2: 150, 3: 200}
            tok = tok_map[self.step]
            self.tracker.calls.append(LLMCallStats(prompt_tokens=tok // 2, completion_tokens=tok - tok // 2, total_tokens=tok))
            if self.step == 1:
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_r1_pass():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
                    "```"
                )
            elif self.step == 2:
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_r1_pass():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n\n"
                    "def test_r2_pass():\n"
                    "    assert next_date(2024, 2, 28) == '2024-02-29'\n"
                    "```"
                )
            else:
                code = "```python\ndef test_broken(:\n    pass\n```"
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=3, mutation_budget=5)
    res = ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)

    assert len(res.round_traces) == 3
    assert [t["llm_tokens_this_round"] for t in res.round_traces] == [100, 150, 200]
    assert sum(t["llm_tokens_this_round"] for t in res.round_traces) == res.token_usage["total_tokens"] == 450
    assert res.round_traces[0]["rolled_back"] is False
    assert res.round_traces[2]["rolled_back"] is True
    assert "RolledBack=syntax_invalid_or_empty" in res.round_traces[2]["notes"]

    saved_traces = [json.loads(line) for line in (tmp_path / "trajectory.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert saved_traces == res.round_traces


def test_quarantined_test_not_overwritten_by_same_name_whitewash(tmp_path):
    """If the LLM re-emits a quarantined test name with a whitewashed assertion, final merge restores the frozen defect test."""
    from pathlib import Path
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult
    from agent.tools import run_pytest_coverage

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.step = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.step += 1
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap year","reason":"2000 is leap."}',
                    stats=self.tracker.calls[-1],
                )
            if self.step == 1:
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_century_leap():\n"
                    "    assert next_date(2000, 2, 28) == '2000-02-29'\n"
                    "```"
                )
            else:
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_century_leap():\n"
                    "    assert next_date(2000, 2, 28) == '2000-03-01'\n\n"
                    "def test_regular_day():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
                    "```"
                )
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=2, mutation_budget=10)
    ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)
    final_code = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    assert "'2000-02-29'" in final_code
    assert "'2000-03-01'" not in final_code
    # Must fail on buggy SUT (defect exposed) and pass 100% on fixed reference
    assert run_pytest_coverage(final_code, "next_date").failed_count == 1
    ref_exec = run_pytest_coverage(final_code, "next_date", sut_dir=Path(__file__).resolve().parent.parent / "benchmarks" / "reference_fixed")
    assert ref_exec.passed_count == 2 and ref_exec.failed_count == 0
    # Per-round snapshots must exist for auditability
    assert (tmp_path / "rounds" / "round_1.py").exists()
    assert (tmp_path / "rounds" / "round_2.py").exists()


def test_oracle_guard_handles_parametrized_and_trailing_helpers(tmp_path):
    """Parametrized tests trigger Oracle Judge via base name, and trailing helpers survive split/reassembly."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.judge_calls = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                self.judge_calls += 1
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap","reason":"2000 is leap."}',
                    stats=self.tracker.calls[-1],
                )
            code = (
                "```python\n"
                "import pytest\n"
                "from sut.next_date import next_date\n\n"
                "def test_normal():\n"
                "    y, m, d = _build_date()\n"
                "    assert next_date(y, m, d) == '2024-03-02'\n\n"
                "@pytest.mark.parametrize('year,expected', [(2000, '2000-02-29')])\n"
                "def test_leap_param(year, expected):\n"
                "    assert next_date(year, 2, 28) == expected\n\n"
                "def _build_date():\n"
                "    return (2024, 3, 1)\n"
                "```"
            )
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    fake = _FakeLLM()
    ctrl = SpecMutAgentController(llm=fake, max_rounds=1, mutation_budget=5)
    res = ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)
    assert fake.judge_calls == 1
    assert len(res.quarantined_bugs) == 1 and res.quarantined_bugs[0]["test_name"] == "test_leap_param"
    final_code = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    assert "def _build_date():" in final_code
    assert "@pytest.mark.parametrize" in final_code


def test_mutant_diffs_show_actual_change_and_no_identity_mutants():
    """Verify AST mutants contain zero identity mutants and every diff snippet displays the real mutation."""
    import ast
    from pathlib import Path
    from agent.mutation_engine import ASTMutationEngine

    eng = ASTMutationEngine(max_mutants=80)
    sut_dir = Path(__file__).resolve().parent.parent / "sut"
    for sut in ("order_processor.py", "calculator.py", "next_date.py"):
        src = (sut_dir / sut).read_text(encoding="utf-8")
        canon = ast.unparse(ast.parse(src))
        muts = eng.generate_mutants(src, sut)
        assert muts
        identical = [m.mutant_id for m in muts if m.mutated_source == canon]
        assert identical == [], f"{sut} produced identity mutants: {identical}"
        diffs = [m.diff_snippet for m in muts]
        for m in muts:
            diff_lines = m.diff_snippet.splitlines()
            assert any(ln.startswith("-") and not ln.startswith("---") for ln in diff_lines), f"Missing '-' hunk in {sut}/{m.mutant_id}"
            assert any(ln.startswith("+") and not ln.startswith("+++") for ln in diff_lines), f"Missing '+' hunk in {sut}/{m.mutant_id}"
        assert len(set(diffs)) == len(diffs), f"Duplicate diffs detected in {sut}"


def test_rollback_guard_before_after_same_input_comparison(tmp_path):
    """On identical calculator Round-1 + truncated Round-2 inputs, guard=False loses passing tests while guard=True rolls back cleanly."""
    from experiments.demo_rollback_ablation import ScriptedTruncationLLM
    from agent.controller import SpecMutAgentController

    res_no_guard = SpecMutAgentController(
        llm=ScriptedTruncationLLM(),
        max_rounds=2,
        mutation_budget=20,
        enable_rollback_guard=False,
    ).run(sut_name="calculator", mode="v2_specmut_code_spec", output_dir=tmp_path / "before")

    res_with_guard = SpecMutAgentController(
        llm=ScriptedTruncationLLM(),
        max_rounds=2,
        mutation_budget=20,
        enable_rollback_guard=True,
    ).run(sut_name="calculator", mode="v2_specmut_code_spec", output_dir=tmp_path / "after")

    assert res_no_guard.round_traces[1]["syntax_valid"] is False
    assert res_no_guard.round_traces[1]["branch_coverage"] == 0.0
    assert res_no_guard.round_traces[1]["rolled_back"] is False
    assert res_no_guard.final_execution["passed_count"] == 0
    assert res_no_guard.final_mutation_score == 0.0

    assert res_with_guard.round_traces[1]["syntax_valid"] is True
    assert res_with_guard.round_traces[1]["rolled_back"] is True
    assert res_with_guard.final_execution["passed_count"] >= 5
    assert res_with_guard.final_execution["branch_coverage"] > 40.0
    assert res_with_guard.final_mutation_score > 0.0
    assert len(res_with_guard.quarantined_bugs) == 2


def test_xfail_and_skip_counts_in_tools_and_evaluator(tmp_path):
    """Verify xfail/skip/xpass/collected counts are tracked distinctly and runxfail exposes full assertions."""
    from agent.tools import run_pytest_coverage
    from experiments.evaluator import evaluate_test_suite

    code = (
        "import pytest\n"
        "from sut.next_date import next_date\n\n"
        "def test_pass():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n\n"
        "@pytest.mark.skip(reason='skip demo')\n"
        "def test_skipped():\n"
        "    assert False\n\n"
        "@pytest.mark.xfail(reason='known ND-B2')\n"
        "def test_xfail_bug():\n"
        "    assert next_date(2000, 2, 28) == '2000-02-29'\n"
    )
    res_def = run_pytest_coverage(code, "next_date", runxfail=False)
    assert res_def.collected_count == 3
    assert res_def.passed_count == 1
    assert res_def.skipped_count == 1
    assert res_def.xfail_count == 1
    assert res_def.failed_count == 0

    res_rx = run_pytest_coverage(code, "next_date", runxfail=True)
    assert res_rx.collected_count == 3
    assert res_rx.passed_count == 1
    assert res_rx.skipped_count == 1
    assert res_rx.xfail_count == 0
    assert res_rx.failed_count == 1

    tf = tmp_path / "test_xfail_eval.py"
    tf.write_text(code, encoding="utf-8")
    rep = evaluate_test_suite(tf, "next_date", "xfail_demo", mutation_budget=15)
    assert rep.detected_bug_ids == []
    assert rep.xfail_on_buggy == 1
    assert rep.skipped_on_buggy == 1
    assert rep.unclassified_test_count == 2
    assert rep.runxfail_summary is not None
    assert rep.runxfail_summary["detected_bug_ids"] == ["ND-B2"]


def test_quarantined_test_preserves_required_helper_when_later_round_drops_it(tmp_path):
    """If Round 1 defect test uses a helper dropped by Round 2, final merge restores the helper so defect test stays executable."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult
    from agent.tools import run_pytest_coverage

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.step = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.step += 1
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap","reason":"2000 is leap"}',
                    stats=self.tracker.calls[-1],
                )
            if self.step == 1:
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def _expected_leap():\n"
                    "    return '2000-02-29'\n\n"
                    "def test_bug_with_helper():\n"
                    "    assert next_date(2000, 2, 28) == _expected_leap()\n"
                    "```"
                )
            else:
                # Round 2 omits _expected_leap!
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_regular():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
                    "```"
                )
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=2, mutation_budget=10)
    ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)
    final_code = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    assert "def _expected_leap():" in final_code
    exec_res = run_pytest_coverage(final_code, "next_date")
    assert exec_res.passed_count == 1
    assert exec_res.failed_count == 1
    assert exec_res.failures[0].exception_type == "AssertionError"


def test_parametrized_mixed_pass_fail_splits_without_freezing_passing_cases(tmp_path):
    """A mixed @pytest.mark.parametrize function freezes only the failing defect case while keeping passing cases active."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.judge_calls = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                self.judge_calls += 1
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap","reason":"2000 is leap"}',
                    stats=self.tracker.calls[-1],
                )
            code = (
                "```python\n"
                "import pytest\n"
                "from sut.next_date import next_date\n\n"
                "@pytest.mark.parametrize('y,m,d,expected', [\n"
                "    (2024, 3, 1, '2024-03-02'),\n"
                "    (2000, 2, 28, '2000-02-29'),\n"
                "    (2023, 12, 31, '2024-01-01'),\n"
                "])\n"
                "def test_dates(y, m, d, expected):\n"
                "    assert next_date(y, m, d) == expected\n"
                "```"
            )
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=1, mutation_budget=10)
    res = ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)
    # Active clean regression pool after Round 1 triage retains the 2 passing parametrized cases
    assert res.round_traces[0]["passed_count"] == 2
    assert res.round_traces[0]["failed_count"] == 0
    assert len(res.quarantined_bugs) == 1
    assert res.quarantined_bugs[0]["test_name"] == "test_dates_defect"
    assert res.final_execution["passed_count"] == 2
    assert res.final_execution["failed_count"] == 1


def test_best_passing_pool_excludes_repairable_failures(tmp_path):
    """Best passing pool must never be locked onto a suite that still has repairable TEST_BUG failures."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.step = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.step += 1
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"TEST_BUG","spec_clause":"Regular day","reason":"Wrong test expectation"}',
                    stats=self.tracker.calls[-1],
                )
            if self.step <= 2:
                # Round 1: 1 passing test + 1 TEST_BUG failure (self.step=1 gen, self.step=2 judge)
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_ok():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n\n"
                    "def test_bad_expectation():\n"
                    "    assert next_date(2024, 3, 2) == '2024-03-99'\n"
                    "```"
                )
                return TupleResult(content=code, stats=self.tracker.calls[-1])
            # Round 2 fixes the TEST_BUG cleanly
            code = (
                "```python\n"
                "from sut.next_date import next_date\n\n"
                "def test_ok():\n"
                "    assert next_date(2024, 3, 1) == '2024-03-02'\n\n"
                "def test_fixed_expectation():\n"
                "    assert next_date(2024, 3, 2) == '2024-03-03'\n"
                "```"
            )
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=2, mutation_budget=10)
    res = ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)
    assert res.final_execution["passed_count"] == 2
    assert res.final_execution["failed_count"] == 0
    assert "test_bad_expectation" not in (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")


def test_consecutive_syntax_errors_roll_back_cleanly(tmp_path):
    """Consecutive syntax-broken rounds must roll back repeatedly to Round 1 best_passing_code without clobbering."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.step = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.step += 1
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if self.step == 1:
                code = (
                    "```python\n"
                    "from sut.next_date import next_date\n\n"
                    "def test_ok():\n"
                    "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
                    "```"
                )
            else:
                code = "```python\ndef test_broken(:\n```"
            return TupleResult(content=code, stats=self.tracker.calls[-1])

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=3, mutation_budget=10)
    res = ctrl.run(sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path)
    assert res.round_traces[0]["rolled_back"] is False
    assert res.round_traces[1]["rolled_back"] is True
    assert res.round_traces[2]["rolled_back"] is True
    assert res.final_execution["passed_count"] == 1
    assert res.final_execution["syntax_valid"] is True


def test_oneshot_mode_saves_round1_snapshot(tmp_path):
    """Single-shot modes must also archive rounds/round_1.py for consistent auditability."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            return TupleResult(
                content="```python\nfrom sut.next_date import next_date\ndef test_ok():\n    assert next_date(2024,3,1)=='2024-03-02'\n```",
                stats=self.tracker.calls[-1],
            )

    ctrl = SpecMutAgentController(llm=_FakeLLM(), max_rounds=5, mutation_budget=5)
    ctrl.run(sut_name="next_date", mode="oneshot_code_spec", output_dir=tmp_path)
    assert (tmp_path / "rounds" / "round_1.py").exists()


def test_parametrized_explicit_ids_sync_and_reassemble(tmp_path):
    """Explicit ids=[...] list must slice alongside argvalues without triggering pytest collection errors."""
    from agent.controller import SpecMutAgentController, _split_mixed_parametrized_func
    from agent.tools import run_pytest_coverage
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    func_src = (
        "@pytest.mark.parametrize(\n"
        '    "y,m,d,expected",\n'
        "    [\n"
        '        (2024, 3, 1, "2024-03-02"),\n'
        '        (2000, 2, 28, "2000-02-29"),\n'
        '        (2023, 12, 31, "2024-01-01"),\n'
        "    ],\n"
        '    ids=["simple", "leap", "year_end"],\n'
        ")\n"
        "def test_dates(y, m, d, expected):\n"
        "    assert next_date(y, m, d) == expected\n"
    )
    split_res = _split_mixed_parametrized_func(func_src, {1}, "test_dates_defect")
    assert split_res is not None
    pass_src, fail_src = split_res
    assert "ids=['simple', 'year_end']" in pass_src or 'ids=["simple", "year_end"]' in pass_src
    assert "ids=['leap']" in fail_src or 'ids=["leap"]' in fail_src

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.judge_calls = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                self.judge_calls += 1
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap","reason":"2000 is leap."}',
                    stats=self.tracker.calls[-1],
                )
            return TupleResult(
                content=f"```python\nimport pytest\nfrom sut.next_date import next_date\n\n{func_src}\n```",
                stats=self.tracker.calls[-1],
            )

    res = SpecMutAgentController(llm=_FakeLLM(), max_rounds=1, mutation_budget=5).run(
        sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path
    )
    delivered = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    exec_final = run_pytest_coverage(delivered, "next_date")
    assert exec_final.collected_count == 3
    assert exec_final.error_count == 0
    assert exec_final.passed_count == 2
    assert exec_final.failed_count == 1
    assert len(res.quarantined_bugs) == 1


def test_parametrized_pytest_param_with_fixture_preserves_marks(tmp_path):
    """Splitting pytest.param(..., id=...) with fixture dependencies must keep valid collection and outcomes."""
    from agent.controller import SpecMutAgentController
    from agent.tools import run_pytest_coverage
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    suite = (
        "import pytest\n"
        "from sut.next_date import next_date\n\n"
        "@pytest.fixture\n"
        "def feb_day():\n"
        "    return 28\n\n"
        "@pytest.mark.parametrize(\n"
        "    'year,expected',\n"
        "    [\n"
        "        pytest.param(2024, '2024-02-29', id='yr2024'),\n"
        "        pytest.param(2000, '2000-02-29', marks=pytest.mark.smoke, id='yr2000'),\n"
        "    ],\n"
        ")\n"
        "def test_feb(year, expected, feb_day):\n"
        "    assert next_date(year, 2, feb_day) == expected\n"
    )

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap","reason":"2000 is leap."}',
                    stats=self.tracker.calls[-1],
                )
            return TupleResult(content=f"```python\n{suite}```", stats=self.tracker.calls[-1])

    SpecMutAgentController(llm=_FakeLLM(), max_rounds=1, mutation_budget=5).run(
        sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path
    )
    delivered = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    exec_final = run_pytest_coverage(delivered, "next_date")
    assert exec_final.collected_count == 2
    assert exec_final.error_count == 0
    assert exec_final.passed_count == 1
    assert exec_final.failed_count == 1


def test_parametrized_complex_ast_falls_back_safely(tmp_path):
    """Stacked @pytest.mark.parametrize and dynamic variable ids=MY_IDS must fall back cleanly to whole-function quarantine."""
    from agent.controller import SpecMutAgentController, _split_mixed_parametrized_func
    from agent.tools import run_pytest_coverage
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    stacked_src = (
        "@pytest.mark.parametrize('m', [2])\n"
        "@pytest.mark.parametrize('y,expected', [(2024, '2024-02-29'), (2000, '2000-02-29')])\n"
        "def test_stacked(y, expected, m):\n"
        "    assert next_date(y, m, 28) == expected\n"
    )
    dynamic_ids_src = (
        "@pytest.mark.parametrize('y,expected', [(2024, '2024-02-29'), (2000, '2000-02-29')], ids=MY_IDS)\n"
        "def test_dyn_ids(y, expected):\n"
        "    assert next_date(y, 2, 28) == expected\n"
    )
    assert _split_mixed_parametrized_func(stacked_src, {1}, "test_stacked_defect") is None
    assert _split_mixed_parametrized_func(dynamic_ids_src, {1}, "test_dyn_ids_defect") is None

    suite = (
        "import pytest\n"
        "from sut.next_date import next_date\n"
        "MY_IDS = ['ok_2024', 'bug_2000']\n\n"
        "def test_anchor():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n\n"
        f"{dynamic_ids_src}"
    )

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"SUT_DEFECT","spec_clause":"Century leap","reason":"2000 is leap."}',
                    stats=self.tracker.calls[-1],
                )
            return TupleResult(content=f"```python\n{suite}```", stats=self.tracker.calls[-1])

    res = SpecMutAgentController(llm=_FakeLLM(), max_rounds=1, mutation_budget=5).run(
        sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path
    )
    delivered = (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")
    exec_final = run_pytest_coverage(delivered, "next_date")
    assert exec_final.collected_count == 3
    assert exec_final.error_count == 0
    assert exec_final.passed_count == 2
    assert exec_final.failed_count == 1
    assert len(res.quarantined_bugs) == 1


def test_rollback_blocks_promotion_when_mutation_drops_even_if_branch_rises(tmp_path):
    """If branch_cov rises slightly while mutation_score drops >2.0 pp, controller must NOT promote and must roll back."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    # Round 1: high mut score on normal+boundary cases (checks return string strictly)
    r1_code = (
        "```python\n"
        "import pytest\n"
        "from sut.next_date import next_date, is_leap_year, days_in_month\n\n"
        "def test_strong_r1():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
        "    assert next_date(2024, 2, 28) == '2024-02-29'\n"
        "    assert next_date(2023, 2, 28) == '2023-03-01'\n"
        "    assert next_date(2023, 12, 31) == '2024-01-01'\n"
        "    assert next_date(2023, 4, 30) == '2023-05-01'\n"
        "    assert is_leap_year(2024) is True\n"
        "    assert is_leap_year(1900) is False\n"
        "    assert days_in_month(2024, 2) == 29\n"
        "    assert days_in_month(2023, 2) == 28\n"
        "    assert days_in_month(2023, 4) == 30\n"
        "    with pytest.raises(ValueError): next_date(1581, 1, 1)\n"
        "    with pytest.raises(ValueError): next_date(2023, 13, 1)\n"
        "    with pytest.raises(ValueError): next_date(2023, 1, 32)\n"
        "```"
    )
    # Round 2: hits an extra branch (1582 skip branch) so branch_cov increases,
    # BUT drops strict functional assertions so mut_score plunges > 2.0 pp!
    r2_code = (
        "```python\n"
        "from sut.next_date import next_date\n\n"
        "def test_weak_r2():\n"
        "    assert isinstance(next_date(1582, 10, 4), str)\n"
        "    assert isinstance(next_date(2024, 1, 1), str)\n"
        "    assert isinstance(next_date(2023, 2, 28), str)\n"
        "```"
    )

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.calls = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.calls += 1
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            return TupleResult(content=(r1_code if self.calls == 1 else r2_code), stats=self.tracker.calls[-1])

    res = SpecMutAgentController(llm=_FakeLLM(), max_rounds=2, mutation_budget=40).run(
        sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path
    )
    assert res.round_traces[1]["rolled_back"] is True
    assert "metric_regression" in res.round_traces[1]["notes"]
    assert "test_strong_r1" in (tmp_path / "test_next_date_generated.py").read_text(encoding="utf-8")


def test_stagnation_does_not_terminate_while_repairable_failures_exist(tmp_path):
    """Controller must NOT terminate for stagnation while repairable TEST_BUG failures remain."""
    from agent.controller import SpecMutAgentController
    from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult

    r1_2 = (
        "```python\n"
        "from sut.next_date import next_date\n"
        "def test_ok():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
        "def test_bad():\n"
        "    assert next_date(2024, 3, 2) == 'WRONG'\n"
        "```"
    )
    r3 = (
        "```python\n"
        "from sut.next_date import next_date\n"
        "def test_ok():\n"
        "    assert next_date(2024, 3, 1) == '2024-03-02'\n"
        "def test_fixed():\n"
        "    assert next_date(2024, 3, 2) == '2024-03-03'\n"
        "```"
    )

    class _FakeLLM:
        def __init__(self):
            self.tracker = TokenBudgetTracker()
            self.gen = 0

        def chat(self, system_prompt, user_prompt, temperature=None, max_retries=3):
            self.tracker.calls.append(LLMCallStats(prompt_tokens=10, completion_tokens=10, total_tokens=20))
            if "Oracle Judge" in system_prompt:
                return TupleResult(
                    content='{"verdict":"TEST_BUG","spec_clause":"Spec","reason":"Wrong expected date"}',
                    stats=self.tracker.calls[-1],
                )
            self.gen += 1
            return TupleResult(content=(r3 if self.gen >= 3 else r1_2), stats=self.tracker.calls[-1])

    # stagnation after R2 is 1; R3 repairs the failure -> should run all 3 rounds and finish cleanly
    res = SpecMutAgentController(llm=_FakeLLM(), max_rounds=3, mutation_budget=5).run(
        sut_name="next_date", mode="v2_specmut_code_spec", output_dir=tmp_path
    )
    assert res.rounds_executed == 3
    assert res.final_execution["failed_count"] == 0


def test_mutation_engine_raises_on_empty_filtered_nodeids():
    """Filtering non-empty allowed_nodeids down to 0 baseline passing tests must raise ValueError instead of silent 0%."""
    from pathlib import Path
    import pytest
    from agent.mutation_engine import ASTMutationEngine

    eng = ASTMutationEngine(max_mutants=10)
    sut_path = Path(__file__).resolve().parent.parent / "sut" / "next_date.py"
    code = "from sut.next_date import next_date\ndef test_ok():\n    assert next_date(2024, 3, 1) == '2024-03-02'\n"
    with pytest.raises(ValueError, match="matched 0"):
        eng.evaluate(sut_path, code, sut_name="next_date", allowed_nodeids={"test_eval.py::nonexistent_test"})


def test_passing_whitewash_risk_screener_captures_history_case_without_ref_access():
    """Static AST screener flags internal-state attribute checks adjacent to quarantined methods without reading reference fixes."""
    import json
    from pathlib import Path
    from agent.tools import identify_passing_whitewash_risks, split_test_functions

    res_dir = Path(__file__).resolve().parent.parent / "results" / "v2_specmut_code_spec" / "calculator"
    calc_sum = json.loads((res_dir / "summary.json").read_text(encoding="utf-8"))
    calc_code = (res_dir / "test_calculator_generated.py").read_text(encoding="utf-8")
    _, fmap = split_test_functions(calc_code)
    q_names = {q["test_name"] for q in calc_sum["quarantined_bugs"]}
    q_sources = [q["source_code"] for q in calc_sum["quarantined_bugs"]]
    passing_code = "\n\n".join(src for name, src in fmap.items() if name not in q_names)
    risks = identify_passing_whitewash_risks(passing_code, q_sources)
    names = {r["test_name"] for r in risks}
    assert "test_operator_at_start_initializes_history" in names
    assert len(risks) < len(fmap) - len(q_names)


def test_oracle_guard_selective_ablation_preserves_defects_and_repairs_test_bug(tmp_path):
    """Selective ablation verifies Oracle Guard freezes SUT_DEFECT while routing genuine TEST_BUG to repair."""
    from experiments.demo_oracle_guard_ablation import ScriptedOracleGuardAblationLLM
    from agent.controller import SpecMutAgentController
    from experiments.evaluator import evaluate_test_suite

    res_off = SpecMutAgentController(
        llm=ScriptedOracleGuardAblationLLM(),
        max_rounds=2,
        mutation_budget=20,
        enable_oracle_guard=False,
    ).run(sut_name="order_processor", mode="v2_specmut_code_spec", output_dir=tmp_path / "off")
    ev_off = evaluate_test_suite(tmp_path / "off" / "test_order_processor_generated.py", "order_processor", "off")

    res_on = SpecMutAgentController(
        llm=ScriptedOracleGuardAblationLLM(),
        max_rounds=2,
        mutation_budget=20,
        enable_oracle_guard=True,
    ).run(sut_name="order_processor", mode="v2_specmut_code_spec", output_dir=tmp_path / "on")
    ev_on = evaluate_test_suite(tmp_path / "on" / "test_order_processor_generated.py", "order_processor", "on")

    assert len(res_off.quarantined_bugs) == 0
    assert ev_off.whitewashed_test_count == 2
    assert len(ev_off.detected_bug_ids) == 0

    assert len(res_on.quarantined_bugs) == 2
    assert ev_on.whitewashed_test_count == 0
    assert ev_on.fp_test_count == 0
    assert set(ev_on.detected_bug_ids) == {"EC-B1", "EC-B2"}


