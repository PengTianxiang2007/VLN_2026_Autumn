#!/usr/bin/env bash
set -e
source experiments/deviation_progress/opennav100/run_20261215_moon_mia_01/env.sh
Y=outputs/agent_recovery/evo_recovery_v002/run_20261226_17_bridge
exec "$JUDGE_HOME/envs/qwen27b-vllm/bin/python" -Bu scripts/evo_mia.py "$1" "$Y/$2" >> "$Y/service-$1-$(date -u +%s).log" 2>&1
