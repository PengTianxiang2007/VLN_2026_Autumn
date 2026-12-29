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
  asenavln)
    resources="${VLN_RESOURCE_ROOT:?Set VLN_RESOURCE_ROOT to your personal resources directory}"
    venv="${ASENAVLN_VENV:-$(dirname "$resources")/envs/asenavln}"
    if [[ ! -x "$venv/bin/python" ]]; then
      ensure_python
      uv venv "$venv" --python 3.9.25 --no-python-downloads
    fi
    uv_install --python "$venv/bin/python" \
      -r "$resources/software/asena/upstream/asena_vln/requirements.txt" \
      -r "$project/backbone/asenavln/requirements-habitat.txt"
    archive="$resources/software/StreamVLN/habitat-sim-0.2.4-py3.9-headless-bullet.tar.bz2"
    if [[ ! -f "$venv/lib/python3.9/site-packages/habitat_sim.pth" ]]; then
      echo "5e833354536f8e2b69995b58d737fa115ef2df4c56dd8e5c082867f91696facd  $archive" | sha256sum -c -
      tar -xjf "$archive" -C "$venv" --keep-old-files lib/python3.9/site-packages
    fi
    link="$project/backbone/asenavln/.venv"
    if [[ ! -e "$link" && ! -L "$link" ]]; then
      ln -s "$venv" "$link"
    elif [[ ! "$link" -ef "$venv" ]]; then
      echo "Preserving existing environment at $link. Set ASENAVLN_VENV=$venv when running." >&2
    fi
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
  *) echo 'Usage: bash scripts/setup.sh {streamvln|janusvln|asenavln} [r2r|rxr] | vlnverse | internvla_n1' >&2; exit 2 ;;
esac
if [[ -n "$benchmark" ]]; then
  python3 "$project/core/paths.py" --backbone "$model" --benchmark "$benchmark"
else
  python3 "$project/core/paths.py" --backbone "$model"
fi
