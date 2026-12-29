#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_51_stop_check
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_51_stop_check
case "$2" in train|open|r2r|rxr) ;; *) exit 2 ;; esac
mkdir -p "$Y/$2"
exec python -Bu "$X/collect.py" --gpu "$1" --stage "$2" --seal "$3" --state "${4:-none}" >> "$Y/$2/nav-$1-$(date -u +%s).log" 2>&1
