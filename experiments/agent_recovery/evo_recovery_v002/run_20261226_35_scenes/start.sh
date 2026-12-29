#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_35_scenes
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_35_scenes
mkdir -p "$Y"
exec python -Bu "$X/learn_scenes.py" --gpu "$1" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
