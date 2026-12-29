#!/usr/bin/env bash
set -euo pipefail
umask 077
d="$(cd "$(dirname "$0")" && pwd -P)"
cd "$d/../../../.."
base="$(cd ../../.. && pwd -P)"
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NO_PROXY='*' no_proxy='*' CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONDONTWRITEBYTECODE=1
export XDG_CACHE_HOME="$base/resources/cache/qwen4-gguf"
export CUDA_CACHE_PATH="$XDG_CACHE_HOME/cuda" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
[[ "$1" =~ ^[a-z]+[0-9]+$ ]]
out="outputs/deviation_progress/rxr500/$(basename "$d")/$1"
mkdir -p "$out"
exec "$base/envs/qwen4-gguf/bin/python" -Bu "$d/launch.py" "$1" >>"$out/dispatch.log" 2>&1
