"""
Unified Offline Consistency Auditor (& README Table Sync Utility) for SpecMut-TestAgent.
Verifies mathematical & cross-artifact consistency across:
  - results/all_results.json
  - results/comparison_table.csv
  - results/<mode>/<sut>/eval_report.json
  - results/cost_benefit_summary.json
  - results/mutation_sensitivity.json
  - results/rollback_ablation_demo.json
  - results/oracle_guard_ablation_demo.json
  - README.md (Main Comparison table)
  - Offline passing-state whitewash risk candidate audit (without touching reference fixes)

Usage:
  python experiments/audit_results.py
  python experiments/audit_results.py --sync-readme
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.tools import identify_passing_whitewash_risks, split_test_functions


RESULTS_DIR = PROJECT_ROOT / "results"
README_PATH = PROJECT_ROOT / "README.md"

README_TABLE_ORDER: List[Tuple[str, str]] = [
    ("order_processor", "random_baseline"),
    ("order_processor", "manual_course"),
    ("order_processor", "oneshot_code_only"),
    ("order_processor", "oneshot_code_spec"),
    ("order_processor", "v1_cov_code_only"),
    ("order_processor", "v1_cov_code_spec"),
    ("order_processor", "v2_specmut_code_spec"),
    ("calculator", "random_baseline"),
    ("calculator", "manual_course"),
    ("calculator", "oneshot_code_only"),
    ("calculator", "oneshot_code_spec"),
    ("calculator", "v1_cov_code_only"),
    ("calculator", "v1_cov_code_spec"),
    ("calculator", "v2_specmut_code_spec"),
    ("next_date", "random_baseline"),
    ("next_date", "manual_course"),
    ("next_date", "oneshot_code_only"),
    ("next_date", "oneshot_code_spec"),
    ("next_date", "v1_cov_code_only"),
    ("next_date", "v1_cov_code_spec"),
    ("next_date", "v2_specmut_code_spec"),
]


def _format_collected_cell(row: dict) -> str:
    c = int(row["collected_tests"])
    p = int(row["passed_on_buggy"])
    f = int(row["failed_on_buggy"])
    extras = []
    if int(row.get("skipped_on_buggy", 0)):
        extras.append(f"{int(row['skipped_on_buggy'])} skip")
    if int(row.get("xfail_on_buggy", 0)):
        extras.append(f"{int(row['xfail_on_buggy'])} xfail")
    if int(row.get("xpass_on_buggy", 0)):
        extras.append(f"{int(row['xpass_on_buggy'])} xpass")
    core = f"{c} ({p}/{f}" + (f", {', '.join(extras)}" if extras else "") + ")"
    if row["sut_name"] == "next_date" and row["suite_label"] == "v1_cov_code_spec" and row.get("runxfail_summary"):
        return core + "*"
    return core


def build_readme_main_table(rmap: Dict[Tuple[str, str], dict]) -> str:
    lines = [
        "| SUT | Method | Collected (Pass/Fail) | Stmt% | Branch% | Mut% | Bugs (TP) | FP | Whitewashed |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for sut, mode in README_TABLE_ORDER:
        r = rmap[(sut, mode)]
        is_v2 = mode == "v2_specmut_code_spec"
        coll = _format_collected_cell(r)
        stmt = f"{r['statement_coverage']:.1f}"
        branch = f"{r['branch_coverage']:.1f}"
        mut = f"{r['mutation_score']:.1f}"
        bugs = f"{len(r['detected_bug_ids'])}/{r['total_known_bugs']}"
        fp = str(r["fp_test_count"])
        ww = str(r["whitewashed_test_count"])
        if sut == "next_date" and mode == "v1_cov_code_spec" and r.get("runxfail_summary"):
            rx = r["runxfail_summary"]
            mut = f"{r['mutation_score']:.1f} / **{rx['mutation_score']:.1f}\\***"
            bugs = f"{len(r['detected_bug_ids'])}/3 (**{len(rx['detected_bug_ids'])}/3\\***)"
        m_cell = f"**`{mode}`**" if is_v2 else f"`{mode}`"
        if is_v2:
            row_str = f"| `{sut}` | {m_cell} | **{coll}** | **{stmt}** | **{branch}** | **{mut}** | **{bugs}** | **{fp}** | **{ww}** |"
        else:
            row_str = f"| `{sut}` | {m_cell} | {coll} | {stmt} | {branch} | {mut} | {bugs} | {fp} | {ww} |"
        lines.append(row_str)
    return "\n".join(lines)


def sync_readme_table(rmap: Dict[Tuple[str, str], dict]) -> None:
    text = README_PATH.read_text(encoding="utf-8")
    new_table = build_readme_main_table(rmap)
    pat = re.compile(
        r"(\| SUT \| Method \| Collected \(Pass/Fail\).*?\n\|---\|.*?\n(?:\|.*\n)+)",
        flags=re.MULTILINE,
    )
    if not pat.search(text):
        raise RuntimeError("Could not locate Main Comparison table in README.md")
    updated = pat.sub(new_table + "\n", text, count=1)
    README_PATH.write_text(updated, encoding="utf-8")
    print("Synchronized README.md Main Comparison table (21 rows).")


def run_audit() -> List[str]:
    errors: List[str] = []

    all_results = json.loads((RESULTS_DIR / "all_results.json").read_text(encoding="utf-8"))
    rmap: Dict[Tuple[str, str], dict] = {(r["sut_name"], r["suite_label"]): r for r in all_results}
    if len(all_results) != 22:
        errors.append(f"Expected 22 total evaluated suites (15 LLM + 7 baseline entries), found {len(all_results)}")

    # 1. Cross-check CSV vs all_results.json
    with open(RESULTS_DIR / "comparison_table.csv", encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    if len(csv_rows) != len(all_results):
        errors.append(f"CSV row count ({len(csv_rows)}) != all_results.json ({len(all_results)})")
    for cr in csv_rows:
        key = (cr["sut_name"], cr["suite_label"])
        if key not in rmap:
            errors.append(f"CSV key {key} missing from all_results.json")
            continue
        jr = rmap[key]
        for k in (
            "collected_tests",
            "total_tests",
            "passed_on_buggy",
            "failed_on_buggy",
            "skipped_on_buggy",
            "xfail_on_buggy",
            "xpass_on_buggy",
            "tp_test_count",
            "fp_test_count",
            "whitewashed_test_count",
            "unclassified_test_count",
        ):
            if int(cr[k]) != int(jr[k]):
                errors.append(f"CSV mismatch for {key}.{k}: {cr[k]} != {jr[k]}")
        for fk in ("statement_coverage", "branch_coverage", "mutation_score", "bug_recall"):
            if abs(float(cr[fk]) - float(jr[fk])) > 1e-6:
                errors.append(f"CSV float mismatch for {key}.{fk}: {cr[fk]} != {jr[fk]}")

    # 2. Per-row internal invariants & eval_report.json checks
    for r in all_results:
        key = (r["sut_name"], r["suite_label"])
        coll = int(r["collected_tests"])
        p = int(r["passed_on_buggy"])
        fail = int(r["failed_on_buggy"])
        skip = int(r["skipped_on_buggy"])
        xf = int(r["xfail_on_buggy"])
        xp = int(r["xpass_on_buggy"])
        err = int(r["error_count"])
        if p + fail + skip + xf + xp != coll:
            errors.append(f"Status partition mismatch for {key}: {p}+{fail}+{skip}+{xf}+{xp} != {coll}")
        if err != 0:
            errors.append(f"Unexpected error_count={err} in {key}")
        tp = int(r["tp_test_count"])
        fp = int(r["fp_test_count"])
        ww = int(r["whitewashed_test_count"])
        tn = int(r["tn_test_count"])
        unclass = int(r["unclassified_test_count"])
        if tp + fp + ww + tn + unclass != coll:
            errors.append(f"2x2 partition mismatch for {key}: {tp}+{fp}+{ww}+{tn}+{unclass} != {coll}")
        if unclass != skip + xf + xp:
            errors.append(f"unclassified_test_count != skip+xf+xp for {key}: {unclass} != {skip}+{xf}+{xp}")
        bids = r["detected_bug_ids"]
        if len(bids) != len(set(bids)):
            errors.append(f"Duplicate detected_bug_ids in {key}: {bids}")
        expected_recall = round(100.0 * len(bids) / r["total_known_bugs"], 2)
        if abs(expected_recall - float(r["bug_recall"])) > 0.02:
            errors.append(f"Recall mismatch in {key}: {expected_recall} != {r['bug_recall']}")
        if r["mutants_total"] > 0:
            expected_mut = round(100.0 * r["mutants_killed"] / r["mutants_total"], 2)
            if abs(expected_mut - float(r["mutation_score"])) > 0.02:
                errors.append(f"Mutation score mismatch in {key}: {expected_mut} != {r['mutation_score']}")
        # Verify per-mode eval_report.json matches for the 15 LLM runs
        if r["suite_label"] not in ("random_baseline", "manual_course", "course_starter"):
            ev_path = RESULTS_DIR / r["suite_label"] / r["sut_name"] / "eval_report.json"
            if not ev_path.exists():
                errors.append(f"Missing eval_report.json at {ev_path}")
            else:
                ev = json.loads(ev_path.read_text(encoding="utf-8"))
                if int(ev["collected_tests"]) != coll or int(ev["tp_test_count"]) != tp:
                    errors.append(f"eval_report.json mismatch at {ev_path}")

    # 3. Cost-benefit summary consistency
    cb_rows = json.loads((RESULTS_DIR / "cost_benefit_summary.json").read_text(encoding="utf-8"))
    for cb in cb_rows:
        m = cb["mode"]
        sub = [rmap[(s, m)] for s in ("order_processor", "calculator", "next_date")]
        tok_sum = sum(int(x["total_tokens"]) for x in sub)
        time_sum = round(sum(float(x["total_elapsed_sec"]) for x in sub), 2)
        ww_sum = sum(int(x["whitewashed_test_count"]) for x in sub)
        if tok_sum != int(cb["total_tokens"]):
            errors.append(f"Cost tokens mismatch for {m}: {tok_sum} != {cb['total_tokens']}")
        if abs(time_sum - float(cb["total_elapsed_sec"])) > 0.05:
            errors.append(f"Cost elapsed mismatch for {m}: {time_sum} != {cb['total_elapsed_sec']}")
        if ww_sum != int(cb["whitewashed_tests"]):
            errors.append(f"Cost whitewashed mismatch for {m}: {ww_sum} != {cb['whitewashed_tests']}")

    # 4. Mutation sensitivity consistency
    sens_rows = json.loads((RESULTS_DIR / "mutation_sensitivity.json").read_text(encoding="utf-8"))
    for sr in sens_rows:
        r = rmap[(sr["sut_name"], sr["suite_label"])]
        if abs(float(sr["original_mutation_score"]) - float(r["mutation_score"])) > 0.02:
            errors.append(f"Sensitivity orig mismatch for {sr['suite_label']}")
        if int(sr["whitewashed_test_count"]) != int(r["whitewashed_test_count"]):
            errors.append(f"Sensitivity WW mismatch for {sr['suite_label']}")

    # 5. Deterministic mechanism ablation artifacts
    rb_file = RESULTS_DIR / "rollback_ablation_demo.json"
    og_file = RESULTS_DIR / "oracle_guard_ablation_demo.json"
    if not rb_file.exists():
        errors.append("Missing results/rollback_ablation_demo.json")
    if not og_file.exists():
        errors.append("Missing results/oracle_guard_ablation_demo.json")
    else:
        og = json.loads(og_file.read_text(encoding="utf-8"))
        if og["with_oracle_guard"]["whitewashed_test_count"] != 0 or og["with_oracle_guard"]["tp_test_count"] != 2:
            errors.append(f"Unexpected Oracle Guard ablation with_guard values: {og['with_oracle_guard']}")
        if og["without_oracle_guard"]["whitewashed_test_count"] != 2:
            errors.append(f"Unexpected Oracle Guard ablation without_guard values: {og['without_oracle_guard']}")

    # 6. README main comparison table exact check
    readme_txt = README_PATH.read_text(encoding="utf-8")
    expected_tbl = build_readme_main_table(rmap)
    if expected_tbl not in readme_txt:
        errors.append("README.md Main Comparison table differs from results/comparison_table.csv / all_results.json (run with --sync-readme)")

    # 7. Offline passing-state whitewash risk audit on archived v2 calculator suite (zero ref access)
    calc_sum = json.loads((RESULTS_DIR / "v2_specmut_code_spec" / "calculator" / "summary.json").read_text(encoding="utf-8"))
    calc_code = (RESULTS_DIR / "v2_specmut_code_spec" / "calculator" / "test_calculator_generated.py").read_text(encoding="utf-8")
    _, func_map = split_test_functions(calc_code)
    q_names = {q["test_name"] for q in calc_sum["quarantined_bugs"]}
    q_sources = [q["source_code"] for q in calc_sum["quarantined_bugs"]]
    passing_only = "\n\n".join(src for name, src in func_map.items() if name not in q_names)
    risks = identify_passing_whitewash_risks(passing_only, q_sources)
    risk_names = [rk["test_name"] for rk in risks]
    print(f"Passing-state risk audit on archived v2 calculator: flagged {len(risk_names)}/{len(func_map) - len(q_names)} passing tests -> {risk_names}")
    if "test_operator_at_start_initializes_history" not in risk_names:
        errors.append("Passing-state risk audit failed to capture test_operator_at_start_initializes_history")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit cross-artifact consistency in SpecMut-TestAgent")
    parser.add_argument("--sync-readme", action="store_true", help="Update README.md Main Comparison table from verified JSON/CSV")
    args = parser.parse_args()

    all_results = json.loads((RESULTS_DIR / "all_results.json").read_text(encoding="utf-8"))
    rmap = {(r["sut_name"], r["suite_label"]): r for r in all_results}
    if args.sync_readme:
        sync_readme_table(rmap)

    errors = run_audit()
    if errors:
        print("AUDIT FAILED with errors:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("AUDIT PASSED: 22 result rows, CSV, eval_reports, cost-benefit, sensitivity, ablations, and README table are 100% consistent.")


if __name__ == "__main__":
    main()
