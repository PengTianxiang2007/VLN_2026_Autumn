#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_14_open
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_14_open
exec python -Bu "$X/run_open.py" --gpu "$1" --reader-dir "$(realpath "$2")" >> "$Y/worker-$1-$(date -u +%s).log" 2>&1
