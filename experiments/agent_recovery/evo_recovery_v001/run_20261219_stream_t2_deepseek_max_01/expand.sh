#!/bin/bash
set -eo pipefail
umask 077
source ../../../envs/activate-streamvln.sh
L=experiments/agent_recovery/evo_recovery_v001/run_20261219_stream_t2_deepseek_max_01
IFS= read -r api_key < "$1"
unlink "$1"
rmdir "${1%/*}"
[ -n "$api_key" ]
echo 'Starting supplemental workers'
printf '%s\n' "$api_key" | python -Bu "$L/expand.py"
