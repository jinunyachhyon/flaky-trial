#!/usr/bin/env bash
# Continue the verified Scope A queue and regenerate the consolidated tables.
set -u
cd "$(dirname "$0")/.." || exit 1

printf 'Scope A supervisor started %s\n' "$(date -Iseconds)"
python3 flakebench-validation/scope_a.py execute --workers 2 --wait-for-lock
python3 flakebench-validation/report_scope_a.py
python3 flakebench-validation/run_scope_a_gradle.py
python3 flakebench-validation/retry_scope_a_fastjson.py
python3 flakebench-validation/retry_scope_a_timeouts.py
python3 flakebench-validation/replay_scope_a_od.py
python3 flakebench-validation/report_scope_a.py
printf 'Scope A supervisor finished %s\n' "$(date -Iseconds)"
