#!/usr/bin/env bash
set -e
source ../../../envs/activate-asenavln.sh
D=agent_recovery/evo_recovery_v002/run_20261227_54_recipient
mkdir -p "outputs/$D"
exec python -Bu "experiments/$D/recipient.py" --gpu "$1" --seal "$2" >> "outputs/$D/nav-$1-$(date -u +%s).log" 2>&1
