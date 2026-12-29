#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_22_facing
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_22_facing
exec python -Bu "$X/driver.py" --gpu "$1" --part "$2" --sha "$3" >> "$Y/$2/gpu-$1-$(date -u +%s).log" 2>&1
