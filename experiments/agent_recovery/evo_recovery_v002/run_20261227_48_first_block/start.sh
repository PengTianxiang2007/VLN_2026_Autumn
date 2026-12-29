#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_48_first_block
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_48_first_block
case "$2" in initial|followup) ;; *) exit 2 ;; esac
mkdir -p "$Y/$2"
exec python -Bu "$X/cross.py" --gpu "$1" --stage "$2" --seal "$3" >> "$Y/$2/nav-$1-$(date -u +%s).log" 2>&1
