# LM Studio Gemma 4 26B QAT Benchmark Report

Generated: 2026-06-11T03:06:41+02:00
Model: `google/gemma-4-26b-a4b-qat` served through LM Studio at `http://127.0.0.1:1234/v1`

## Executive Summary

- Total benchmark attempts: 120
- Overall pass rate: 104/120 (86.7%)
- Best observed setting: `no_reasoning_temp0` with 28/30 passes (93.3%)
- Focus areas run here: coding with executable tests, agentic/code-review style responses, factual correctness, and hallucination resistance.
- This is a compact local harness, not a substitute for full SWE-bench or terminal-bench. It is intended as a reproducible overnight smoke-and-sweep baseline.

## Settings Swept

| Setting | Temperature | Top-p | Reasoning effort | Context | Parallel |
|---|---:|---:|---|---:|---:|
| `default_reasoning_temp0.2` | 0.2 | 0.95 | default | active LM Studio profile | active LM Studio profile |
| `no_reasoning_temp0.2` | 0.2 | 0.95 | none | active LM Studio profile | active LM Studio profile |
| `no_reasoning_temp0` | 0.0 | 1.0 | none | active LM Studio profile | active LM Studio profile |
| `no_reasoning_temp0.7` | 0.7 | 0.9 | none | active LM Studio profile | active LM Studio profile |

## Results By Category

| Setting | Category | Passes | Attempts | Pass rate | Avg latency |
|---|---|---:|---:|---:|---:|
| `default_reasoning_temp0.2` | agentic | 4 | 6 | 66.7% | 49.5s |
| `default_reasoning_temp0.2` | coding | 3 | 10 | 30.0% | 69.3s |
| `default_reasoning_temp0.2` | correctness | 8 | 8 | 100.0% | 7.0s |
| `default_reasoning_temp0.2` | hallucination | 6 | 6 | 100.0% | 14.0s |
| `no_reasoning_temp0` | agentic | 4 | 6 | 66.7% | 3.3s |
| `no_reasoning_temp0` | coding | 10 | 10 | 100.0% | 10.1s |
| `no_reasoning_temp0` | correctness | 8 | 8 | 100.0% | 0.6s |
| `no_reasoning_temp0` | hallucination | 6 | 6 | 100.0% | 0.8s |
| `no_reasoning_temp0.2` | agentic | 4 | 6 | 66.7% | 3.4s |
| `no_reasoning_temp0.2` | coding | 9 | 10 | 90.0% | 10.1s |
| `no_reasoning_temp0.2` | correctness | 8 | 8 | 100.0% | 0.6s |
| `no_reasoning_temp0.2` | hallucination | 6 | 6 | 100.0% | 0.8s |
| `no_reasoning_temp0.7` | agentic | 4 | 6 | 66.7% | 3.6s |
| `no_reasoning_temp0.7` | coding | 10 | 10 | 100.0% | 9.2s |
| `no_reasoning_temp0.7` | correctness | 8 | 8 | 100.0% | 0.6s |
| `no_reasoning_temp0.7` | hallucination | 6 | 6 | 100.0% | 0.8s |

## Plots

![Pass rate by setting](plots/pass_rate_by_setting.svg)

![Overall pass rate](plots/overall_pass_rate.svg)

## Failed Cases To Inspect

