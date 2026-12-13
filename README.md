# SpecMut-TestAgent

**面向《软件测试》课程的规格锚定与覆盖-变异双驱闭环测试智能体**  
A specification-anchored, coverage- and AST-mutation-guided closed-loop AI Testing Agent (`SpecMut-TestAgent`) built for the *Software Testing* course final paper.

---

## 中文简介 | Project Overview

传统大模型测试生成工具（如“报错即修复”闭环）在面对被测系统（SUT）真实缺陷时，往往会把错误输出改写为预期结果，从而引发**预言机洗白（Oracle Whitewashing）**。**SpecMut-TestAgent** 通过以下机制解决该问题：

1. **规格锚定与 Oracle Guard**：以需求规格说明书为预言机锚点，利用 AST 拆分与 Spec Judge 识别揭示真实缺陷的失败断言（`SUT_DEFECT`），将其立即冻结移出活跃回归池并输出至 `bug_report.md`。
2. **防虚高 AST 变异引擎**：生成五类算子变异体（`ROR` / `AOR` / `LCR` / `BVR` / `SVR`），经 `ast.unparse()` 规范化去重剔除恒等变异体后，**仅使用原程序上通过的回归测试判定击杀**（仅 `returncode==1` 或 `TIMEOUT` 计为击杀），避免失败用例直接虚高变异得分。
3. **回滚保护与双驱反思闭环**：融合未覆盖分支片段、存活变异体 Diff 与 Episodic Reflexion 记忆，配合语法截断与双指标回滚守卫，在保住真实缺陷检出能力的同时进一步提升覆盖率与断言强度。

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
  Oracle Guard (LLM Spec Judge, T=0.0)
   ├── SUT_DEFECT ──► Freeze & Quarantine (never whitewash!) + `bug_report.md`
   └── TEST_BUG   ──► Repair Pool
        │
        ▼
  AST Mutation Engine (ROR/AOR/LCR/BVR/SVR, passing-test-only kill semantics)
        │
        ▼
  Dual-Guided Prompt (Uncovered Arcs + Surviving Mutant Diffs + Reflexion Memory)
        │
        └──► Termination (Target reached / Stagnation / Max rounds) ──► Safe Merge + Report
```

## Quick Start (无需 API Key 即可离线复现全部核心验证与实验统计)

> **Environment / Verified Runtime Stack**: Windows 11, `Python 3.13.7`, `openai==2.32.0`, `python-dotenv==1.2.2`, `pytest==9.0.3`, `coverage==7.18.0`, `pytest-cov==7.1.0`, `rich==15.0.0`, `pydantic==2.12.5`, `matplotlib==3.10.6`, `python-docx==1.2.0` (`pytest.ini` sets `testpaths = tests` so bare `pytest` only runs framework self-tests cleanly).

### 1. Offline Verification & Replay (Zero API Cost)

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# (1) Run all 22 framework self-tests (Oracle Guard, XFAIL handling, rollback, mutation engine)
pytest -v

# (2) Replay saved closed-loop trajectory without calling any LLM API
python demo.py --replay --sut order_processor --mode v2_specmut_code_spec

# (3) Run deterministic same-input rollback protection before/after comparison
python experiments/demo_rollback_ablation.py

# (4) Run non-LLM baselines and unified offline 2x2 + sensitivity re-evaluation across all 22 suites
python experiments/run_baselines.py
python experiments/run_offline_eval.py
```

### 2. Optional Live LLM Execution (Requires API Key)

```bash
cp .env.example .env
# Edit .env with LLM_API_KEY, LLM_BASE_URL, LLM_MODEL (e.g., deepseek-flash), LLM_TEMPERATURE, LLM_MAX_TOKENS

# Single-module live run
python demo.py --sut order_processor --mode v2_specmut_code_spec

# Full 5-mode live run (writes to results_live/ by default so archived results/ is protected;
# pass --overwrite-results only if intentionally overwriting results/)
python experiments/run_all_experiments.py --output-dir results_live
```

## Repository Structure

