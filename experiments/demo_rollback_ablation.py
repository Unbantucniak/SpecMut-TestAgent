"""
Deterministic, zero-API-cost Same-Input Before/After Rollback Guard Ablation Demo.
Feeds identical 2-round scripted calculator LLM outputs (clean Round 1 + truncated syntax-invalid Round 2)
into `SpecMutAgentController` with `enable_rollback_guard=False` vs `enable_rollback_guard=True`.

Usage:
  python experiments/demo_rollback_ablation.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.controller import SpecMutAgentController
from agent.llm_client import LLMCallStats, TokenBudgetTracker, TupleResult


ROUND1_CALCULATOR_CODE = """```python
import pytest
from sut.calculator import Calculator

def test_initial_state():
    c = Calculator()
    assert c.current == '0'
    assert c.history == ''
    assert c.angle_mode == 'deg'

def test_arithmetic_ops():
    c = Calculator()
    assert c.evaluate_expression('2+3*4-5/2') == pytest.approx(11.5)
    assert c.evaluate_expression('2^3') == pytest.approx(8.0)

def test_trig_and_log():
    c = Calculator()
    assert c.evaluate_expression('sin(30)+cos(0)+tan(45)') == pytest.approx(2.5)
    assert c.evaluate_expression('log(100)+ln(e)+sqrt(9)+factorial(4)') == pytest.approx(30.0)
    assert c.evaluate_expression('abs(-7)') == pytest.approx(7.0)

def test_angle_and_format():
    c = Calculator()
    c.angle_mode = 'rad'
    assert c.evaluate_expression('sin(0)') == pytest.approx(0.0)
    c.toggle_mode()
    assert c.angle_mode == 'deg'
    assert c.format_result(3.0) == '3'
    assert c.format_result(1234567890123.0) == '1234567890123'

def test_buttons_and_clear():
    c = Calculator()
    c.input_number('5')
    c.input_operator('+')
    c.input_number('2')
    c.calculate()
    assert c.current == '7'
    c.clear_all()
    assert c.current == '0'

def test_divide_by_zero():
    c = Calculator()
    with pytest.raises(ValueError):
        c.evaluate_expression('1/0')

def test_sci_notation_ca_b1():
    c = Calculator()
    assert c.evaluate_expression('1e3') == pytest.approx(1000.0)

def test_tan_90_ca_b3():
    c = Calculator()
    with pytest.raises(ValueError):
        c.evaluate_expression('tan(90)')
```"""

# Truncated Round 2 output missing `import math` / body completion (simulating LLM truncation)
ROUND2_TRUNCATED_CODE = """```python
import pytest
from sut.calculator import Calculator

def test_partial_incomplete(
    c = Calculator()
"""


class ScriptedTruncationLLM:
    """Deterministic offline LLM mock emitting identical Round-1 and truncated Round-2 outputs."""

    def __init__(self) -> None:
        self.tracker = TokenBudgetTracker()
        self.gen_round = 0

    def chat(self, system_prompt: str, user_prompt: str, temperature=None, max_retries: int = 3) -> TupleResult:
        stats = LLMCallStats(prompt_tokens=100, completion_tokens=100, total_tokens=200)
        self.tracker.calls.append(stats)
        if "Oracle Judge" in system_prompt:
            return TupleResult(
                content='{"verdict":"SUT_DEFECT","spec_clause":"Spec 2.2/2.3","reason":"Spec violation on SUT"}',
                stats=stats,
            )
        self.gen_round += 1
        code = ROUND1_CALCULATOR_CODE if self.gen_round == 1 else ROUND2_TRUNCATED_CODE
        return TupleResult(content=code, stats=stats)


def run_ablation(work_dir: Path | None = None) -> dict:
    console = Console()
    owns_tmp = work_dir is None
    base_dir = Path(tempfile.mkdtemp(prefix="rollback_ablation_")) if owns_tmp else Path(work_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    results = {}
    for label, flag in (("without_guard", False), ("with_guard", True)):
        out_dir = base_dir / label
        ctrl = SpecMutAgentController(
            llm=ScriptedTruncationLLM(),
            max_rounds=2,
            mutation_budget=80,
            enable_rollback_guard=flag,
        )
        res = ctrl.run(sut_name="calculator", mode="v2_specmut_code_spec", output_dir=out_dir)
        r2 = res.round_traces[1]
        fe = res.final_execution
        results[label] = {
            "enable_rollback_guard": flag,
            "round2_syntax_valid": r2["syntax_valid"],
            "round2_rolled_back": r2["rolled_back"],
            "final_passed_count": fe["passed_count"],
            "final_failed_count": fe["failed_count"],
            "final_statement_coverage": fe["statement_coverage"],
            "final_branch_coverage": fe["branch_coverage"],
            "final_mutation_score": res.final_mutation_score,
            "quarantined_count": len(res.quarantined_bugs),
        }

    out_path = PROJECT_ROOT / "results" / "rollback_ablation_demo.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    table = Table(title="Same-Input Rollback Guard Ablation (calculator, Scripted Truncated Round 2)")
    for col in ("Variant", "R2 RolledBack", "Final Pass/Fail", "Stmt%", "Branch%", "Mut%", "Quarantined"):
        table.add_column(col)
    for label, row in results.items():
        table.add_row(
            label,
            str(row["round2_rolled_back"]),
            f"{row['final_passed_count']}/{row['final_failed_count']}",
            f"{row['final_statement_coverage']:.1f}",
            f"{row['final_branch_coverage']:.1f}",
            f"{row['final_mutation_score']:.1f}",
            str(row["quarantined_count"]),
        )
    console.print(table)
    console.print(f"[green]Saved same-input rollback comparison to {out_path}[/green]")
    return results


if __name__ == "__main__":
    run_ablation()
