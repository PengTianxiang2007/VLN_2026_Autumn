#!/usr/bin/env bash
# Process-local setup, exactly as in the registered experiments.
set -e
cd "$(dirname "$(realpath "$0")")/.."
if [ -f ../../../envs/activate-streamvln.sh ]; then
    source ../../../envs/activate-streamvln.sh
fi
exec python -Bu scripts/evo_recovery_nav.py "$@"