- `sut/`: 3 course-grounded Python SUTs (`order_processor.py`, `calculator.py`, `next_date.py`) covering 11 known defects (`EC-B1..B3`, `CA-B1..B5`, `ND-B1..B3`). `order_processor.py` (Lab 5) and `calculator.py` (Lab 1) preserve original course files byte-for-byte; `next_date.py` adapts Course HW 1 by adding the `<= 5000-12-31` output-date upper bound (`ND-B3`) and removing bug-spoiler comments.
- `specs/`: Authoritative natural-language requirement specifications used as test oracles.
- `agent/`:
  - `controller.py`: Closed-loop Agent orchestrator (`oneshot_code_only`, `oneshot_code_spec`, `v1_cov_code_only`, `v1_cov_code_spec`, `v2_specmut_code_spec`), Oracle Guard quarantine + safe merge, and rollback protection.
  - `mutation_engine.py`: AST mutation generator, canonical deduplication, exact unified diffs, and passing-test-only kill evaluator (`errors` excluded from kills).
  - `tools.py`: Sandboxed pytest/coverage runner, full status breakdown (`collected`, `passed`, `failed`, `error`, `skipped`, `xfail`, `xpass`), failure triage, focal context extraction, and AST function splitter.
  - `prompts.py` & `llm_client.py`: Structured prompts, Oracle Judge, and OpenAI-compatible API wrapper.
- `baselines/`: Fixed-seed (`seed=42`) random baseline (`random_baseline.py`) and course manual baselines (`manual_course/`).
- `benchmarks/`: Reference fixed implementations (`reference_fixed/`) and single-bug patches (`bug_catalog.py`) used strictly offline for 2x2 truth evaluation (never exposed to LLM prompts).
- `experiments/`: `evaluator.py`, `run_baselines.py`, `run_offline_eval.py`, `demo_rollback_ablation.py`, and `run_all_experiments.py`.
- `tests/`: Framework regression suite (`test_framework.py`, 22 tests). `pytest.ini` restricts default collection to `tests/`.
- `demo.py`: Interactive CLI demo for live runs and offline trajectory replay.

## Experimental Configurations & Re-evaluated Results

All LLM runs report **1 controlled run per `(config x SUT)`** using `deepseek-flash`, client request `temperature=0.2` (note: in reasoning mode, server sampling temperature is not guaranteed to strictly follow client `temperature`), `max_tokens=32768`, `R=5`, and `MutBudget=80`.

| Configuration | Source + Line# | Spec in Gen & Iter | Coverage Feedback | Mutation Feedback | Oracle Guard | Rollback Guard |
|---|---|---|---|---|---|---|
| `oneshot_code_only` | Yes | No | No | No | No | No |
| `oneshot_code_spec` | Yes | Yes | No | No | No | No |
| `v1_cov_code_only` | Yes | No | Yes | No | No | No |
| `v1_cov_code_spec` | Yes | Yes | Yes | No | No | No |
| **`v2_specmut_code_spec`** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes*** |

> `*` Note: Archived `order_processor` run predates rollback guard activation; archived runs for `calculator` and `next_date` had rollback guard enabled. All 22 archived final test suites were re-evaluated under the current unified `evaluator.py` + canonical `mutation_engine.py` (`results/comparison_table.csv`). Some historical `trajectory.jsonl` entries recorded `llm_tokens_this_round=0` due to reset timing before next-round generation (fixed and regression-tested; `summary.json` totals are authoritative).

### Main Comparison (`results/comparison_table.csv`)

