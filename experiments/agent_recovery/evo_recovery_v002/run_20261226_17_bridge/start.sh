#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_17_bridge
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_17_bridge
exec python -Bu "$X/run.py" --gpu "$1" --reader-dir "$(realpath "$Y/$2")" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
