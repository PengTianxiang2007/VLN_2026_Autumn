#!/usr/bin/env bash
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
out="outputs/deviation_progress/rxr500/$(basename "$here")"
live="$(dirname "$here")/run_20261227_qwen4_live_01"
unset http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY
export NO_PROXY='*' no_proxy='*' PYTHONDONTWRITEBYTECODE=1
mkdir -p "$out/offline" "$out/online"
case "${1:-wait}" in
    offline)
        source ../../../envs/activate-qwen4-vllm.sh
        exec "$QWEN_VENV/bin/python" -Bu "$here/offline.py" >>"$out/offline/dispatch.log" 2>&1 ;;
    online)
        export Q4_LIVE_PROFILE=intervals Q4_LIVE_VARIANT=fp8
        exec python3 -IBSu "$live/watch.py" >>"$out/online/watch.log" 2>&1 ;;
    wait)
        exec python3 -BSu "$here/pipeline.py" >>"$out/pipeline.log" 2>&1 ;;
    *) exit 2 ;;
esac
