#!/usr/bin/env bash
set -eo pipefail
d="$(cd "$(dirname "$0")" && pwd -P)"
cd "$d/../../../.."
case "$1" in
 streamvln) source ../../../envs/activate-streamvln.sh ;;
 asena) source ../../../envs/activate-asenavln.sh ;;
 *) exit 2 ;;
esac
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
exec python -Bu "$d/nav.py" "$@"
