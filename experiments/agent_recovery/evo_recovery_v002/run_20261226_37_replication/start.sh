#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_37_replication
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_37_replication
mkdir -p "$Y"
exec python -Bu "$X/run.py" --gpu "$1" --sha "$2" >> "$Y/gpu-$1-$(date -u +%s).log" 2>&1
