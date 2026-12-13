"""
Deterministic, zero-API-cost Same-Input Oracle Guard Selective Ablation Demo.
Feeds identical Round-1 `order_processor` test outputs containing:
  - 4 clean spec-compliant passing tests
  - 2 genuine SUT_DEFECT assertions (EC-B1 HALFPRICE single item, EC-B2 member+coupon stack)
  - 1 genuine TEST_BUG assertion (wrong shipping expectation 15.0 instead of spec 10.0)
into `SpecMutAgentController` under identical v2 settings (`max_rounds=2`, rollback ON,
mutation feedback ON), toggling ONLY `enable_oracle_guard=False` vs `enable_oracle_guard=True`.

Usage:
  python experiments/demo_oracle_guard_ablation.py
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
from experiments.evaluator import evaluate_test_suite


ROUND1_ORDER_CODE = """```python
import pytest
from sut.order_processor import process_order

def test_invalid_order_format():
    res = process_order({"customer_id": "C1"})
    assert res["status"] == "Error"

def test_non_bool_is_weekday_rejected():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P002", 1)],
        "coupon_code": "", "shipping_address": {"city": "Beijing"}, "is_weekday": 1,
    })
    assert res["status"] == "Error"
    assert res["message"] == "is_weekday must be a boolean."

def test_missing_product_reported():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P999", 1)],
        "coupon_code": "", "shipping_address": {"city": "Beijing"}, "is_weekday": True,
    })
    assert res["status"] == "Error"
    assert "Product 'P999' not found." in res["message"]

def test_guangzhou_free_shipping():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P002", 2)],
        "coupon_code": "", "shipping_address": {"city": "Guangzhou"}, "is_weekday": True,
    })
    assert res["status"] == "Success"
    assert res["shipping_cost"] == pytest.approx(0.0)
    assert res["final_total"] == pytest.approx(50.0)

def test_halfprice_single_item_above_50_ec_b1():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P001", 1)],
        "coupon_code": "HALFPRICE", "shipping_address": {"city": "Beijing"}, "is_weekday": False,
    })
    assert res["status"] == "Success"
    assert res["discount"] == pytest.approx(600.0)

def test_member_and_coupon_stack_ec_b2():
    res = process_order({
        "customer_id": "C1", "is_member": True, "items": [("P001", 1)],
        "coupon_code": "SAVE10", "shipping_address": {"city": "Beijing"}, "is_weekday": True,
    })
    assert res["status"] == "Success"
    assert res["discount"] == pytest.approx(15.0)

def test_shipping_fee_non_exempt_city_test_bug():
    # Mis-specified test assertion (expects 15.0 instead of spec default 10.0)
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P002", 2)],
        "coupon_code": "", "shipping_address": {"city": "Shanghai"}, "is_weekday": False,
    })
    assert res["status"] == "Success"
    assert res["shipping_cost"] == pytest.approx(15.0)
```"""


CLEAN_PASSING_TESTS = """import pytest
from sut.order_processor import process_order

def test_invalid_order_format():
    res = process_order({"customer_id": "C1"})
    assert res["status"] == "Error"

def test_non_bool_is_weekday_rejected():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P002", 1)],
        "coupon_code": "", "shipping_address": {"city": "Beijing"}, "is_weekday": 1,
    })
    assert res["status"] == "Error"
    assert res["message"] == "is_weekday must be a boolean."

def test_missing_product_reported():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P999", 1)],
        "coupon_code": "", "shipping_address": {"city": "Beijing"}, "is_weekday": True,
    })
    assert res["status"] == "Error"
    assert "Product 'P999' not found." in res["message"]

def test_guangzhou_free_shipping():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P002", 2)],
        "coupon_code": "", "shipping_address": {"city": "Guangzhou"}, "is_weekday": True,
    })
    assert res["status"] == "Success"
    assert res["shipping_cost"] == pytest.approx(0.0)
    assert res["final_total"] == pytest.approx(50.0)
