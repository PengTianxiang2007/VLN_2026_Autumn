set -eo pipefail
source ../../../envs/activate-streamvln.sh
d=$(dirname "$0")
case "$1" in
  a) nav=2; detector=1; parity=1;;
  b) nav=5; detector=3; parity=0;;
  *) exit 2;;
esac
mapfile -t ids < <(awk -v p="$parity" 'NR%2==p' "$d/ids.txt")
exec python -Bu "$d/run.py" --expert streamvln --ids "${ids[@]}" --gpu "$nav" --qwen-gpu "$detector" \
  --reader-python "$PWD/../../../envs/qwen27b-vllm/bin/python" --max-moves 0 --max-interventions 0 \
  --output "outputs/agent_recovery/evo_recovery_v001/$(basename "$d")/$1"
