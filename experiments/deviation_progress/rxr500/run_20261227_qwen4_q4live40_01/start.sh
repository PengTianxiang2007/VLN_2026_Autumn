#!/usr/bin/env bash
set -euo pipefail
umask 077
d="$(cd "$(dirname "$0")" && pwd -P)"
cd "$d/../../../.."
unset http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY
export NO_PROXY='*' no_proxy='*' PYTHONDONTWRITEBYTECODE=1
out="$PWD/outputs/deviation_progress/rxr500/$(basename "$d")"
case "$1" in asena|streamvln) ;; *) exit 2 ;; esac
mkdir -p "$out/$1"
exec python3 -IBSu "$d/launch.py" "$1" >>"$out/$1/watch.log" 2>&1
