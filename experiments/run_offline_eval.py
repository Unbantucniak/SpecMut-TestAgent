"""
Standalone Zero-API-Cost Offline Evaluation Script for SpecMut-TestAgent.
Re-evaluates all archived test suites (7 non-LLM baselines + 15 archived LLM suites),
records both default pytest execution and `--runxfail` full-assertion conventions,
computes TN-only (whitewash-excluded) mutation score sensitivity on calculator,
and aggregates token/latency cost-benefit comparisons.

Usage:
  python experiments/run_offline_eval.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Dict, List

from rich.console import Console
from rich.table import Table

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.controller import VALID_MODES
from baselines.random_baseline import write_random_baselines
from experiments.evaluator import evaluate_test_suite


ALL_SUTS = ("order_processor", "calculator", "next_date")


def main() -> None:
    console = Console()
    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    # 1. Re-evaluate baselines
    rand_paths = write_random_baselines(results_dir / "random_baseline", seed=42)
    manual_dir = PROJECT_ROOT / "baselines" / "manual_course"
    baseline_jobs = [
        ("order_processor", "course_starter", manual_dir / "test_order_course_init.py"),
        ("order_processor", "manual_course", manual_dir / "test_order_manual_lab5.py"),
        ("order_processor", "random_baseline", rand_paths["order_processor"]),
        ("calculator", "manual_course", manual_dir / "test_calculator_manual_lab2.py"),
        ("calculator", "random_baseline", rand_paths["calculator"]),
        ("next_date", "manual_course", manual_dir / "test_next_date_manual_hw1.py"),
        ("next_date", "random_baseline", rand_paths["next_date"]),
    ]
    baseline_rows: List[dict] = []
    for sut_name, suite_label, path in baseline_jobs:
        rep = evaluate_test_suite(path, sut_name, suite_label, mutation_budget=80).to_dict()
        rep["rounds_executed"] = 0
        rep["termination_reason"] = "non_llm_baseline"
        rep["total_tokens"] = 0
        rep["total_elapsed_sec"] = 0.0
        rep["quarantined_count"] = 0
        baseline_rows.append(rep)
    (results_dir / "baselines_summary.json").write_text(
        json.dumps(baseline_rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 2. Re-evaluate all 15 archived LLM suites (plus calculator TN-only sensitivity)
    llm_rows: List[dict] = []
    sensitivity_rows: List[dict] = []
    for mode in VALID_MODES:
        for sut_name in ALL_SUTS:
            run_dir = results_dir / mode / sut_name
            summary_file = run_dir / "summary.json"
            gen_test_file = run_dir / f"test_{sut_name}_generated.py"
            if not (summary_file.exists() and gen_test_file.exists()):
                raise FileNotFoundError(f"Missing archived suite at {run_dir}")

            run_summary = json.loads(summary_file.read_text(encoding="utf-8"))
            compute_tn = sut_name == "calculator"
            rep = evaluate_test_suite(
                gen_test_file,
                sut_name,
                mode,
                mutation_budget=80,
                runxfail=False,
                compute_tn_mutation=compute_tn,
            ).to_dict()
            rep["rounds_executed"] = run_summary["rounds_executed"]
            rep["termination_reason"] = run_summary["termination_reason"]
            rep["total_tokens"] = run_summary["token_usage"]["total_tokens"]
            rep["total_elapsed_sec"] = run_summary["total_elapsed_sec"]
            rep["quarantined_count"] = len(run_summary.get("quarantined_bugs", []))
            (run_dir / "eval_report.json").write_text(
                json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            llm_rows.append(rep)

            if compute_tn:
                sensitivity_rows.append(
                    {
                        "sut_name": sut_name,
                        "suite_label": mode,
                        "original_mutation_score": rep["mutation_score"],
                        "tn_only_mutation_score": rep["tn_only_mutation_score"],
                        "whitewashed_test_count": rep["whitewashed_test_count"],
                        "delta_pp": round(
                            (rep["tn_only_mutation_score"] or 0.0) - rep["mutation_score"], 2
                        ),
                    }
                )

    merged = llm_rows + baseline_rows
    (results_dir / "all_results.json").write_text(
        json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (results_dir / "mutation_sensitivity.json").write_text(
        json.dumps(sensitivity_rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 3. Cost-benefit aggregation for spec-enabled configurations
    rmap: Dict[tuple, dict] = {(r["sut_name"], r["suite_label"]): r for r in merged}
    cost_rows: List[dict] = []
    for mode in ("oneshot_code_spec", "v1_cov_code_spec", "v2_specmut_code_spec"):
        tot_tokens = sum(int(rmap[(s, mode)]["total_tokens"]) for s in ALL_SUTS)
        tot_sec = round(sum(float(rmap[(s, mode)]["total_elapsed_sec"]) for s in ALL_SUTS), 2)
        tot_ww = sum(int(rmap[(s, mode)]["whitewashed_test_count"]) for s in ALL_SUTS)
        default_bugs = sum(len(rmap[(s, mode)]["detected_bug_ids"]) for s in ALL_SUTS)
        full_bugs = 0
        for s in ALL_SUTS:
            r = rmap[(s, mode)]
            if r.get("runxfail_summary"):
                full_bugs += len(r["runxfail_summary"]["detected_bug_ids"])
            else:
                full_bugs += len(r["detected_bug_ids"])
        cost_rows.append(
            {
                "mode": mode,
                "default_bugs_detected": default_bugs,
                "full_assertion_bugs_detected": full_bugs,
                "whitewashed_tests": tot_ww,
                "total_tokens": tot_tokens,
                "total_elapsed_sec": tot_sec,
            }
        )
    (results_dir / "cost_benefit_summary.json").write_text(
        json.dumps(cost_rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 4. Save extended CSV (with collected/skipped/xfail/xpass and full-assertion metrics)
    csv_path = results_dir / "comparison_table.csv"
    fieldnames = [
        "sut_name", "suite_label", "rounds_executed", "collected_tests", "total_tests",
        "passed_on_buggy", "failed_on_buggy", "error_count", "skipped_on_buggy",
        "xfail_on_buggy", "xpass_on_buggy", "executable_rate", "statement_coverage",
        "branch_coverage", "mutation_score", "tn_only_mutation_score", "bug_recall",
        "detected_bug_ids", "tp_test_count", "fp_test_count", "whitewashed_test_count",
        "unclassified_test_count", "quarantined_count", "runxfail_total_tests",
        "runxfail_mutation_score", "runxfail_detected_bug_ids", "total_tokens",
        "total_elapsed_sec", "termination_reason",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in merged:
            r_copy = {k: row.get(k, "") for k in fieldnames}
            r_copy["detected_bug_ids"] = ";".join(row.get("detected_bug_ids", []))
            rx = row.get("runxfail_summary") or {}
            r_copy["runxfail_total_tests"] = rx.get("total_tests", "")
            r_copy["runxfail_mutation_score"] = rx.get("mutation_score", "")
            r_copy["runxfail_detected_bug_ids"] = ";".join(rx.get("detected_bug_ids", []))
            writer.writerow(r_copy)

    # Display summary tables
    t_sens = Table(title="Calculator Mutation Score Sensitivity (Excluding Whitewashed Tests)")
    for c in ("Method", "Original Mut%", "TN-Only Mut%", "Whitewashed", "Delta"):
        t_sens.add_column(c)
    for s in sensitivity_rows:
        t_sens.add_row(
            s["suite_label"],
            f"{s['original_mutation_score']:.2f}%",
            f"{s['tn_only_mutation_score']:.2f}%",
            str(s["whitewashed_test_count"]),
            f"{s['delta_pp']:+.2f}",
        )
    console.print(t_sens)
    console.print(f"[green]Offline evaluation complete. Outputs saved under {results_dir}[/green]")


if __name__ == "__main__":
    main()
