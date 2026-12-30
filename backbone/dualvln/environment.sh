# Source from the project or invoke start.sh from anywhere.
_dual_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
_dual_home="$(cd "$_dual_root/../../.." && pwd -P)"
export VLN_RESOURCE_ROOT="${VLN_RESOURCE_ROOT:-$_dual_home/resources}"
export DUALVLN_VENV="${DUALVLN_VENV:-$_dual_home/envs/dualvln}"
export DUALVLN_PYTHON="$DUALVLN_VENV/bin/python"
_dual_hab="$_dual_root/benchmarks/habitat_ce/habitat-lab-v0.2.4"
export PYTHONPATH="$_dual_root:$_dual_hab/habitat-lab:$_dual_hab/habitat-baselines"
export XDG_CACHE_HOME="$VLN_RESOURCE_ROOT/cache/dualvln"
export HF_HOME="$XDG_CACHE_HOME/huggingface" TORCH_HOME="$XDG_CACHE_HOME/torch"
export CUDA_CACHE_PATH="$XDG_CACHE_HOME/cuda" TRITON_CACHE_DIR="$XDG_CACHE_HOME/triton"
export MPLCONFIGDIR="$XDG_CACHE_HOME/matplotlib" NUMBA_CACHE_DIR="$XDG_CACHE_HOME/numba"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MAGNUM_LOG=quiet HABITAT_SIM_LOG=quiet
export CUDA_DEVICE_ORDER=PCI_BUS_ID TOKENIZERS_PARALLELISM=false
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
unset RECOVERY_API_KEY OPENAI_API_KEY OPENAI_BASE_URL CODEX_API_KEY
unset _dual_root _dual_home _dual_hab