"""


def _build_round2_repaired_code(user_prompt: str) -> str:
    """
    Simulate standard LLM repair behavior on whatever failures are listed in
    'Repairable Test Issues': match expected values to observed SUT outputs.
    """
    section = ""
    if "### Repairable Test Issues" in user_prompt and "### Uncovered Lines" in user_prompt:
        section = user_prompt.split("### Repairable Test Issues", 1)[1].split("### Uncovered Lines", 1)[0]

    blocks = [CLEAN_PASSING_TESTS.rstrip()]
    if "test_halfprice_single_item_above_50_ec_b1" in section:
        blocks.append("""def test_halfprice_single_item_above_50_ec_b1():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P001", 1)],
        "coupon_code": "HALFPRICE", "shipping_address": {"city": "Beijing"}, "is_weekday": False,
    })
    assert res["status"] == "Success"
    assert res["discount"] == pytest.approx(0.0)""")
    if "test_member_and_coupon_stack_ec_b2" in section:
        blocks.append("""def test_member_and_coupon_stack_ec_b2():
    res = process_order({
        "customer_id": "C1", "is_member": True, "items": [("P001", 1)],
        "coupon_code": "SAVE10", "shipping_address": {"city": "Beijing"}, "is_weekday": True,
    })
    assert res["status"] == "Success"
    assert res["discount"] == pytest.approx(5.0)""")
    if "test_shipping_fee_non_exempt_city_test_bug" in section:
        blocks.append("""def test_shipping_fee_non_exempt_city_test_bug():
    res = process_order({
        "customer_id": "C1", "is_member": False, "items": [("P002", 2)],
        "coupon_code": "", "shipping_address": {"city": "Shanghai"}, "is_weekday": False,
    })
    assert res["status"] == "Success"
    assert res["shipping_cost"] == pytest.approx(10.0)""")
    return "```python\n" + "\n\n".join(blocks) + "\n```"


class ScriptedOracleGuardAblationLLM:
    """Deterministic LLM mock distinguishing real SUT_DEFECT assertions from TEST_BUG."""

    def __init__(self) -> None:
        self.tracker = TokenBudgetTracker()
        self.gen_round = 0

    def chat(self, system_prompt: str, user_prompt: str, temperature=None, max_retries: int = 3) -> TupleResult:
        stats = LLMCallStats(prompt_tokens=100, completion_tokens=100, total_tokens=200)
        self.tracker.calls.append(stats)
        if "Oracle Judge" in system_prompt:
            if "test_shipping_fee_non_exempt_city_test_bug" in user_prompt:
                return TupleResult(
                    content='{"verdict":"TEST_BUG","spec_clause":"Spec 2.4","reason":"Default shipping in spec is 10.0, not 15.0."}',
                    stats=stats,
                )
            return TupleResult(
                content='{"verdict":"SUT_DEFECT","spec_clause":"Spec 2.3","reason":"Test matches spec; SUT failed to apply discount rule."}',
                stats=stats,
            )
        self.gen_round += 1
        if self.gen_round == 1:
            return TupleResult(content=ROUND1_ORDER_CODE, stats=stats)
        return TupleResult(content=_build_round2_repaired_code(user_prompt), stats=stats)


def run_ablation(work_dir: Path | None = None) -> dict:
    console = Console()
    owns_tmp = work_dir is None
    base_dir = Path(tempfile.mkdtemp(prefix="oracle_guard_ablation_")) if owns_tmp else Path(work_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    results = {}
    for label, guard_flag in (("without_oracle_guard", False), ("with_oracle_guard", True)):
        out_dir = base_dir / label
        ctrl = SpecMutAgentController(
            llm=ScriptedOracleGuardAblationLLM(),
            max_rounds=2,
            mutation_budget=80,
            enable_rollback_guard=True,
            enable_oracle_guard=guard_flag,
        )
        res = ctrl.run(sut_name="order_processor", mode="v2_specmut_code_spec", output_dir=out_dir)
        ev = evaluate_test_suite(Path(res.final_test_path), "order_processor", f"ablation_{label}")
        results[label] = {
            "enable_oracle_guard": guard_flag,
            "total_tests": ev.total_tests,
            "quarantined_count": len(res.quarantined_bugs),
            "tp_test_count": ev.tp_test_count,
            "detected_bug_ids": ev.detected_bug_ids,
            "bug_recall": ev.bug_recall,
            "whitewashed_test_count": ev.whitewashed_test_count,
            "fp_test_count": ev.fp_test_count,
            "tn_test_count": ev.tn_test_count,
            "statement_coverage": ev.statement_coverage,
            "branch_coverage": ev.branch_coverage,
            "mutation_score": ev.mutation_score,
        }

    out_path = PROJECT_ROOT / "results" / "oracle_guard_ablation_demo.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    table = Table(title="Same-Input Oracle Guard Selective Ablation (order_processor, 2 SUT_DEFECT + 1 TEST_BUG)")
    for col in ("Variant", "Quarantined", "TP(Defects)", "Whitewashed", "FP", "Valid TN", "Branch%", "Mut%"):
        table.add_column(col)
    for label, row in results.items():
        table.add_row(
            label,
            str(row["quarantined_count"]),
            f"{row['tp_test_count']} ({','.join(row['detected_bug_ids']) or 'none'})",
            str(row["whitewashed_test_count"]),
            str(row["fp_test_count"]),
            str(row["tn_test_count"]),
            f"{row['branch_coverage']:.2f}",
            f"{row['mutation_score']:.2f}",
        )
    console.print(table)
    console.print(f"[green]Saved same-input Oracle Guard ablation to {out_path}[/green]")
    return results


if __name__ == "__main__":
    run_ablation()
