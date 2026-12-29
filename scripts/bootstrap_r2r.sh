#!/usr/bin/env bash
# From a fresh clone: bash scripts/bootstrap_r2r.sh streamvln [--mp3d-archive FILE]
set -euo pipefail
project="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
model="${1:-streamvln}"
if [[ "$model" != streamvln && "$model" != janusvln && "$model" != asenavln ]]; then
  echo "Usage: bash scripts/bootstrap_r2r.sh {streamvln|janusvln|asenavln} [--mp3d-archive FILE]" >&2
  exit 2
fi
if (( $# )); then shift; fi
cd "$project"
python3 scripts/prepare_r2r.py data --backbone "$model" "$@"
python3 scripts/prepare_r2r.py software --backbone "$model"
python3 scripts/prepare_r2r.py weights --backbone "$model"
bash scripts/setup.sh "$model" r2r
python3 scripts/check_environment.py --backbone "$model" --benchmark r2r \
  --output "${VLN_OUTPUT_ROOT:-outputs}/checks/${model}_r2r.json"
