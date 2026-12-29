#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
D=agent_recovery/evo_recovery_v002/run_20261227_55_handoff_online
case "$2" in open|r2r|rxr) ;; *) exit 2 ;; esac
mkdir -p "outputs/$D/$2"
exec python -Bu "experiments/$D/deploy.py" --gpu "$1" --stage "$2" --seal "$3" >> "outputs/$D/$2/nav-$1-$(date -u +%s).log" 2>&1
