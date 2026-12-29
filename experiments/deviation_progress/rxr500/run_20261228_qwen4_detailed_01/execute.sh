#!/usr/bin/env bash
set -euo pipefail
umask 077
d="$(cd "$(dirname "$0")" && pwd -P)"
cd "$d/../../../.."
out="outputs/deviation_progress/rxr500/$(basename "$d")"
phase="$1"
if [ -f "$out/$phase/status.json" ] && python3 -B -c "import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))['phase']=='complete' else 1)" "$out/$phase/status.json"; then
  echo "$phase already finished"
else
  bash "$d/start.sh" "$phase"
fi
python3 -Bu "$d/stats.py" "$phase" > "$out/$phase/metrics.log" 2>&1
