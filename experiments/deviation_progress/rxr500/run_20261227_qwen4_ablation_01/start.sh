#!/usr/bin/env bash
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
out="outputs/deviation_progress/rxr500/$(basename "$here")"
source ../../../envs/activate-qwen4-vllm.sh
unset http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY
export NO_PROXY='*' no_proxy='*' PYTHONDONTWRITEBYTECODE=1
exec "$QWEN_VENV/bin/python" -Bu "$here/pipeline.py" >>"$out/dispatch.log" 2>&1
