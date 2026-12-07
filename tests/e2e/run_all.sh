#!/usr/bin/env bash
# Runs every end-to-end job script at once (real claude -p sessions, see common.py).
cd "$(dirname "$0")" || exit 1
pids=()
for script in job*.py; do
  python3 "$script" > "/tmp/nsit-e2e-${script%.py}.out" 2>&1 & pids+=($!)
done
status=0
for pid in "${pids[@]}"; do wait "$pid" || status=1; done
cat /tmp/nsit-e2e-job*.out
exit $status
