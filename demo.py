"""
Interactive/CLI Demo for SpecMut-TestAgent.
Supports live Agent execution (with .env configured) and offline trajectory replay.

Examples:
  python demo.py --sut order_processor --mode v2_specmut_code_spec
  python demo.py --replay --sut order_processor --mode v2_specmut_code_spec
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agent.controller import SpecMutAgentController, VALID_MODES
from agent.llm_client import LLMClient
from experiments.evaluator import evaluate_test_suite


def render_trajectory(console: Console, traj_path: Path, summary: dict, eval_rep: dict | None = None) -> None:
    table = Table(title=f"Agent Closed-Loop Trajectory: {summary['sut_name']} ({summary['mode']})")
    for col in ["Round", "Action", "Pass/Fail", "Quarantined", "Stmt%", "Branch%", "Mut%", "Tokens", "Time(s)"]:
        table.add_column(col)

    if traj_path.exists():
        for line in traj_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            mut_s = f"{r['mutation_score']:.1f}" if r.get("mutation_score") is not None else "-"
            table.add_row(
                str(r["round_idx"]),
                r["action"],
                f"{r['passed_count']}/{r['failed_count']}",
                str(r["quarantined_count"]),
                f"{r['statement_coverage']:.1f}",
                f"{r['branch_coverage']:.1f}",
                mut_s,
                str(r["llm_tokens_this_round"]),
                f"{r['elapsed_sec']:.2f}",
            )
    console.print(table)

    info_lines = [
        f"Termination Reason: [bold]{summary['termination_reason']}[/bold]",
        f"Total Tokens: {summary['token_usage']['total_tokens']} | Elapsed: {summary['total_elapsed_sec']}s",
        f"Final Generated Suite: {summary['final_test_path']}",
        f"Defect Report: {summary['bug_report_path']}",
    ]
    if eval_rep:
        info_lines.append(
            f"Ground-Truth Evaluation: Bugs Detected = {eval_rep['detected_bug_ids']} "
            f"({len(eval_rep['detected_bug_ids'])}/{eval_rep['total_known_bugs']}), "
            f"FP = {eval_rep['fp_test_count']}, Whitewashed = {eval_rep['whitewashed_test_count']}"
        )
    console.print(Panel("\n".join(info_lines), title="Run Summary", border_style="green"))


def main() -> None:
    parser = argparse.ArgumentParser(description="SpecMut-TestAgent Demo")
    parser.add_argument("--sut", default="order_processor", choices=["order_processor", "calculator", "next_date"])
    parser.add_argument("--mode", default="v2_specmut_code_spec", choices=VALID_MODES)
    parser.add_argument("--max-rounds", type=int, default=5)
    parser.add_argument("--replay", action="store_true", help="Replay an already-saved run without calling LLM API")
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Root output directory (defaults to 'results' for --replay, 'results_live' for live runs)",
    )
    parser.add_argument(
        "--overwrite-results",
        action="store_true",
        help="Allow live run to write into archived results/ directory",
    )
    args = parser.parse_args()

    console = Console()
    root_out = PROJECT_ROOT / (args.output_dir or ("results" if args.replay else "results_live"))
    out_dir = root_out / args.mode / args.sut

    if args.replay:
        summary_file = out_dir / "summary.json"
        if not summary_file.exists():
            console.print(f"[red]No saved run found at {summary_file}[/red]")
            sys.exit(1)
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
        eval_file = out_dir / "eval_report.json"
        eval_rep = json.loads(eval_file.read_text(encoding="utf-8")) if eval_file.exists() else None
        render_trajectory(console, out_dir / "trajectory.jsonl", summary, eval_rep)
        return

    if root_out.resolve() == (PROJECT_ROOT / "results").resolve() and not args.overwrite_results:
        console.print(
            "[red]Refusing to overwrite archived results/. Use --output-dir results_live (default) or pass --overwrite-results.[/red]"
        )
        sys.exit(2)

    console.print(Panel(f"Running [bold]{args.mode}[/bold] on [bold]{args.sut}[/bold] -> {out_dir}", title="SpecMut-TestAgent"))
    llm = LLMClient(env_path=PROJECT_ROOT / ".env")
    ctrl = SpecMutAgentController(llm=llm, max_rounds=args.max_rounds)
    ctrl.run(sut_name=args.sut, mode=args.mode, output_dir=out_dir)

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    eval_rep = evaluate_test_suite(Path(summary["final_test_path"]), args.sut, args.mode).to_dict()
    (out_dir / "eval_report.json").write_text(json.dumps(eval_rep, indent=2, ensure_ascii=False), encoding="utf-8")
    render_trajectory(console, out_dir / "trajectory.jsonl", summary, eval_rep)


if __name__ == "__main__":
    main()
