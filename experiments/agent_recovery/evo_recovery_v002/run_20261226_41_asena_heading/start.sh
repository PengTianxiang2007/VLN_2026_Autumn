#!/usr/bin/env bash
set -e
source ../../../envs/activate-asenavln.sh
D=agent_recovery/evo_recovery_v002/run_20261226_41_asena_heading
mkdir -p "outputs/$D"
exec python -Bu "experiments/$D/rollout.py" --gpu "$1" >> "outputs/$D/gpu-$1-$(date -u +%s).log" 2>&1
