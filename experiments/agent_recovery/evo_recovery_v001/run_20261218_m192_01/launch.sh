#!/usr/bin/env bash
# One explicit job. Pass its run name, expert, card, mode, physical budget and ID file.
set -e -o pipefail
X="$(cd "$(dirname "$0")" && pwd -P)"
D="$(cd "$X/../../../.." && pwd -P)"
R="$(cd "$D/../../.." && pwd -P)"
Y="$D/outputs/agent_recovery/evo_recovery_v001/$(basename "$X")"
cd "$D"
tag=$1; expert=$2; gpu=$3; mode=$4; moves=$5; ids=$6; shift 6
out="$Y/$tag-$expert"
test ! -e "$out"
source "$R/envs/activate-$expert.sh"
P="$R/env/qwen27b-vllm/bin/python"
opts=()
case "$mode" in
    native) script=scripts/run_evo_recovery.py; opts+=(--mode native);;
    dev) script="$X/development.py";;
    online) script=scripts/run_m192_recovery.py;;
    *) exit 2;;
esac
if [[ "$mode" != native ]]; then
    opts+=(--port "$(cat "$Y/${SERVER:-qwen-01}/port")" --reader-python "$P")
fi
printf 'START %s %s %s\n' "$(date -u +%FT%TZ)" "$$" "$out" > "$out.job"
status=0
python -Bu "$script" --expert "$expert" --gpu "$gpu" --seed 100 --budget 500 --max-moves "$moves" --ids $(cat "$ids") "${opts[@]}" --output "$out" "$@" > "$out.log" 2>&1 || status=$?
printf 'END %s %s\n' "$(date -u +%FT%TZ)" "$status" >> "$out.job"
exit "$status"
