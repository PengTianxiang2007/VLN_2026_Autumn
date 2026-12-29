#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_31b_handover
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_31b_handover
exec python -Bu "$X/execute.py" --gpu "$1" --stage "$2" --sha "$3" >> "$Y/$2/nav-$1-$(date -u +%s).log" 2>&1
