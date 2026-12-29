set -eo pipefail
cd "$(dirname "$0")"
Z=$PWD
R=$(cd ../../../../../../../../..;pwd)
source "$R/envs/activate-qwen27b.sh"
exec "$QWEN_VENV/bin/python" -Bu "$Z/run.py"
