#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_56_exploration
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_56_exploration/held/"$2"
mkdir -p "$Y"
exec python -Bu "$X/transfer.py" run --gpu "$1" --stage "$2" --sha "$3" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
