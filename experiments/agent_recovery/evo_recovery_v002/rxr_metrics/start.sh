#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002
Y=outputs/agent_recovery/evo_recovery_v002
case "$1" in 36|45|51|55) ;; *) exit 2 ;; esac
v=("$X"/run_*_"$1"_*)
test "${#v[@]}" = 1
d="$Y/$(basename "${v[0]}")/rxr"
mkdir -p "$d"
state=()
if test "$1" = 51; then state=(--state "${4:?need frozen policy}"); fi
exec python -Bu "$X/rxr_metrics/runtime.py" "$1" --gpu "$2" --stage rxr --seal "$3" "${state[@]}" >>"$d/nav-$2-$(date -u +%s).log" 2>&1
