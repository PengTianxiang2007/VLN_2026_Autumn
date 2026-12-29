#!/usr/bin/env bash
set -eu
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_26_suffix
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_26_suffix
R=outputs/agent_recovery/evo_recovery_v002/run_20261226_17_bridge
exec python -Bu "$X/run.py" --gpu "$1" --mode "$2" --reader-dir "$(realpath "$R/$3")" --sha "$4" >> "$Y/$2/nav-$1-$(date -u +%s).log" 2>&1
