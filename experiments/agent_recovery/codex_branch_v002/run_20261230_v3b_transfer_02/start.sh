#!/bin/bash
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
source ../../../envs/activate-streamvln.sh
export ASENAVLN_VENV=/mnt/fdu/gezuhao/workspace/PengTianxiang/envs/asenavln
source /mnt/fdu/gezuhao/workspace/PengTianxiang/dove-proxy/proxy-on.sh >/dev/null
unset RECOVERY_API_KEY OPENAI_API_KEY OPENAI_BASE_URL CODEX_API_KEY
exec python -Bu scripts/v3b_pool/run.py --root "$here/../run_20261230_v3b_transfer_01" "$@"
