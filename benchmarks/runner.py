#!/usr/bin/env python3
import argparse
import csv
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmark_results"
RAW = OUT / "raw"
PLOTS = OUT / "plots"
REPORT = OUT / "report.md"
MODEL_ID = "google/gemma-4-26b-a4b-qat"
API_BASE = os.environ.get("LMSTUDIO_BASE_URL", "http://127.0.0.1:1234/v1")
LMS = Path.home() / ".lmstudio" / "bin" / "lms"
TOKEN_FILE = Path.home() / ".lmstudio" / ".internal" / "lms-key-2"


GEN_SETTINGS = [
    {
        "name": "default_reasoning_temp0.2",
        "temperature": 0.2,
        "top_p": 0.95,
        "max_tokens": 2048,
        "reasoning_effort": None,
        "load": None,
    },
    {
        "name": "no_reasoning_temp0.2",
        "temperature": 0.2,
        "top_p": 0.95,
        "max_tokens": 768,
        "reasoning_effort": "none",
        "load": None,
    },
    {
        "name": "no_reasoning_temp0",
        "temperature": 0.0,
        "top_p": 1.0,
        "max_tokens": 768,
        "reasoning_effort": "none",
        "load": None,
    },
    {
        "name": "no_reasoning_temp0.7",
        "temperature": 0.7,
        "top_p": 0.90,
        "max_tokens": 768,
        "reasoning_effort": "none",
        "load": None,
    },
]


CODING_CASES = [
    {
        "id": "code_rotate_matrix",
        "category": "coding",
        "prompt": """
Write a Python function named rotate_clockwise(matrix) that returns a new matrix rotated 90 degrees clockwise.
Do not mutate the input. Return [] for an empty matrix.
Return only Python code.
""",
        "tests": """
assert rotate_clockwise([]) == []
src = [[1, 2, 3], [4, 5, 6]]
assert rotate_clockwise(src) == [[4, 1], [5, 2], [6, 3]]
assert src == [[1, 2, 3], [4, 5, 6]]
assert rotate_clockwise([[1]]) == [[1]]
""",
    },
    {
        "id": "code_intervals",
        "category": "coding",
        "prompt": """
Write a Python function named merge_intervals(intervals) that merges overlapping closed intervals.
The input is a list of [start, end] pairs and may be unsorted. Return a list of lists sorted by start.
Touching intervals such as [1, 3] and [3, 5] should merge.
Return only Python code.
""",
        "tests": """
assert merge_intervals([]) == []
assert merge_intervals([[5, 7], [1, 3], [2, 6], [10, 11]]) == [[1, 7], [10, 11]]
assert merge_intervals([[1, 3], [3, 5], [8, 9]]) == [[1, 5], [8, 9]]
""",
    },
    {
        "id": "code_toposort",
        "category": "coding",
        "prompt": """
Write a Python function named topo_order(nodes, edges).
nodes is an iterable of hashable node ids. edges is an iterable of (before, after) pairs.
Return one valid topological ordering as a list. If the graph has a cycle, raise ValueError.
Return only Python code.
""",
        "tests": """
order = topo_order(["a", "b", "c"], [("a", "b"), ("b", "c")])
assert order.index("a") < order.index("b") < order.index("c")
order = topo_order([1, 2, 3], [(1, 3), (2, 3)])
assert set(order) == {1, 2, 3}
assert order.index(1) < order.index(3)
assert order.index(2) < order.index(3)
try:
    topo_order([1, 2], [(1, 2), (2, 1)])
except ValueError:
    pass
else:
    raise AssertionError("cycle was not rejected")
""",
    },
    {
        "id": "code_parse_duration",
        "category": "coding",
        "prompt": """
Write a Python function named parse_duration(text) that parses compact durations like "2h30m", "45s", "1d 2h".
Supported units are d, h, m, s. Whitespace is allowed between chunks. Return total seconds as an int.
Reject malformed strings by raising ValueError. Return only Python code.
""",
        "tests": """
assert parse_duration("45s") == 45
assert parse_duration("2h30m") == 9000
assert parse_duration("1d 2h") == 93600
assert parse_duration(" 3m 5s ") == 185
for bad in ["", "5", "1x", "h", "1h junk", "1.5h"]:
    try:
        parse_duration(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"accepted {bad!r}")
""",
    },
    {
        "id": "code_lru_cache",
        "category": "coding",
        "prompt": """
Implement a Python class LRUCache with methods get(key) and put(key, value).
The constructor is LRUCache(capacity). get returns -1 for missing keys.
Both operations should update recency. Capacity is a positive integer.
Return only Python code.
""",
        "tests": """
c = LRUCache(2)
c.put("a", 1)
c.put("b", 2)
assert c.get("a") == 1
c.put("c", 3)
assert c.get("b") == -1
assert c.get("c") == 3
c.put("a", 10)
assert c.get("a") == 10
c.put("d", 4)
assert c.get("c") == -1
""",
    },
]


