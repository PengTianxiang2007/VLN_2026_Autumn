#!/usr/bin/env bash
set -eo pipefail
umask 077
d="$(cd "$(dirname "$0")" && pwd -P)"
cd "$d/../../../.."
unset http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY
export NO_PROXY='*' no_proxy='*' PYTHONDONTWRITEBYTECODE=1
out="$PWD/outputs/deviation_progress/rxr500/$(basename "$d")"
mkdir -p "$out"
if [[ "${1:-}" == detector ]]; then
    shift
    if [[ "$Q4_LIVE_VARIANT" == gguf ]]; then
        base="$(cd ../../.. && pwd -P)"
        export XDG_CACHE_HOME="$base/resources/cache/qwen4-gguf"
        export CUDA_CACHE_PATH="$XDG_CACHE_HOME/cuda"
        export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
        exec "$base/envs/qwen4-gguf/bin/python" -Bu "$d/detector.py" "$@"
    fi
    source ../../../envs/activate-qwen4-vllm.sh
    exec "$QWEN_VENV/bin/python" -Bu "$d/detector.py" "$@"
fi
exec python3 -IBSu "$d/watch.py" >>"$out/watch.log" 2>&1
