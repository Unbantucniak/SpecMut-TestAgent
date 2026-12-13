"""
Full Experiment Orchestrator for SpecMut-TestAgent.
Runs all 5 LLM experimental modes across all 3 SUTs, evaluates them objectively
against ground-truth reference implementations & AST mutation testing, and saves
unified JSON and CSV comparison tables.

Usage:
  python experiments/run_all_experiments.py
  python experiments/run_all_experiments.py --modes v1_cov_code_spec v2_specmut_code_spec --suts order_processor
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rich.console import Console
from rich.table import Table

from agent.controller import SpecMutAgentController, VALID_MODES
from agent.llm_client import LLMClient
from experiments.evaluator import evaluate_test_suite


ALL_SUTS = ("order_processor", "calculator", "next_date")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SpecMut-TestAgent ablation & comparison experiments.")
    parser.add_argument("--modes", nargs="+", default=list(VALID_MODES), choices=VALID_MODES)
    parser.add_argument("--suts", nargs="+", default=list(ALL_SUTS), choices=ALL_SUTS)
    parser.add_argument("--max-rounds", type=int, default=5)
    parser.add_argument("--mutation-budget", type=int, default=80)
    parser.add_argument("--resume", action="store_true", help="Skip mode/SUT pairs that already have summary.json")
    parser.add_argument("--output-dir", default="results_live", help="Output directory for new runs (keeps archived results/ untouched by default)")
    parser.add_argument("--overwrite-results", action="store_true", help="Write directly into results/ instead of --output-dir")
    args = parser.parse_args()

    console = Console()
    results_dir = (PROJECT_ROOT / "results") if args.overwrite_results else (PROJECT_ROOT / args.output_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    all_rows: List[dict] = []
    for mode in args.modes:
        for sut_name in args.suts:
            run_dir = results_dir / mode / sut_name
            summary_file = run_dir / "summary.json"
            gen_test_file = run_dir / f"test_{sut_name}_generated.py"

            if args.resume and summary_file.exists() and gen_test_file.exists():
                console.print(f"[yellow]Skipping existing {mode}/{sut_name} (--resume)[/yellow]")
                run_summary = json.loads(summary_file.read_text(encoding="utf-8"))
            else:
                console.print(f"\n[bold cyan]=== Running {mode} on {sut_name} ===[/bold cyan]")
                llm = LLMClient(env_path=PROJECT_ROOT / ".env")
                ctrl = SpecMutAgentController(
                    llm=llm,
                    max_rounds=args.max_rounds,
                    mutation_budget=args.mutation_budget,
                )
                res = ctrl.run(sut_name=sut_name, mode=mode, output_dir=run_dir)
                run_summary = json.loads(summary_file.read_text(encoding="utf-8"))
                console.print(
                    f"[green]Completed {mode}/{sut_name} in {res.rounds_executed} rounds "
                    f"({res.termination_reason}), tokens={res.token_usage['total_tokens']}[/green]"
                )

            eval_rep = evaluate_test_suite(gen_test_file, sut_name, mode, mutation_budget=args.mutation_budget).to_dict()
            eval_rep["rounds_executed"] = run_summary["rounds_executed"]
            eval_rep["termination_reason"] = run_summary["termination_reason"]
            eval_rep["total_tokens"] = run_summary["token_usage"]["total_tokens"]
            eval_rep["total_elapsed_sec"] = run_summary["total_elapsed_sec"]
            eval_rep["quarantined_count"] = len(run_summary.get("quarantined_bugs", []))
            (run_dir / "eval_report.json").write_text(json.dumps(eval_rep, indent=2, ensure_ascii=False), encoding="utf-8")
            all_rows.append(eval_rep)

    # Merge baselines if present
    baselines_file = results_dir / "baselines_summary.json"
    merged = list(all_rows)
    if baselines_file.exists():
        for b in json.loads(baselines_file.read_text(encoding="utf-8")):
            b.setdefault("rounds_executed", 0)
            b.setdefault("termination_reason", "non_llm_baseline")
            b.setdefault("total_tokens", 0)
            b.setdefault("total_elapsed_sec", 0.0)
            b.setdefault("quarantined_count", 0)
            merged.append(b)

    (results_dir / "all_results.json").write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_path = results_dir / "comparison_table.csv"
    fieldnames = [
        "sut_name", "suite_label", "rounds_executed", "total_tests", "passed_on_buggy",
        "failed_on_buggy", "executable_rate", "statement_coverage", "branch_coverage",
        "mutation_score", "bug_recall", "detected_bug_ids", "tp_test_count",
        "fp_test_count", "whitewashed_test_count", "quarantined_count", "total_tokens",
        "total_elapsed_sec", "termination_reason",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in merged:
            r_copy = {k: row.get(k, "") for k in fieldnames}
            r_copy["detected_bug_ids"] = ";".join(row.get("detected_bug_ids", []))
            writer.writerow(r_copy)

    table = Table(title="SpecMut-TestAgent Experiment Comparison")
    for col in ["SUT", "Method", "Rounds", "Stmt%", "Branch%", "Mut%", "Bugs", "FP", "Whitewash", "Tokens"]:
        table.add_column(col)
    for row in merged:
        table.add_row(
            row["sut_name"],
            row["suite_label"],
            str(row["rounds_executed"]),
            f"{row['statement_coverage']:.1f}",
            f"{row['branch_coverage']:.1f}",
            f"{row['mutation_score']:.1f}",
            f"{len(row['detected_bug_ids'])}/{row['total_known_bugs']}",
            str(row["fp_test_count"]),
            str(row["whitewashed_test_count"]),
            str(row["total_tokens"]),
        )
    console.print(table)
    console.print(f"[bold green]Saved all_results.json and comparison_table.csv under {results_dir}[/bold green]")


if __name__ == "__main__":
    main()
