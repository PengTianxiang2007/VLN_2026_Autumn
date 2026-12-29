#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_02_reentry
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_02_reentry
exec python -Bu "$X/run.py" --gpu "$1" --service "$2" >> "$Y/worker-$1-$(date -u +%s).log" 2>&1
