# SpecMut-TestAgent

A specification-anchored, coverage- and AST-mutation-guided closed-loop AI Testing Agent (`SpecMut-TestAgent`) built for the *Software Testing* course final paper.

## Architecture Overview

```
Task + Source + Spec
        │
        ▼
  Initial Test Generation
        │
        ▼
  Sandboxed Pytest + Branch Coverage (`coverage.py`)
        │
        ▼
  Failure Triage ──(Syntax / Harness Error)──► Repair Pool
        │
  (Spec Assertion Failure)
        │
        ▼
  Oracle Guard (LLM Spec Judge)
   ├── SUT_DEFECT ──► Quarantine (never whitewash!) + `bug_report.md`
   └── TEST_BUG   ──► Repair Pool
        │
        ▼
  AST Mutation Engine (ROR/AOR/LCR/BVR/SVR, passing-test-only kill semantics)
        │
        ▼
  Dual-Guided Prompt (Uncovered Arcs + Surviving Mutant Diffs + Reflexion Memory)
        │
        └──► Termination (Target reached / Stagnation / Max rounds) ──► Final Suite + Report
```

## Repository Structure

- `sut/`: 3 course-grounded Python Systems Under Test (`order_processor.py`, `calculator.py`, `next_date.py`) containing 11 documented real/planted bugs (`EC-B1..B3`, `CA-B1..B5`, `ND-B1..B3`).
- `specs/`: Authoritative natural-language requirement specifications used as test oracles.
- `agent/`:
  - `controller.py`: Closed-loop Agent orchestrator supporting 5 experimental modes (`oneshot_code_only`, `oneshot_code_spec`, `v1_cov_code_only`, `v1_cov_code_spec`, `v2_specmut_code_spec`).
  - `mutation_engine.py`: AST mutation generator and parallel mutant evaluator.
  - `tools.py`: Sandboxed pytest/coverage execution, failure triage, focal context extraction, and AST test splitting.
  - `prompts.py` & `llm_client.py`: Structured prompts, Oracle Judge, and OpenAI-compatible API wrapper.
- `baselines/`: Random/property fuzzing baseline (`random_baseline.py`) and course manual baselines (`manual_course/`).
- `benchmarks/`: Fixed reference implementations (`reference_fixed/`) and single-bug isolation catalog (`bug_catalog.py`) for objective 2x2 evaluation (TP / FP / Whitewashed / TN).
- `experiments/`: `evaluator.py`, `run_baselines.py`, and `run_all_experiments.py`.
- `tests/`: Framework self-tests (`test_framework.py`).
- `demo.py`: Interactive CLI demo for live runs and offline trajectory replay.

## Quick Start

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 1. Verify framework self-tests & non-LLM baselines
python -m pytest tests/test_framework.py -v
python experiments/run_baselines.py

# 2. Configure LLM credentials
cp .env.example .env
# Edit .env with LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

# 3. Run single-module live demo, replay saved trace, rollback before/after demo, or full 5-mode evaluation
python demo.py --sut order_processor --mode v2_specmut_code_spec
python demo.py --replay --sut order_processor --mode v2_specmut_code_spec
python experiments/demo_rollback_ablation.py
python experiments/run_all_experiments.py
```

## Experimental Results (Single-run per config×SUT, `deepseek-flash`, `temperature=0.2`, R=5, MutBudget=80)

> `order_processor.py` and `calculator.py` retain the original course source files unchanged; `next_date.py` retains all 3 planted defect behaviors with bug-spoiler source comments removed prior to evaluation. Each `(mode × SUT)` row below reports one controlled run.
> Note: `agent/controller.py` now attributes every generation/judge LLM call to its corresponding round in `trajectory.jsonl`, logs per-round `rolled_back`, saves `rounds/round_*.py` snapshots, enforces unconditional quarantine preservation on merge, handles parametrized/trailing-helper tests, and uses canonical AST deduplication (`0` identity mutants) with exact mutant diffs. Some saved historical `trajectory.jsonl` rows show `llm_tokens_this_round=0` because an earlier controller version reset `tok_b` at the start of round `r_idx > 1` after next-round generation ran at the end of `r_idx - 1` (`summary.json` `token_usage.total_tokens` is authoritative; the bug is fixed and covered by `test_v2_round_tokens_sum_to_total_and_logs_rollback`). Table numbers below reflect unified offline re-evaluation of the archived final test suites with the updated mutation engine (`results/comparison_table.csv`).

| SUT | Method | Stmt% | Branch% | Mut% | Bugs (TP) | FP | Whitewashed |
|---|---|---:|---:|---:|---:|---:|---:|
| `order_processor` | `random_baseline` | 96.0 | 86.7 | 16.7 | 0/3 | 0 | 0 |
| `order_processor` | `manual_course` | 98.0 | 93.3 | 83.3 | 3/3 | 0 | 0 |
| `order_processor` | `v1_cov_code_spec` | 98.0 | 93.3 | 85.7 | 0/3 | 0 | 7 |
| `order_processor` | **`v2_specmut_code_spec`** | **98.0** | **93.3** | **78.6** | **3/3** | **0** | **0** |
| `calculator` | `random_baseline` | 75.7 | 61.4 | 2.5 | 0/5 | 0 | 0 |
| `calculator` | `manual_course` | 85.0 | 70.0 | 45.0 | 5/5 | 0 | 0 |
| `calculator` | `v1_cov_code_spec` | 99.4 | 98.6 | 87.5 | 0/5 | 0 | 1 |
| `calculator` | **`v2_specmut_code_spec`** | **99.4** | **97.1** | **87.5** | **5/5** | **0** | **1** |
| `next_date` | `random_baseline` | 80.7 | 75.0 | 0.0 | 0/3 | 0 | 0 |
| `next_date` | `manual_course` | 96.8 | 95.8 | 74.6 | 3/3 | 0 | 0 |
| `next_date` | `v1_cov_code_spec` | 100.0 | 100.0 | 83.6 | 1/3 | 0 | 0 |
| `next_date` | **`v2_specmut_code_spec`** | **100.0** | **100.0** | **92.5** | **3/3** | **0** | **0** |

### CLI Replay Demo

![SpecMut-TestAgent CLI Demo](assets/demo_cli.png)

Repository URL: https://github.com/Unbantucniak/SpecMut-TestAgent
