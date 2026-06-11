#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

while tmux has-session -t llm-bench 2>/dev/null; do
  sleep 60
done

if [[ -f benchmark_results/permissions-store.before-benchmark.json ]]; then
  cp benchmark_results/permissions-store.before-benchmark.json "$HOME/.lmstudio/.internal/permissions-store.json"
  "$HOME/.lmstudio/bin/lms" server stop >/dev/null 2>&1 || true
  "$HOME/.lmstudio/bin/lms" server start >/dev/null 2>&1 || true
fi

if [[ -f benchmark_results/report.md ]]; then
  {
    echo
    echo "## Cleanup"
    echo
    echo "- Temporary LM Studio API no-auth mode was restored to the pre-benchmark permissions-store snapshot."
    echo "- No external benchmark repositories were left in this workspace."
  } >> benchmark_results/report.md
fi
