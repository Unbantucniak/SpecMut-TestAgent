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

# 3. Run single-module live demo or full 5-mode ablation suite
python demo.py --sut order_processor --mode v2_specmut_code_spec
python experiments/run_all_experiments.py
```
