#!/bin/bash
set -eo pipefail
umask 077
ulimit -c 0
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../../.."
source ../../../envs/activate-streamvln.sh
export ASENAVLN_VENV=/mnt/fdu/gezuhao/workspace/PengTianxiang/envs/asenavln
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
unset RECOVERY_API_KEY OPENAI_API_KEY OPENAI_BASE_URL CODEX_API_KEY
exec python -Bu "$here/pipeline.py" --root "$(dirname "$here")" "$@"
