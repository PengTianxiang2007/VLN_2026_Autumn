#!/usr/bin/env bash
set -eo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$here/../../../.."
source ../../../envs/activate-qwen4-vllm.sh
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NO_PROXY='*' no_proxy='*'
umask 077
out="outputs/deviation_progress/rxr500/$(basename "$here")"
exec "$QWEN_VENV/bin/python" -Bu "$here/dispatch.py" >>"$out/dispatch.log" 2>&1
