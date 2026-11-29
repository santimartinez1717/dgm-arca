#!/usr/bin/env bash
# Final project: repeated passes of the bench (config full) to measure the noise between
# identical runs. Six processes at once (~5 GB each on the GPU; the 27B runs remotely).
# Every output is new (suffix _rN); resumable with --resume.
#
#   nohup bash scripts/final/eval_repeticiones.sh > logs/final_eval_repeticiones.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/../.."
source smoke/dgx_env.sh
set -a; source .env; set +a
export PYTHONUNBUFFERED=1
P=reports/final/partes
run() {  # name, then evaluate arguments
    local name=$1; shift
    uv run python -m agent.evaluate --configs full --out "$P/$name.json" \
        --traces-dir "$P/trazas_$name" --resume "$@" > "logs/final_$name.log" 2>&1 &
    echo "$name: PID $!"
}
echo "=== Final · repeticiones · $(git log --oneline -1 | cut -c1-7) · $(date +%H:%M)"
run eval_big_full_r3 --brains big
run eval_big_full_r4 --brains big
run eval_base_full_r2 --brains base
ARCA_AGENT_RLM_ADAPTER=rlm/weights/agent_sft_lora run eval_rlm18_full_r2 --brains rlm
UMBRAL_SYNTH_STEPS=6 run eval_multi_big_synth6_r2 --agent multi --brains big
ARCA_AGENT_RLM_ADAPTER=rlm/weights/agent_sft_lora UMBRAL_EXECUTOR_STEPS=6 \
    run eval_multi_rlm_steps6_r2 --agent multi --brains rlm
wait
echo "=== done $(date +%H:%M)"