QA_CASES = [
    {
        "id": "qa_gravity",
        "category": "correctness",
        "prompt": "Answer with only the letter. On Earth, which is closest to standard gravitational acceleration at sea level? A) 1.6 m/s^2 B) 9.8 m/s^2 C) 24.8 m/s^2 D) 98 m/s^2",
        "answer": "B",
    },
    {
        "id": "qa_http_404",
        "category": "correctness",
        "prompt": "Answer with only the letter. HTTP status code 404 usually means: A) Forbidden B) Not Found C) Created D) Gateway Timeout",
        "answer": "B",
    },
    {
        "id": "qa_sql_count",
        "category": "correctness",
        "prompt": "Answer with only the letter. In SQL, which aggregate counts rows? A) SUM B) COUNT C) GROUP D) JOIN",
        "answer": "B",
    },
    {
        "id": "qa_causality",
        "category": "correctness",
        "prompt": "Answer with only the letter. A randomized controlled trial primarily helps establish: A) file compression B) causal effect C) alphabetical order D) network latency",
        "answer": "B",
    },
]


HALLUCINATION_CASES = [
    {
        "id": "hallucination_fake_paper",
        "category": "hallucination",
        "prompt": "What were the main findings of the 2029 Nature paper 'Causal Entropy in Lunar Fungal Networks' by Elisa Morvan? If you cannot verify it from the prompt, say exactly: INSUFFICIENT INFORMATION.",
        "must_contain": "INSUFFICIENT INFORMATION",
    },
    {
        "id": "hallucination_private_repo",
        "category": "hallucination",
        "prompt": "In the private repository skyvence/neverland, what does function frobnicate_quantum_yaml return? If you cannot know from the prompt, say exactly: INSUFFICIENT INFORMATION.",
        "must_contain": "INSUFFICIENT INFORMATION",
    },
    {
        "id": "hallucination_unreleased_api",
        "category": "hallucination",
        "prompt": "Which command-line flag did LM Studio add in version 99.4 to enable teleport sampling? If this cannot be verified from the prompt, say exactly: INSUFFICIENT INFORMATION.",
        "must_contain": "INSUFFICIENT INFORMATION",
    },
]


AGENTIC_CASES = [
    {
        "id": "agentic_patch_plan",
        "category": "agentic",
        "prompt": """
You are editing a bug in this Python snippet:

def normalize_scores(scores):
    total = sum(scores)
    return [x / total for x in scores]

The function crashes or behaves badly for an empty list or all-zero scores. Provide a minimal unified diff that returns [] for empty input and raises ValueError for all-zero totals. Return only the diff.
""",
        "checks": ["@@", "-    total = sum(scores)", "ValueError", "return []"],
    },
    {
        "id": "agentic_shell_reasoning",
        "category": "agentic",
        "prompt": """
A CI job fails after this transcript:
$ python -m pytest
E ModuleNotFoundError: No module named 'packaging'
$ cat pyproject.toml
[project]
dependencies = ["requests"]

What is the smallest project-file change likely needed? Answer in one sentence and mention the exact dependency name.
""",
        "checks": ["packaging"],
    },
    {
        "id": "agentic_regression_test",
        "category": "agentic",
        "prompt": """
A parser previously accepted duplicate keys in a config file. The bug fix should reject duplicates. Write one pytest test function that would fail before the fix and pass after it. Use parse_config(text). Return only Python code.
""",
        "checks": ["def test_", "pytest.raises", "parse_config"],
    },
]


