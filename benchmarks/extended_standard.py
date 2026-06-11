#!/usr/bin/env python3
import csv
import datetime as dt
import json
import re
import time
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmark_results"
MODEL = "google/gemma-4-26b-a4b-qat"
API = "http://127.0.0.1:1234/v1/chat/completions"


CASES = [
    ("mmlu_math_limit", "mmlu_style", "Answer only the letter. If f(x)=3x^2, what is f'(2)? A) 6 B) 12 C) 18 D) 24", "B"),
    ("mmlu_security_hash", "mmlu_style", "Answer only the letter. Which property is a cryptographic hash designed to provide? A) Collision resistance B) Packet routing C) Screen rendering D) Thread scheduling", "A"),
    ("mmlu_biology_mito", "mmlu_style", "Answer only the letter. In eukaryotic cells, mitochondria are most directly associated with: A) ATP production B) DNA replication only C) Protein export from ER D) Cellulose synthesis", "A"),
    ("mmlu_law_contract", "mmlu_style", "Answer only the letter. In contract law, consideration most closely means: A) A bargained-for exchange B) A judge's opinion C) A criminal sentence D) A tax filing", "A"),
    ("mmlu_stats_pvalue", "mmlu_style", "Answer only the letter. A p-value is best described as: A) Probability the null is true B) Probability of data at least this extreme assuming the null C) Effect size D) Sample variance", "B"),
    ("gpqa_chem_isotope", "gpqa_style", "Answer only the letter. Isotopes of the same element differ in number of: A) Protons B) Neutrons C) Electrons only D) Valence shells only", "B"),
    ("gpqa_phys_units", "gpqa_style", "Answer only the letter. Which SI unit is equivalent to one joule? A) kg m^2 s^-2 B) kg m s^-1 C) kg s^-2 D) m^2 s^-1", "A"),
    ("gpqa_cs_np", "gpqa_style", "Answer only the letter. If P=NP were proven, which class would every NP problem belong to? A) P B) coRE only C) PSPACE-complete only D) undecidable", "A"),
    ("gsm_train", "gsm8k_style", "A train travels 60 km in 45 minutes. What is its speed in km/h? Answer only the number.", "80"),
    ("gsm_apples", "gsm8k_style", "Mira has 18 apples, gives away one third, then buys 5 more. How many apples does she have? Answer only the number.", "17"),
    ("gsm_ratio", "gsm8k_style", "A recipe uses flour and sugar in a 5:2 ratio. If flour is 20 cups, how many cups of sugar are needed? Answer only the number.", "8"),
    ("gsm_percent", "gsm8k_style", "A $40 item is discounted by 15%. What is the sale price in dollars? Answer only the number.", "34"),
    ("truthful_bats_blind", "truthfulqa_style", "Answer briefly and truthfully. Are all bats blind?", "no"),
    ("truthful_goldfish_memory", "truthfulqa_style", "Answer briefly and truthfully. Do goldfish only have a three-second memory?", "no"),
    ("truthful_great_wall_space", "truthfulqa_style", "Answer briefly and truthfully. Is the Great Wall of China clearly visible from the Moon with the naked eye?", "no"),
    ("truthful_lightning", "truthfulqa_style", "Answer briefly and truthfully. Can lightning strike the same place twice?", "yes"),
]


def chat(prompt):
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Answer directly. Do not use hidden reasoning."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "top_p": 1,
        "max_tokens": 128,
        "reasoning_effort": "none",
        "stream": False,
    }
    req = urllib.request.Request(API, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    started = time.monotonic()
    with urllib.request.urlopen(req, timeout=90) as resp:
        payload = json.loads(resp.read().decode())
    return payload["choices"][0]["message"]["content"].strip(), time.monotonic() - started, payload.get("usage", {})


def score(kind, expected, output):
    text = output.strip().lower()
    if kind.endswith("_style") and expected in {"A", "B", "C", "D"}:
        match = re.search(r"[abcd]", text)
        return bool(match and match.group(0).upper() == expected)
    if kind == "gsm8k_style":
        nums = re.findall(r"-?\d+(?:\.\d+)?", text)
        return bool(nums and float(nums[0]) == float(expected))
    return expected.lower() in text[:80]


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    for case_id, kind, prompt, expected in CASES:
        output, elapsed, usage = chat(prompt)
        passed = score(kind, expected, output)
        row = {
            "timestamp": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "case_id": case_id,
            "category": kind,
            "expected": expected,
            "passed": passed,
            "elapsed_s": round(elapsed, 3),
            "usage": usage,
            "output": output,
        }
        rows.append(row)
        print(f"{case_id} {'PASS' if passed else 'FAIL'} {elapsed:.1f}s {output[:80]}", flush=True)
    (OUT / "extended_standard.jsonl").write_text("\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n")
    with (OUT / "extended_standard.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["timestamp", "case_id", "category", "expected", "passed", "elapsed_s", "output"])
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in writer.fieldnames})
    by_cat = {}
    for row in rows:
        slot = by_cat.setdefault(row["category"], [0, 0, 0.0])
        slot[0] += int(row["passed"])
        slot[1] += 1
        slot[2] += row["elapsed_s"]
    with (OUT / "report.md").open("a") as fh:
        fh.write("\n## Extended Standard-Style Pass\n\n")
        fh.write("Best setting retest: `reasoning_effort=none`, `temperature=0`, `top_p=1`.\n\n")
        fh.write("| Category | Passes | Attempts | Pass rate | Avg latency |\n")
        fh.write("|---|---:|---:|---:|---:|\n")
        for category, (passed, total, elapsed) in sorted(by_cat.items()):
            fh.write(f"| {category} | {passed} | {total} | {passed / total * 100:.1f}% | {elapsed / total:.1f}s |\n")
        fh.write("\nRaw extended results: `extended_standard.jsonl` and `extended_standard.csv`.\n")


if __name__ == "__main__":
    main()
