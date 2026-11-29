#!/usr/bin/env bash
# More repeated passes (see eval_repeticiones.sh), launched while the first six run.
set -euo pipefail
cd "$(dirname "$0")/../.."
source smoke/dgx_env.sh
set -a; source .env; set +a
export PYTHONUNBUFFERED=1
P=reports/final/partes
run() {
    local name=$1; shift
    uv run python -m agent.evaluate --configs full --out "$P/$name.json" \
        --traces-dir "$P/trazas_$name" --resume "$@" > "logs/final_$name.log" 2>&1 &
    echo "$name: PID $!"
}
echo "=== Final · repeticiones 2 · $(date +%H:%M)"
run eval_big_thinking_full_r2 --brains big_thinking
run eval_base_full_r3 --brains base
ARCA_AGENT_RLM_ADAPTER=rlm/weights/agent_sft_lora run eval_rlm18_full_r3 --brains rlm
wait
echo "=== done $(date +%H:%M)"