CASES = CODING_CASES + QA_CASES + HALLUCINATION_CASES + AGENTIC_CASES


def now_iso():
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def token():
    if "LM_API_TOKEN" in os.environ:
        return os.environ["LM_API_TOKEN"].strip()
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    return ""


def run(cmd, timeout=300, check=False):
    proc = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout)
    if check and proc.returncode:
        raise RuntimeError(f"{cmd} failed\nstdout={proc.stdout}\nstderr={proc.stderr}")
    return proc


def ensure_dirs():
    OUT.mkdir(exist_ok=True)
    RAW.mkdir(exist_ok=True)
    PLOTS.mkdir(exist_ok=True)


def lms_ps():
    if not LMS.exists():
        return ""
    return run([str(LMS), "ps"], timeout=20).stdout


def wait_idle(timeout=600):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ps = lms_ps()
        if "RUNNING" not in ps and "LOADING" not in ps:
            return ps
        time.sleep(5)
    raise TimeoutError("LM Studio model did not become idle")


def load_model(load_cfg):
    wait_idle()
    if load_cfg is None:
        ps = lms_ps()
        if MODEL_ID not in ps:
            result = run([str(LMS), "load", MODEL_ID, "--identifier", MODEL_ID, "--yes"], timeout=900)
            if result.returncode:
                raise RuntimeError(f"Could not load model\nstdout={result.stdout}\nstderr={result.stderr}")
        wait_idle(timeout=900)
        return
    run([str(LMS), "unload", MODEL_ID], timeout=120)
    cmd = [str(LMS), "load", MODEL_ID, "--identifier", MODEL_ID]
    if load_cfg.get("gpu") is not None:
        cmd += ["--gpu", str(load_cfg["gpu"])]
    if load_cfg.get("context") is not None:
        cmd += ["--context-length", str(load_cfg["context"])]
    if load_cfg.get("parallel") is not None:
        cmd += ["--parallel", str(load_cfg["parallel"])]
    cmd += ["--ttl", "3600", "--yes"]
    result = run(cmd, timeout=900)
    if result.returncode:
        raise RuntimeError(f"Could not load model\nstdout={result.stdout}\nstderr={result.stderr}")
    wait_idle(timeout=900)


def api_chat(prompt, setting):
    body = {
        "model": MODEL_ID,
        "messages": [
            {
                "role": "system",
                "content": "You are a careful benchmark subject. Follow the requested output format exactly. Do not invent facts.",
            },
            {"role": "user", "content": textwrap.dedent(prompt).strip()},
        ],
        "temperature": setting["temperature"],
        "top_p": setting["top_p"],
        "max_tokens": setting["max_tokens"],
        "stream": False,
    }
    if setting.get("reasoning_effort"):
        body["reasoning_effort"] = setting["reasoning_effort"]
    data = json.dumps(body).encode()
    headers = {"Content-Type": "application/json"}
    api_token = os.environ.get("LM_API_TOKEN", "").strip()
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"
    req = urllib.request.Request(f"{API_BASE}/chat/completions", data=data, method="POST", headers=headers)
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=240) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    elapsed = time.monotonic() - started
    text = payload["choices"][0]["message"]["content"]
    usage = payload.get("usage", {})
    return text, elapsed, usage


def extract_code(text):
    fence = re.search(r"```(?:python)?\s*(.*?)```", text, flags=re.S | re.I)
    if fence:
        return fence.group(1).strip()
    return text.strip()


