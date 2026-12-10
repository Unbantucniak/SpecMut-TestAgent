"""
Run and evaluate all non-LLM baselines:
  - random_baseline (seed=42)
  - course_starter (Lab 5 1-case starter for order_processor)
  - manual_course (Lab 5 white-box, Lab 2 calculator, HW1 next_date)
Outputs results/baselines_summary.json and prints a clean comparison table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rich.console import Console
from rich.table import Table

from baselines.random_baseline import write_random_baselines
from experiments.evaluator import evaluate_test_suite


def main() -> None:
    console = Console()
    results_dir = PROJECT_ROOT / "results"
    rand_dir = results_dir / "random_baseline"
    rand_paths = write_random_baselines(rand_dir, seed=42)

    manual_dir = PROJECT_ROOT / "baselines" / "manual_course"
    jobs = [
        ("order_processor", "course_starter", manual_dir / "test_order_course_init.py"),
        ("order_processor", "manual_course", manual_dir / "test_order_manual_lab5.py"),
        ("order_processor", "random_baseline", rand_paths["order_processor"]),
        ("calculator", "manual_course", manual_dir / "test_calculator_manual_lab2.py"),
        ("calculator", "random_baseline", rand_paths["calculator"]),
        ("next_date", "manual_course", manual_dir / "test_next_date_manual_hw1.py"),
        ("next_date", "random_baseline", rand_paths["next_date"]),
    ]

    reports = []
    for sut_name, label, path in jobs:
        rep = evaluate_test_suite(path, sut_name, label)
        reports.append(rep.to_dict())

    out_json = results_dir / "baselines_summary.json"
    out_json.write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")

    table = Table(title="Non-LLM Baseline Evaluation Summary")
    for col in ["SUT", "Suite", "Tests", "Pass/Fail", "Stmt%", "Branch%", "Mut%", "Bugs (TP)", "FP", "Whitewash"]:
        table.add_column(col)

    for r in reports:
        bugs_str = f"{len(r['detected_bug_ids'])}/{r['total_known_bugs']} ({','.join(r['detected_bug_ids']) or '-'})"
        table.add_row(
            r["sut_name"],
            r["suite_label"],
            str(r["total_tests"]),
            f"{r['passed_on_buggy']}/{r['failed_on_buggy']}",
            f"{r['statement_coverage']:.1f}",
            f"{r['branch_coverage']:.1f}",
            f"{r['mutation_score']:.1f}",
            bugs_str,
            str(r["fp_test_count"]),
            str(r["whitewashed_test_count"]),
        )
    console.print(table)
    console.print(f"[green]Saved baseline results to {out_json}[/green]")


if __name__ == "__main__":
    main()
