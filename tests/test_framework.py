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
