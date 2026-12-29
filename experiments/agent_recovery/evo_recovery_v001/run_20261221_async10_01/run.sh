set -eo pipefail
source ../../../envs/activate-streamvln.sh
d=$(dirname "$0")
mapfile -t ids < "$d/ids.txt"
exec python -Bu "$d/run.py" --expert streamvln --ids "${ids[@]}" --gpu 2 --qwen-gpu 1 \
  --reader-python "$PWD/../../../envs/qwen27b-vllm/bin/python" --max-moves 0 --max-interventions 0 \
  --output "outputs/agent_recovery/evo_recovery_v001/$(basename "$d")"
