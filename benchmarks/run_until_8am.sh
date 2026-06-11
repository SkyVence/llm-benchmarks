#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p benchmark_results

deadline="${1:-2026-06-11T07:50:00+02:00}"
sessions="${SESSIONS:-2}"

exec python benchmarks/runner.py \
  --sessions "$sessions" \
  --deadline "$deadline"
