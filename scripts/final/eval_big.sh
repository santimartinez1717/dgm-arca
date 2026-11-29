#!/usr/bin/env bash
# Final project: the phase-4 bench with the course's Qwen3.8-27B-FP8 (brains big and
# big_thinking, agent/react_agent.py EndpointBrain). One process per configuration, each with
# its own checkpoint; resumable: run it again and every part goes on.
#
#   nohup bash scripts/final/eval_big.sh [brain] > logs/final_eval_big.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/../.."
source smoke/dgx_env.sh
set -a; source .env; set +a   # UMBRAL_BIG_URL, UMBRAL_BIG_MODEL, UMBRAL_BIG_KEY
export PYTHONUNBUFFERED=1
brain=${1:-big}
configs=(${CONFIGS:-full no_auditor no_playbook flat_memory})
echo "=== Final · evaluate brain=$brain · $(git log --oneline -1 | cut -c1-7) · $(date +%H:%M)"
pids=()
for config in "${configs[@]}"; do
    uv run python -m agent.evaluate --brains "$brain" --configs "$config" \
        --out "reports/final/partes/eval_${brain}_${config}.json" \
        --traces-dir "reports/final/partes/trazas_${brain}_${config}" --resume \
        > "logs/final_eval_${brain}_${config}.log" 2>&1 &
    pids+=($!)
    echo "$brain/$config: PID $!"
done
for pid in "${pids[@]}"; do wait "$pid" || echo "PID $pid failed"; done
echo "=== done $(date +%H:%M)"
