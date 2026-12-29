#!/usr/bin/env bash
set -e -o pipefail
umask 077
X="$(cd "$(dirname "$0")" && pwd -P)"
cd "$X/../../../.."
source ../../../envs/activate-streamvln.sh
exec python -Bu "$X/launch.py" >> "outputs/${X#"$PWD/experiments/"}/runner.log" 2>&1
