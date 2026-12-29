#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261226_45_reconsider_eval
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_45_reconsider_eval
case "$2" in open|r2r|rxr) ;; *) exit 2 ;; esac
mkdir -p "$Y/$2"
exec python -Bu "$X/run_release.py" --gpu "$1" --stage "$2" --seal "$3" >> "$Y/$2/nav-$1-$(date -u +%s).log" 2>&1