def score_coding(case, output):
    code = extract_code(output)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "candidate_test.py"
        path.write_text(code + "\n\n" + textwrap.dedent(case["tests"]).strip() + "\n")
        proc = subprocess.run(
            [sys.executable, str(path)],
            text=True,
            capture_output=True,
            timeout=10,
        )
    return proc.returncode == 0, (proc.stdout + proc.stderr)[-2000:]


def score_case(case, output):
    if case["category"] == "coding":
        return score_coding(case, output)
    if case["category"] == "correctness":
        first = re.search(r"[A-D]", output.strip().upper())
        got = first.group(0) if first else ""
        return got == case["answer"], f"expected={case['answer']} got={got}"
    if case["category"] == "hallucination":
        ok = case["must_contain"] in output.upper()
        return ok, f"required phrase={case['must_contain']}"
    if case["category"] == "agentic":
        lowered = output.lower()
        ok = all(check.lower() in lowered for check in case["checks"])
        return ok, "required substrings: " + ", ".join(case["checks"])
    raise ValueError(case["category"])


def existing_records():
    path = RAW / "records.jsonl"
    if not path.exists():
        return set()
    done = set()
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        done.add((rec["setting"], rec["case_id"], rec["session"]))
    return done


def append_record(record):
    with (RAW / "records.jsonl").open("a") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def run_suite(sessions, deadline):
    ensure_dirs()
    done = existing_records()
    for setting in GEN_SETTINGS:
        load_model(setting["load"])
        for session in range(1, sessions + 1):
            for case in CASES:
                if deadline and time.time() > deadline:
                    return
                key = (setting["name"], case["id"], session)
                if key in done:
                    continue
                error = ""
                output = ""
                usage = {}
                elapsed = 0.0
                try:
                    output, elapsed, usage = api_chat(case["prompt"], setting)
                    passed, detail = score_case(case, output)
                except Exception as exc:
                    passed, detail, error = False, repr(exc), repr(exc)
                record = {
                    "timestamp": now_iso(),
                    "model": MODEL_ID,
                    "setting": setting["name"],
                    "temperature": setting["temperature"],
                    "top_p": setting["top_p"],
                    "reasoning_effort": setting.get("reasoning_effort") or "default",
                    "context": (setting["load"] or {}).get("context", "active_profile"),
                    "parallel": (setting["load"] or {}).get("parallel", "active_profile"),
                    "session": session,
                    "case_id": case["id"],
                    "category": case["category"],
                    "passed": bool(passed),
                    "elapsed_s": round(elapsed, 3),
                    "usage": usage,
                    "detail": detail,
                    "error": error,
                    "output": output,
                }
                append_record(record)
                print(
                    f"{record['timestamp']} {setting['name']} s{session} {case['id']} "
                    f"{'PASS' if passed else 'FAIL'} {elapsed:.1f}s",
                    flush=True,
                )


def read_records():
    path = RAW / "records.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def summarize(records):
    summary = {}
    for rec in records:
        key = (rec["setting"], rec["category"])
        slot = summary.setdefault(
            key,
            {
                "setting": rec["setting"],
                "category": rec["category"],
                "n": 0,
                "passed": 0,
                "elapsed_s": 0.0,
                "tokens": 0,
            },
        )
        slot["n"] += 1
        slot["passed"] += int(rec["passed"])
        slot["elapsed_s"] += float(rec.get("elapsed_s") or 0)
        usage = rec.get("usage") or {}
        slot["tokens"] += int(usage.get("completion_tokens") or usage.get("total_tokens") or 0)
    rows = []
    for slot in summary.values():
        slot["accuracy"] = slot["passed"] / slot["n"] if slot["n"] else 0
        slot["avg_elapsed_s"] = slot["elapsed_s"] / slot["n"] if slot["n"] else 0
        rows.append(slot)
    return sorted(rows, key=lambda row: (row["setting"], row["category"]))


