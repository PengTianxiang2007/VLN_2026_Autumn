#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_50_natural
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_50_natural
mkdir -p "$Y"
exec python -Bu "$X/window.py" --gpu "$1" --seal "$2" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
