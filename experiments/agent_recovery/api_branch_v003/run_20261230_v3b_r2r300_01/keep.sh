#!/bin/bash
set -eu
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cd "$here/../../../.."
out="outputs/agent_recovery/api_branch_v003/$(basename "$here")"
mkdir -p "$out"
exec 9>"$out/keep.lock"
flock -n 9 || exit 0
while [ ! -e "$out/done" ] && [ ! -e "$out/stop" ]; do
    bash "$here/start.sh" >>"$out/watch.log" 2>&1 && break
    sleep 20
done
