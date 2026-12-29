#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_46_retry
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_46_retry
case "$2" in open|r2r) ;; *) exit 2 ;; esac
mkdir -p "$Y/$2"
exec python -Bu "$X/run_retry.py" --gpu "$1" --stage "$2" --seal "$3" >> "$Y/$2/retry-$1-$(date -u +%s).log" 2>&1
