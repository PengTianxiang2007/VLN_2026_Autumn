#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_44_reconsider
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_44_reconsider
mkdir -p "$Y"
exec python -Bu "$X/learn_release.py" --gpu "$1" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
