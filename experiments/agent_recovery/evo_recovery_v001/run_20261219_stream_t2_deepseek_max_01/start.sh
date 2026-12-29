#!/bin/bash
set -eo pipefail
umask 077
source ../../../envs/activate-streamvln.sh
L=experiments/agent_recovery/evo_recovery_v001/run_20261219_stream_t2_deepseek_max_01
H=experiments/agent_recovery/evo_recovery_v001/t2_harness
IFS= read -r api_key < "$1"
unlink "$1"
rmdir "${1%/*}"
[ -n "$api_key" ]
printf '%s\n' "$api_key" | python -Bu "$L/check.py"
printf '%s\n' "$api_key" | python -Bu "$H/run.py" --backend deepseek --model deepseek-flash --effort max --run-id run_20261219_stream_t2_deepseek_max_01 --gpus 0 4 6 --supervisor-gpu 3 --key-stdin
