# Source from the repository root. Private files and caches stay in PengTianxiang.
export JUDGE_HOME="$(realpath ../../..)"
export VLN_RESOURCE_ROOT="$JUDGE_HOME/resources"
export TMPDIR="$JUDGE_HOME/envs/tmp" TMP="$JUDGE_HOME/envs/tmp" TEMP="$JUDGE_HOME/envs/tmp"
export UV_CACHE_DIR="$VLN_RESOURCE_ROOT/cache/uv" UV_LINK_MODE=hardlink
export XDG_CACHE_HOME="$VLN_RESOURCE_ROOT/cache/opennav-judges"
export HF_HOME="$XDG_CACHE_HOME/hf" TORCH_HOME="$XDG_CACHE_HOME/torch"
export VLLM_CACHE_ROOT="$XDG_CACHE_HOME/vllm" TRITON_CACHE_DIR="$XDG_CACHE_HOME/triton"
export TORCHINDUCTOR_CACHE_DIR="$XDG_CACHE_HOME/inductor" CUDA_CACHE_PATH="$XDG_CACHE_HOME/cuda"
export VLLM_NO_USAGE_STATS=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export CUDA_DEVICE_ORDER=PCI_BUS_ID OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1
export JUDGE_PY="$JUDGE_HOME/envs/opennav-judges/bin/python"
