"""
Prompt engineering templates for SpecMut-TestAgent and its ablation/baseline variants:
  1. oneshot_code_only
  2. oneshot_code_spec
  3. v1_cov_code_only
  4. v1_cov_code_spec
  5. v2_specmut_code_spec (Coverage + Mutation + Oracle Guard + Reflexion)
"""

from __future__ import annotations

from typing import Dict, List


IMPORT_HINT = {
    "order_processor": "from sut.order_processor import process_order, PRODUCT_DATABASE, COUPON_DATABASE",
    "calculator": "from sut.calculator import Calculator",
    "next_date": "from sut.next_date import next_date, is_leap_year, days_in_month",
}


SYSTEM_TEST_GEN = """You are an expert Python Software Testing Engineer specializing in white-box branch testing, specification-based black-box testing (equivalence partitioning & boundary value analysis), and mutation testing.

Rules for generated pytest modules:
1. Output ONLY valid, runnable Python pytest code inside a single ```python ... ``` code block.
2. Always import the SUT using:
   {import_hint}
3. Write clear, independent `def test_<descriptive_name>():` functions (avoid opaque giant `@pytest.mark.parametrize` blocks when testing distinct defect scenarios so each scenario is individually inspectable).
4. Use standard `assert` and `pytest.raises(...)` (with `pytest.approx(...)` for floats where appropriate).
5. Never mock, monkeypatch, or modify SUT code or SUT module globals.
6. CRITICAL ORACLE RULE: When a requirement specification is provided, derive ALL expected outputs strictly from the specification — NEVER adjust an expected value to match buggy SUT behavior!"""


SYSTEM_ORACLE_JUDGE = """You are a strict Software Quality Assurance Oracle Judge.
Given a requirement specification, a failing pytest function, and the observed runtime failure traceback, determine whether the failure indicates:
- "SUT_DEFECT": The test input and expected output faithfully follow the specification, and the SUT implementation violated the specification.
- "TEST_BUG": The test itself misread the specification, used invalid input assumptions, or has a faulty test assertion/setup.

Respond ONLY in valid JSON with keys:
{
  "verdict": "SUT_DEFECT" or "TEST_BUG",
  "spec_clause": "short reference to the violated rule or test mistake",
  "reason": "one-sentence justification"
}"""


def build_initial_prompt(
    sut_name: str,
    numbered_source: str,
    spec_text: str | None,
    mode: str,
) -> str:
    import_hint = IMPORT_HINT[sut_name]
    parts = [
        f"Target Module: `sut/{sut_name}.py`",
        f"Required import: `{import_hint}`",
        "",
        "### Source Code (with line numbers)",
        "```python",
        numbered_source,
        "```",
    ]
    if spec_text:
        parts.extend([
            "",
            "### Requirement Specification (Authoritative Ground Truth for Test Oracles)",
            spec_text,
        ])
    else:
        parts.extend([
            "",
            "### Note",
            "No external specification is provided. Infer intended behavior carefully from function signatures, docstrings, comments, and domain conventions.",
        ])

    if mode == "v2_specmut_code_spec":
        parts.extend([
            "",
            "### Testing Objective",
            "Design a comprehensive pytest suite covering:",
            "1. Equivalence classes & boundary values (including invalid inputs, edge thresholds, and domain limits).",
            "2. White-box control-flow paths and compound boolean condition combinations (independent condition effects).",
            "3. Subtle specification-vs-implementation discrepancies (derive expected assertions strictly from the Requirement Specification, NOT by tracing buggy branches).",
            "Write each distinct test scenario as its own `def test_...():` function with a brief 1-line docstring explaining what spec rule or branch it verifies.",
        ])
    else:
        parts.extend([
            "",
            "### Testing Objective",
            "Write a comprehensive pytest test suite for this module to achieve high branch coverage and detect any defects.",
            "Write independent `def test_...():` functions.",
        ])
    return "\n".join(parts)


def build_v1_iteration_prompt(
    sut_name: str,
    current_code: str,
    exec_summary: str,
    uncovered_ctx: str,
    failure_details: str,
) -> str:
    return f"""Continue improving the pytest suite for `sut/{sut_name}.py`.

### Current Execution & Coverage Summary
{exec_summary}

### Failing Tests / Errors to Fix
{failure_details if failure_details else "None"}

### Uncovered Lines & Branches
```python
{uncovered_ctx}
```

### Current Test File
```python
{current_code}
```

Instructions:
- Fix any failing or errored tests so the test suite executes cleanly, AND add new `def test_...():` functions targeting the uncovered lines and missing branches above.
- Output the COMPLETE updated pytest module in a single ```python ... ``` block."""


def build_v2_iteration_prompt(
    sut_name: str,
    passing_code: str,
    quarantined_names: List[str],
    exec_summary: str,
    uncovered_ctx: str,
    repairable_failures: str,
    surviving_mutants: List[Dict],
    reflexion_notes: List[str],
) -> str:
    mut_block = "No surviving mutants tested yet (coverage phase first)."
    if surviving_mutants:
        lines = []
        for m in surviving_mutants:
            lines.append(f"- [{m['mutant_id']} | {m['operator']}] {m['description']}\n```diff\n{m['diff']}\n```")
        mut_block = "\n".join(lines)

    refl_block = "\n".join(f"- {n}" for n in reflexion_notes[-5:]) if reflexion_notes else "None yet."
    quar_note = (
        f"NOTE: {len(quarantined_names)} spec-backed bug-detector tests are ALREADY quarantined safely by Oracle Guard ({', '.join(quarantined_names)}). Do NOT duplicate or weaken them."
        if quarantined_names
        else "None quarantined yet."
    )

    return f"""You are in an iterative Spec + Coverage + Mutation testing loop for `sut/{sut_name}.py`.

### Current Status
{exec_summary}
{quar_note}

### Episodic Reflexion Memory (Lessons from Prior Rounds)
{refl_block}

### Repairable Test Issues (Harness Errors or Mis-specified Test Bugs ONLY)
{repairable_failures if repairable_failures else "None."}

### Uncovered Lines & Branch Context
```python
{uncovered_ctx}
```

### Surviving Mutants to Kill (Write stronger boundary/assertion tests against these code changes!)
{mut_block}

### Current Clean Passing Regression Tests (Preserve and Extend)
```python
{passing_code}
```

Instructions:
1. Keep all valid existing `def test_...():` functions intact (fix only the listed repairable test issues, if any).
2. Add targeted NEW `def test_...():` functions to:
   - Cover any remaining uncovered lines/branches, AND
   - Kill the surviving mutants listed above using tight assertions derived strictly from the Requirement Specification.
3. Never weaken an assertion to match suspicious SUT behavior; if you discover another spec violation, write the exact spec-expected assertion.
4. Output the COMPLETE updated pytest module (for the non-quarantined suite) inside one ```python ... ``` block."""


def build_oracle_judge_prompt(
    sut_name: str,
    spec_text: str,
    test_func_source: str,
    failure_traceback: str,
) -> str:
    return f"""Module: `sut/{sut_name}.py`

### Authoritative Requirement Specification
{spec_text}

### Failing Test Function
```python
{test_func_source}
```

### Runtime Failure Output
```text
{failure_traceback}
```

Classify whether this failure is a genuine `SUT_DEFECT` (the test accurately reflects the specification and exposed a bug in the SUT) or a `TEST_BUG` (the test has wrong expectations or invalid assumptions)."""