| SUT | Method | Collected (Pass/Fail) | Stmt% | Branch% | Mut% | Bugs (TP) | FP | Whitewashed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `order_processor` | `random_baseline` | 61 (61/0) | 96.0 | 86.7 | 16.7 | 0/3 | 0 | 0 |
| `order_processor` | `manual_course` | 44 (34/10) | 98.0 | 93.3 | 83.3 | 3/3 | 0 | 0 |
| `order_processor` | `oneshot_code_spec` | 30 (21/9) | 98.0 | 93.3 | 76.2 | 3/3 | 0 | 0 |
| `order_processor` | `v1_cov_code_spec` | 51 (47/0, 4 skip) | 98.0 | 93.3 | 85.7 | 0/3 | 0 | 7 |
| `order_processor` | **`v2_specmut_code_spec`** | **32 (23/5, 4 skip)** | **98.0** | **93.3** | **78.6** | **3/3** | **0** | **0** |
| `calculator` | `random_baseline` | 60 (60/0) | 75.7 | 61.4 | 2.5 | 0/5 | 0 | 0 |
| `calculator` | `manual_course` | 10 (1/9) | 85.0 | 70.0 | 45.0 | 5/5 | 0 | 0 |
| `calculator` | `oneshot_code_spec` | 29 (21/8) | 95.4 | 87.1 | 75.0 | 5/5 | 0 | 0 |
| `calculator` | `v1_cov_code_spec` | 73 (73/0) | 99.4 | 98.6 | 87.5 | 0/5 | 0 | 1 |
| `calculator` | **`v2_specmut_code_spec`** | **94 (69/25)** | **99.4** | **97.1** | **87.5** | **5/5** | **0** | **1** |
| `next_date` | `random_baseline` | 60 (60/0) | 80.7 | 75.0 | 0.0 | 0/3 | 0 | 0 |
| `next_date` | `manual_course` | 15 (10/5) | 96.8 | 95.8 | 74.6 | 3/3 | 0 | 0 |
| `next_date` | `oneshot_code_spec` | 54 (37/17) | 100.0 | 100.0 | 91.0 | 3/3 | 0 | 0 |
| `next_date` | `v1_cov_code_spec` | 104 (76/1, 26 xfail, 1 xpass)* | 100.0 | 100.0 | 83.6 / **91.0\*** | 1/3 (**3/3\***) | 0 | 0 |
| `next_date` | **`v2_specmut_code_spec`** | **84 (66/18)** | **100.0** | **100.0** | **92.5** | **3/3** | **0** | **0** |

> `*` **XFAIL Dual-Convention Audit**: In `v1_cov_code_spec/next_date`, 26 bug-revealing tests were decorated `@pytest.mark.xfail` (+1 XPASS). Under default pytest execution, `v1_cov_code_spec` surfaces **1/11 (9.1%)** defects (`ND-B3` only) and `83.58%` mutation score on `next_date`; re-running the exact same suite with `--runxfail` exposes **3/3** (`91.04%` mutation score) on `next_date`, i.e., **3/11 (27.3%)** defects overall (0/8 on the other two SUTs, 8 whitewashed total). SpecMut (`v2`) detects **11/11** without XFAIL masking.

### Additional Offline Verification Tables

- **Same-Input Rollback Ablation (`results/rollback_ablation_demo.json`)**:
  - Without guard: `0` passed, `2` quarantined failures, `0` FP, `36.99%` stmt, `10.00%` branch, `0.00%` mut.
  - With guard (`rolled_back=True`): **`6`** passed, `2` quarantined, `0` FP, **`70.52%`** stmt, **`52.86%`** branch, **`45.00%`** mut.
- **Whitewash-Excluded TN-Only Mutation Sensitivity (`calculator`, `results/mutation_sensitivity.json`)**:
  - `oneshot_code_only`: `82.50% -> 78.75%` (`-3.75` pp, 1 WW); `v1_cov_code_only`: `86.25% -> 82.50%` (`-3.75` pp, 1 WW); `v1_cov_code_spec`: `87.50% -> 83.75%` (`-3.75` pp, 1 WW); `v2_specmut_code_spec`: `87.50% -> 83.75%` (`-3.75` pp, 1 WW, still `+8.75` pp over `oneshot_code_spec` at `75.00% -> 75.00%`).
- **Resource Cost-Benefit Summary Across All 3 SUTs (`results/cost_benefit_summary.json`)**:
  - `oneshot_code_spec`: `11/11` bugs, `0` WW, `56,898` tokens, `212.89s`
  - `v1_cov_code_spec`: `1/11` default (`3/11*` `--runxfail`), `8` WW, `278,741` tokens, `1,021.29s`
  - `v2_specmut_code_spec`: `11/11` bugs, `1` WW, `447,061` tokens (**7.86x**), `1,442.47s` (**6.78x**)

### CLI Replay Demo

![SpecMut-TestAgent CLI Demo](assets/demo_cli.png)

Repository URL: https://github.com/Unbantucniak/SpecMut-TestAgent
