#!/bin/bash
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
test -f "$here/$1/candidate.json"
source ../../../envs/activate-streamvln.sh
source /mnt/fdu/gezuhao/workspace/PengTianxiang/dove-proxy/proxy-on.sh >/dev/null
unset RECOVERY_API_KEY OPENAI_API_KEY OPENAI_BASE_URL CODEX_API_KEY
exec python -Bu scripts/run_prompt_branch.py --run "$here/$1"
