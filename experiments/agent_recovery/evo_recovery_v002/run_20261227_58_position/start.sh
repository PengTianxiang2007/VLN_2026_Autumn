#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_58_position
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_58_position
mkdir -p "$Y"
exec python -Bu "$X/repeat.py" --gpu "$1" --sha "$2" >> "$Y/gpu-$1-$(date -u +%s).log" 2>&1
