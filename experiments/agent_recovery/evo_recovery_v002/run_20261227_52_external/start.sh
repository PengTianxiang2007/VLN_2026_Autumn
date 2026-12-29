#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
D=agent_recovery/evo_recovery_v002/run_20261227_52_external
test -s "outputs/$D/seal.json"
exec python -Bu "experiments/$D/run_held.py" --gpu "$1" --stage "$2" --sha "$3" >>"outputs/$D/$2/nav-$1-$(date -u +%s).log" 2>&1
