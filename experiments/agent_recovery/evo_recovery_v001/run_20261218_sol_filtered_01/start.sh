#!/usr/bin/env bash
set -e -o pipefail
umask 077
X="$(cd "$(dirname "$0")" && pwd -P)"
cd "$X/../../../.."
Y="$PWD/outputs/${X#"$PWD/experiments/"}"
mkdir -p "$Y"
source ../../../envs/activate-streamvln.sh
exec python -Bu "$X/resident.py" "$@" >> "$Y/resident.log" 2>&1
