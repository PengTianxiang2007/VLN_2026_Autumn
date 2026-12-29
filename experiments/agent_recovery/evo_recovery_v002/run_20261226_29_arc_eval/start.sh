#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_29_arc_eval
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_29_arc_eval
exec python -Bu "$X/worker.py" --gpu "$1" --sha "$2" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
