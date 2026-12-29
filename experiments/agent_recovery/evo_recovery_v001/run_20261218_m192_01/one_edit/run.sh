set -eo pipefail
cd "$(dirname "$0")"
Z=$PWD
D=$(cd ../../../../..;pwd)
R=$(cd "$D"/../../..;pwd)
W=$D/outputs/agent_recovery/evo_recovery_v001/run_20261218_m192_01/one_edit
expert=$1
source "$R/envs/activate-$expert.sh"
python -Bu "$Z/branch.py" --expert "$expert" --gpu 1 --ids $(cat "$Z/../development.txt") --output "$W/$expert" --mode native > "$W/$expert.log" 2>&1
