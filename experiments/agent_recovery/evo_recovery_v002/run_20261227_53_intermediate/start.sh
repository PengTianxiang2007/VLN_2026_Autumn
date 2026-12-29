#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
D=agent_recovery/evo_recovery_v002/run_20261227_53_intermediate
mkdir -p "outputs/$D"
exec python -Bu "experiments/$D/interpolate.py" --gpu "$1" --sha "$2" >> "outputs/$D/nav-$1-$(date -u +%s).log" 2>&1
