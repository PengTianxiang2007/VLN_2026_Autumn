#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_32b_prompt
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_32b_prompt
mkdir -p "$Y"
exec python -Bu "$X/probe.py" --gpu "$1" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