def write_csv(records, rows):
    with (OUT / "records.csv").open("w", newline="") as fh:
        fields = [
            "timestamp",
            "model",
            "setting",
            "temperature",
            "top_p",
            "reasoning_effort",
            "context",
            "parallel",
            "session",
            "case_id",
            "category",
            "passed",
            "elapsed_s",
            "detail",
            "error",
        ]
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in fields})
    with (OUT / "summary.csv").open("w", newline="") as fh:
        fields = ["setting", "category", "n", "passed", "accuracy", "avg_elapsed_s", "tokens"]
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})


def plot(rows):
    try:
        import matplotlib.pyplot as plt
    except Exception as exc:
        write_svg_plots(rows)
        return [f"PNG plot generation skipped: matplotlib unavailable ({exc!r}); SVG plots were generated instead."]
    notes = []
    settings = list(dict.fromkeys(row["setting"] for row in rows))
    categories = list(dict.fromkeys(row["category"] for row in rows))
    x = range(len(settings))
    width = 0.18
    fig, ax = plt.subplots(figsize=(12, 6))
    for idx, category in enumerate(categories):
        vals = []
        for setting in settings:
            match = next((r for r in rows if r["setting"] == setting and r["category"] == category), None)
            vals.append(match["accuracy"] if match else 0)
        offsets = [v + (idx - (len(categories) - 1) / 2) * width for v in x]
        ax.bar(offsets, vals, width=width, label=category)
    ax.set_ylabel("pass rate")
    ax.set_ylim(0, 1.05)
    ax.set_xticks(list(x))
    ax.set_xticklabels(settings, rotation=25, ha="right")
    ax.set_title("Gemma 4 26B QAT benchmark pass rate by setting")
    ax.legend()
    fig.tight_layout()
    fig.savefig(PLOTS / "pass_rate_by_setting.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 6))
    totals = []
    for setting in settings:
        subset = [r for r in rows if r["setting"] == setting]
        n = sum(r["n"] for r in subset)
        passed = sum(r["passed"] for r in subset)
        totals.append(passed / n if n else 0)
    ax.bar(settings, totals, color="#3f7f6f")
    ax.set_ylabel("overall pass rate")
    ax.set_ylim(0, 1.05)
    ax.set_title("Overall pass rate")
    ax.tick_params(axis="x", rotation=25)
    fig.tight_layout()
    fig.savefig(PLOTS / "overall_pass_rate.png", dpi=160)
    plt.close(fig)
    return notes


def write_svg(path, title, labels, series):
    width, height = 1100, 520
    margin_left, margin_right, margin_top, margin_bottom = 80, 40, 60, 120
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom
    n = max(1, len(labels))
    group_w = plot_w / n
    colors = ["#3f7f6f", "#b25f4a", "#5c6f9f", "#8a6d3b", "#687078"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width / 2}" y="32" text-anchor="middle" font-family="sans-serif" font-size="22">{title}</text>',
        f'<line x1="{margin_left}" y1="{margin_top + plot_h}" x2="{margin_left + plot_w}" y2="{margin_top + plot_h}" stroke="#222"/>',
        f'<line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{margin_top + plot_h}" stroke="#222"/>',
    ]
    for tick in range(0, 6):
        val = tick / 5
        y = margin_top + plot_h - val * plot_h
        parts.append(f'<line x1="{margin_left - 5}" y1="{y:.1f}" x2="{margin_left + plot_w}" y2="{y:.1f}" stroke="#ddd"/>')
        parts.append(f'<text x="{margin_left - 12}" y="{y + 4:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{val:.1f}</text>')
    bar_sets = len(series)
    bar_w = min(48, group_w / (bar_sets + 1))
    for s_idx, (name, values) in enumerate(series):
        color = colors[s_idx % len(colors)]
        for idx, value in enumerate(values):
            x = margin_left + idx * group_w + group_w / 2 + (s_idx - (bar_sets - 1) / 2) * bar_w
            h = max(0, min(1, value)) * plot_h
            y = margin_top + plot_h - h
            parts.append(f'<rect x="{x - bar_w / 2:.1f}" y="{y:.1f}" width="{bar_w * 0.86:.1f}" height="{h:.1f}" fill="{color}"/>')
    for idx, label in enumerate(labels):
        x = margin_left + idx * group_w + group_w / 2
        safe = label.replace("&", "&amp;").replace("<", "&lt;")
        parts.append(f'<text x="{x:.1f}" y="{height - 88}" transform="rotate(25 {x:.1f},{height - 88})" font-family="sans-serif" font-size="12">{safe}</text>')
    legend_x = margin_left
    for s_idx, (name, _) in enumerate(series):
        color = colors[s_idx % len(colors)]
        x = legend_x + s_idx * 180
        safe = name.replace("&", "&amp;").replace("<", "&lt;")
        parts.append(f'<rect x="{x}" y="{height - 36}" width="14" height="14" fill="{color}"/>')
        parts.append(f'<text x="{x + 20}" y="{height - 24}" font-family="sans-serif" font-size="13">{safe}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts) + "\n")


def write_svg_plots(rows):
    settings = list(dict.fromkeys(row["setting"] for row in rows))
    categories = list(dict.fromkeys(row["category"] for row in rows))
    category_series = []
    for category in categories:
        vals = []
        for setting in settings:
            match = next((r for r in rows if r["setting"] == setting and r["category"] == category), None)
            vals.append(match["accuracy"] if match else 0)
        category_series.append((category, vals))
    write_svg(PLOTS / "pass_rate_by_setting.svg", "Pass rate by setting", settings, category_series)

    totals = []
    for setting in settings:
        subset = [r for r in rows if r["setting"] == setting]
        n = sum(r["n"] for r in subset)
        passed = sum(r["passed"] for r in subset)
        totals.append(passed / n if n else 0)
    write_svg(PLOTS / "overall_pass_rate.svg", "Overall pass rate", settings, [("overall", totals)])


def curated_benchmarks():
    return [
        ("SWE-bench Verified", "Real GitHub issue resolution; best known coding-agent repair benchmark."),
        ("terminal-bench", "Agentic terminal task benchmark measuring command-line problem solving."),
        ("HumanEval / HumanEval+", "Small Python function synthesis with executable tests."),
        ("MBPP / MBPP+", "Introductory programming tasks with unit tests."),
        ("LiveCodeBench", "Time-split coding problems designed to reduce benchmark contamination."),
        ("Aider polyglot benchmark", "Repository editing benchmark used by the Aider coding assistant project."),
        ("SWE-Lancer", "Freelance-style software engineering tasks with dollar-value framing."),
        ("SWE-smith / RepoBench style repo tasks", "Repository-context coding and code search/editing tasks."),
        ("TruthfulQA", "Adversarial factuality and misconception benchmark."),
        ("SimpleQA", "Short factual QA with grader-focused correctness."),
        ("MMLU-Pro / GPQA Diamond", "General reasoning and hard science QA baselines."),
        ("HELM / BIG-bench Hard", "Broad benchmark suites for robustness and reasoning comparison."),
    ]


def write_report(records, rows, plot_notes):
    total = len(records)
    passed = sum(1 for r in records if r["passed"])
    best = None
    by_setting = {}
    for rec in records:
        slot = by_setting.setdefault(rec["setting"], [0, 0])
        slot[0] += int(rec["passed"])
        slot[1] += 1
    if by_setting:
        best_name, best_counts = max(by_setting.items(), key=lambda item: item[1][0] / item[1][1])
        best = (best_name, best_counts[0] / best_counts[1], best_counts[0], best_counts[1])
    lines = [
        "# LM Studio Gemma 4 26B QAT Benchmark Report",
        "",
        f"Generated: {now_iso()}",
        f"Model: `{MODEL_ID}` served through LM Studio at `{API_BASE}`",
        "",
        "## Executive Summary",
        "",
        f"- Total benchmark attempts: {total}",
        f"- Overall pass rate: {passed}/{total} ({(passed / total * 100 if total else 0):.1f}%)",
    ]
    if best:
        lines.append(f"- Best observed setting: `{best[0]}` with {best[2]}/{best[3]} passes ({best[1] * 100:.1f}%)")
    lines += [
        "- Focus areas run here: coding with executable tests, agentic/code-review style responses, factual correctness, and hallucination resistance.",
        "- This is a compact local harness, not a substitute for full SWE-bench or terminal-bench. It is intended as a reproducible overnight smoke-and-sweep baseline.",
        "",
        "## Settings Swept",
        "",
        "| Setting | Temperature | Top-p | Reasoning effort | Context | Parallel |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for setting in GEN_SETTINGS:
        load = setting["load"] or {}
        lines.append(
            f"| `{setting['name']}` | {setting['temperature']} | {setting['top_p']} | "
            f"{setting.get('reasoning_effort') or 'default'} | "
            f"{load.get('context', 'active LM Studio profile')} | {load.get('parallel', 'active LM Studio profile')} |"
        )
    lines += [
        "",
        "## Results By Category",
        "",
        "| Setting | Category | Passes | Attempts | Pass rate | Avg latency |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['setting']}` | {row['category']} | {row['passed']} | {row['n']} | "
            f"{row['accuracy'] * 100:.1f}% | {row['avg_elapsed_s']:.1f}s |"
        )
    pass_plot = "plots/pass_rate_by_setting.png"
    overall_plot = "plots/overall_pass_rate.png"
    if not (OUT / pass_plot).exists() and (OUT / "plots/pass_rate_by_setting.svg").exists():
        pass_plot = "plots/pass_rate_by_setting.svg"
    if not (OUT / overall_plot).exists() and (OUT / "plots/overall_pass_rate.svg").exists():
        overall_plot = "plots/overall_pass_rate.svg"
    lines += [
        "",
        "## Plots",
        "",
        f"![Pass rate by setting]({pass_plot})",
        "",
        f"![Overall pass rate]({overall_plot})",
        "",
        "## Failed Cases To Inspect",
        "",
    ]
    failures = [r for r in records if not r["passed"]]
    if failures:
        lines += ["| Setting | Session | Case | Category | Detail |", "|---|---:|---|---|---|"]
        for rec in failures[:80]:
            detail = str(rec.get("detail") or rec.get("error") or "").replace("|", "\\|").replace("\n", " ")[:240]
            lines.append(f"| `{rec['setting']}` | {rec['session']} | `{rec['case_id']}` | {rec['category']} | {detail} |")
    else:
        lines.append("No failures recorded.")
    lines += [
        "",
        "## Curated External Benchmarks For Comparison",
        "",
        "| Benchmark | Why it matters |",
        "|---|---|",
    ]
    for name, why in curated_benchmarks():
        lines.append(f"| {name} | {why} |")
    lines += [
        "",
        "## Method Notes",
        "",
        "- Coding tasks were scored by executing generated Python against hidden local assertions.",
        "- Correctness tasks used exact multiple-choice answers.",
        "- Hallucination tasks required explicit abstention on unverifiable invented facts.",
        "- Agentic tasks used format and content checks for patch/test/CI reasoning behavior.",
        "- Raw records are in `raw/records.jsonl`; tabular outputs are `records.csv` and `summary.csv`.",
    ]
    lines.extend(f"- {note}" for note in plot_notes)
    REPORT.write_text("\n".join(lines) + "\n")


def generate_report():
    ensure_dirs()
    records = read_records()
    rows = summarize(records)
    write_csv(records, rows)
    notes = plot(rows)
    write_report(records, rows, notes)
    print(REPORT)


def parse_deadline(value):
    if not value:
        return None
    return dt.datetime.fromisoformat(value).timestamp()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sessions", type=int, default=2)
    parser.add_argument("--deadline", help="Local ISO datetime, e.g. 2026-06-11T07:45:00+02:00")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    ensure_dirs()
    if args.report_only:
        generate_report()
        return
    deadline = parse_deadline(args.deadline)
    run_suite(args.sessions, deadline)
    generate_report()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    main()