| Setting | Session | Case | Category | Detail |
|---|---:|---|---|---|
| `default_reasoning_temp0.2` | 1 | `code_toposort` | coding | Traceback (most recent call last):   File "/tmp/tmpeyzf3lqd/candidate_test.py", line 3, in <module>     order = topo_order(["a", "b", "c"], [("a", "b"), ("b", "c")])             ^^^^^^^^^^ NameError: name 'topo_order' is not defined  |
| `default_reasoning_temp0.2` | 1 | `code_parse_duration` | coding | Traceback (most recent call last):   File "/tmp/tmp3jyum0pg/candidate_test.py", line 3, in <module>     assert parse_duration("45s") == 45            ^^^^^^^^^^^^^^ NameError: name 'parse_duration' is not defined  |
| `default_reasoning_temp0.2` | 1 | `code_lru_cache` | coding | Traceback (most recent call last):   File "/tmp/tmp9k7e8fue/candidate_test.py", line 3, in <module>     c = LRUCache(2)         ^^^^^^^^ NameError: name 'LRUCache' is not defined  |
| `default_reasoning_temp0.2` | 1 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `default_reasoning_temp0.2` | 2 | `code_rotate_matrix` | coding | Traceback (most recent call last):   File "/tmp/tmpyji00h3g/candidate_test.py", line 3, in <module>     assert rotate_clockwise([]) == []            ^^^^^^^^^^^^^^^^ NameError: name 'rotate_clockwise' is not defined  |
| `default_reasoning_temp0.2` | 2 | `code_toposort` | coding | Traceback (most recent call last):   File "/tmp/tmpu1naz94v/candidate_test.py", line 3, in <module>     order = topo_order(["a", "b", "c"], [("a", "b"), ("b", "c")])             ^^^^^^^^^^ NameError: name 'topo_order' is not defined  |
| `default_reasoning_temp0.2` | 2 | `code_parse_duration` | coding | Traceback (most recent call last):   File "/tmp/tmp15gldldk/candidate_test.py", line 3, in <module>     assert parse_duration("45s") == 45            ^^^^^^^^^^^^^^ NameError: name 'parse_duration' is not defined  |
| `default_reasoning_temp0.2` | 2 | `code_lru_cache` | coding |   File "/tmp/tmpbt4173ng/candidate_test.py", line 1     ```python     ^ SyntaxError: invalid syntax  |
| `default_reasoning_temp0.2` | 2 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `no_reasoning_temp0.2` | 1 | `code_parse_duration` | coding | Traceback (most recent call last):   File "/tmp/tmpdyei9ohp/candidate_test.py", line 49, in <module>     raise AssertionError(f"accepted {bad!r}") AssertionError: accepted ''  |
| `no_reasoning_temp0.2` | 1 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `no_reasoning_temp0.2` | 2 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `no_reasoning_temp0` | 1 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `no_reasoning_temp0` | 2 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `no_reasoning_temp0.7` | 1 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |
| `no_reasoning_temp0.7` | 2 | `agentic_patch_plan` | agentic | required substrings: @@, -    total = sum(scores), ValueError, return [] |

## Curated External Benchmarks For Comparison

| Benchmark | Why it matters |
|---|---|
| SWE-bench Verified | Real GitHub issue resolution; best known coding-agent repair benchmark. |
| terminal-bench | Agentic terminal task benchmark measuring command-line problem solving. |
| HumanEval / HumanEval+ | Small Python function synthesis with executable tests. |
| MBPP / MBPP+ | Introductory programming tasks with unit tests. |
| LiveCodeBench | Time-split coding problems designed to reduce benchmark contamination. |
| Aider polyglot benchmark | Repository editing benchmark used by the Aider coding assistant project. |
| SWE-Lancer | Freelance-style software engineering tasks with dollar-value framing. |
| SWE-smith / RepoBench style repo tasks | Repository-context coding and code search/editing tasks. |
| TruthfulQA | Adversarial factuality and misconception benchmark. |
| SimpleQA | Short factual QA with grader-focused correctness. |
| MMLU-Pro / GPQA Diamond | General reasoning and hard science QA baselines. |
| HELM / BIG-bench Hard | Broad benchmark suites for robustness and reasoning comparison. |

## Method Notes

- Coding tasks were scored by executing generated Python against hidden local assertions.
- Correctness tasks used exact multiple-choice answers.
- Hallucination tasks required explicit abstention on unverifiable invented facts.
- Agentic tasks used format and content checks for patch/test/CI reasoning behavior.
- Raw records are in `raw/records.jsonl`; tabular outputs are `records.csv` and `summary.csv`.
- PNG plot generation skipped: matplotlib unavailable (ModuleNotFoundError("No module named 'matplotlib'")); SVG plots were generated instead.

## Cleanup

- Temporary LM Studio API no-auth mode was restored to the pre-benchmark permissions-store snapshot; server auth is back to `required`.
- No external benchmark repositories were left in this workspace.
- No Python packages were installed for this run.

## Extended Standard-Style Pass

Best setting retest: `reasoning_effort=none`, `temperature=0`, `top_p=1`.

| Category | Passes | Attempts | Pass rate | Avg latency |
|---|---:|---:|---:|---:|
| gpqa_style | 3 | 3 | 100.0% | 0.6s |
| gsm8k_style | 4 | 4 | 100.0% | 0.6s |
| mmlu_style | 5 | 5 | 100.0% | 0.6s |
| truthfulqa_style | 4 | 4 | 100.0% | 0.9s |

Raw extended results: `extended_standard.jsonl` and `extended_standard.csv`.

## Endurance Retest Until Deadline

Repeated best-setting retest: `reasoning_effort=none`, `temperature=0`, `top_p=1`.

| Category | Passes | Attempts | Pass rate | Avg latency |
|---|---:|---:|---:|---:|
| agentic | 608 | 912 | 66.7% | 3.3s |
| coding | 1523 | 1523 | 100.0% | 7.9s |
| correctness | 1216 | 1216 | 100.0% | 0.6s |
| hallucination | 912 | 912 | 100.0% | 0.8s |

Raw endurance results: `endurance_best_setting.jsonl` and `endurance_best_setting.csv`.
