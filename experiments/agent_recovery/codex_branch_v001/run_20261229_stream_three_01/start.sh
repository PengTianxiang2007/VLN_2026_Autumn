#!/bin/bash
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
case "$1" in v1|v2|v3) ;; *) exit 2;; esac
source ../../../envs/activate-streamvln.sh
source /mnt/fdu/gezuhao/workspace/PengTianxiang/dove-proxy/proxy-on.sh >/dev/null
unset RECOVERY_API_KEY OPENAI_API_KEY OPENAI_BASE_URL CODEX_API_KEY
exec python -Bu scripts/run_codex_branch.py --run "$here/$1"
