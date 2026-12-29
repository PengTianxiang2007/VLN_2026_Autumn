#!/usr/bin/env bash
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
base="$(cd ../../.. && pwd -P)"
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NO_PROXY='*' no_proxy='*' CUDA_DEVICE_ORDER=PCI_BUS_ID
export XDG_CACHE_HOME="$base/resources/cache/qwen4-gguf"
export CUDA_CACHE_PATH="$XDG_CACHE_HOME/cuda"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
out="outputs/deviation_progress/rxr500/$(basename "$here")"
mkdir -p "$CUDA_CACHE_PATH" "$out"
exec "$base/envs/qwen4-gguf/bin/python" -Bu "$here/schedule.py" >>"$out/dispatch.log" 2>&1
