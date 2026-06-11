#!/usr/bin/env python3
import argparse
import csv
import datetime as dt
import json
import time
from pathlib import Path

import runner


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmark_results"
PATH = OUT / "endurance_best_setting.jsonl"
SETTING = {
    "name": "endurance_no_reasoning_temp0",
    "temperature": 0.0,
    "top_p": 1.0,
    "max_tokens": 768,
    "reasoning_effort": "none",
    "load": None,
}


def parse_deadline(value):
    return dt.datetime.fromisoformat(value).timestamp()


def append(row):
    with PATH.open("a") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")


def run_until(deadline):
    OUT.mkdir(exist_ok=True)
    session = 1
    if PATH.exists():
        for line in PATH.read_text().splitlines():
            if line.strip():
                session = max(session, json.loads(line).get("session", 0) + 1)
    while time.time() < deadline:
        for case in runner.CASES:
            if time.time() >= deadline:
                break
            started = time.monotonic()
            try:
                output, elapsed, usage = runner.api_chat(case["prompt"], SETTING)
                passed, detail = runner.score_case(case, output)
                error = ""
            except Exception as exc:
                output, elapsed, usage, passed, detail, error = "", time.monotonic() - started, {}, False, repr(exc), repr(exc)
            row = {
                "timestamp": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "setting": SETTING["name"],
                "session": session,
                "case_id": case["id"],
                "category": case["category"],
                "passed": bool(passed),
                "elapsed_s": round(elapsed, 3),
                "detail": detail,
                "error": error,
                "usage": usage,
                "output": output,
            }
            append(row)
            print(f"{row['timestamp']} endurance s{session} {case['id']} {'PASS' if passed else 'FAIL'} {elapsed:.1f}s", flush=True)
        session += 1


def summarize():
    if not PATH.exists():
        return []
    rows = [json.loads(line) for line in PATH.read_text().splitlines() if line.strip()]
    with (OUT / "endurance_best_setting.csv").open("w", newline="") as fh:
        fields = ["timestamp", "setting", "session", "case_id", "category", "passed", "elapsed_s", "detail", "error"]
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
    by_cat = {}
    for row in rows:
        slot = by_cat.setdefault(row["category"], [0, 0, 0.0])
        slot[0] += int(row["passed"])
        slot[1] += 1
        slot[2] += float(row.get("elapsed_s") or 0)
    with (OUT / "report.md").open("a") as fh:
        fh.write("\n## Endurance Retest Until Deadline\n\n")
        fh.write("Repeated best-setting retest: `reasoning_effort=none`, `temperature=0`, `top_p=1`.\n\n")
        fh.write("| Category | Passes | Attempts | Pass rate | Avg latency |\n")
        fh.write("|---|---:|---:|---:|---:|\n")
        for category, (passed, total, elapsed) in sorted(by_cat.items()):
            fh.write(f"| {category} | {passed} | {total} | {passed / total * 100:.1f}% | {elapsed / total:.1f}s |\n")
        fh.write("\nRaw endurance results: `endurance_best_setting.jsonl` and `endurance_best_setting.csv`.\n")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--deadline", required=True)
    parser.add_argument("--summary-only", action="store_true")
    args = parser.parse_args()
    if not args.summary_only:
        run_until(parse_deadline(args.deadline))
    summarize()


if __name__ == "__main__":
    main()
