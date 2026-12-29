#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
d=agent_recovery/evo_recovery_v002/run_20261227_64_vlm_value
case "$1" in 3|4|5|7) ;; *) echo 'Card not allocated'; exit 2;; esac
exec python -Bu "experiments/$d/collect.py" run --gpu "$1" --service "$2" --seal "$3" >> "outputs/$d/nav-$1-$(date -u +%s).log" 2>&1
