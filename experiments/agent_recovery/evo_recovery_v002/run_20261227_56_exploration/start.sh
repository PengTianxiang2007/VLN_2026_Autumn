#!/usr/bin/env bash
set -e
source ../../../envs/activate-streamvln.sh
X=experiments/agent_recovery/evo_recovery_v002/run_20261227_56_exploration
Y=outputs/agent_recovery/evo_recovery_v002/run_20261227_56_exploration
test -e "$Y/design.json"
exec python -Bu "$X/explore.py" train --gpu "$1" --design "$2" >> "$Y/nav-$1-$(date -u +%s).log" 2>&1
