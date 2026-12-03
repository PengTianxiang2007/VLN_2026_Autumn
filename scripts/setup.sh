#!/usr/bin/env bash
set -euo pipefail
project="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
model="${1:-}"
benchmark="${2:-}"
if [[ -n "$benchmark" && "$benchmark" != r2r && "$benchmark" != rxr ]]; then
  echo 'Expected r2r or rxr as the second argument.' >&2
  exit 2
fi
source "$project/scripts/uv_common.sh"
ensure_uv
case "$model" in
  streamvln)
    export STREAMVLN_VENV="${STREAMVLN_VENV:-$project/backbone/streamvln/.venv}"
    bash "$project/backbone/streamvln/scripts/setup_r2r_uv.sh"
    ;;
  janusvln)
    export JANUSVLN_VENV="${JANUSVLN_VENV:-$project/backbone/janusvln/.venv}"
    bash "$project/backbone/janusvln/scripts/setup_eval_uv.sh"
    ;;
  vlnverse)
    bash "$project/benchmarks/vlnverse/runner/setup_uv.sh"
    exit
    ;;
  internvla_n1)
    janus="${JANUSVLN_VENV:-$project/backbone/janusvln/.venv}/bin/python"
    [[ -x "$janus" ]] || { echo 'Prepare the JanusVLN environment first.' >&2; exit 1; }
    n1="$project/backbone/internvla_n1/.venv"
    if [[ ! -x "$n1/bin/python" ]]; then uv venv --python "$janus" "$n1"; fi
    janus_site="$("$janus" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
    pth="$n1/lib/python3.9/site-packages/reused_janus_dependencies.pth"
    if [[ ! -e "$pth" ]]; then
      printf '%s\n' "$janus_site" > "$pth"
    elif [[ "$(cat "$pth")" != "$janus_site" ]]; then
      echo "Existing Janus dependency path differs: $pth" >&2
      exit 1
    fi
    uv_install --python "$n1/bin/python" --no-deps -r "$project/migration/internvla_n1_overlay.txt"
    exit
    ;;
  *) echo 'Usage: bash scripts/setup.sh {streamvln|janusvln} [r2r|rxr] | vlnverse | internvla_n1' >&2; exit 2 ;;
esac
if [[ -n "$benchmark" ]]; then
  python3 "$project/core/paths.py" --backbone "$model" --benchmark "$benchmark"
else
  python3 "$project/core/paths.py" --backbone "$model"
fi
