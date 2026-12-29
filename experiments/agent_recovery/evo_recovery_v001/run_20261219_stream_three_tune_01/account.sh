#!/bin/bash
set -eo pipefail
umask 077
A="$(cd "$(dirname "$0")" && pwd -P)"
cd "$A/../../../.."
R="$PWD/outputs/agent_recovery/evo_recovery_v001/$(basename "$A")"
source ../../../envs/activate-streamvln.sh
printf 'START personal %s %s\n' "$(date -u +%FT%TZ)" "$$" >> "$R/gpu$1.job"
status=0
python -Bu "$A/personal.py" --gpu "$1" >> "$R/gpu$1.log" 2>&1 || status=$?
printf 'END %s %s\n' "$(date -u +%FT%TZ)" "$status" >> "$R/gpu$1.job"
exit "$status"
