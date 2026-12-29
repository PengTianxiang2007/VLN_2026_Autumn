#!/bin/bash
set -eo pipefail
umask 077
source ../../../envs/activate-streamvln.sh
C=experiments/agent_recovery/evo_recovery_v001/run_20261219_stream_t2_codebot_sol_high_02b
IFS= read -r credential < "$1"
unlink "$1"
rmdir "${1%/*}"
[ -n "$credential" ]
printf '%s\n' "$credential" | python -Bu "$C/launch.py"
