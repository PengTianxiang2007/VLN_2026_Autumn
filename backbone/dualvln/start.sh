#!/usr/bin/env bash
set -eo pipefail
umask 077
ulimit -c 0
cd "$(dirname "$0")/../.."
source backbone/dualvln/environment.sh
exec "$DUALVLN_PYTHON" -Bu scripts/run_dualvln.py "$@"
