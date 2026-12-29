#!/usr/bin/env bash
set -euo pipefail
umask 077
d="$(cd "$(dirname "$0")" && pwd -P)"
cd "$d/../../../.."
base="$(cd ../../.. && pwd -P)"
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY Q4_LIVE_PROFILE Q4_LIVE_EXPERT Q4_LIVE_VARIANT Q4_LIVE_PERIOD
export NO_PROXY='*' no_proxy='*' CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONDONTWRITEBYTECODE=1
export XDG_CACHE_HOME="$base/resources/cache/qwen4-gguf"
export CUDA_CACHE_PATH="$XDG_CACHE_HOME/cuda"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
out="outputs/deviation_progress/rxr500/$(basename "$d")"
mkdir -p "$out"
if [[ "${1:-}" == --no-memory ]]; then
  mkdir -p "$out/no_memory"
  exec "$base/envs/qwen4-gguf/bin/python" -Bu "$d/offline.py" no_memory >>"$out/no_memory/dispatch.log" 2>&1
fi
if [[ "${1:-}" == --last ]]; then
  mkdir -p "$out/last"
  exec python3 -IBSu "$d/pipeline.py" --last >>"$out/last/pipeline.log" 2>&1
fi
exec python3 -IBSu "$d/pipeline.py" >>"$out/pipeline.log" 2>&1
