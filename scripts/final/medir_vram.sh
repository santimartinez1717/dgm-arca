#!/usr/bin/env bash
# Peak VRAM of each local brain (issue #53): two bench tasks (the two screening ones, the
# longest prompts) per brain, one process each. Results in reports/final/vram.json.
#   nohup bash scripts/final/medir_vram.sh > logs/final_vram.log 2>&1 &
set -u
cd "$(dirname "$0")/../.."
source smoke/dgx_env.sh
export PYTHONUNBUFFERED=1 PYTHONPATH=.
TRACES="${TMPDIR:-/tmp}/umbral_vram_traces"

run() {  # label, then agent.evaluate args
    local label=$1
    shift
    rm -f "reports/final/vram/$label.partial.jsonl"
    echo "=== $label $(date +%T)"
    uv run python scripts/final/medir_vram.py --label "$label" -- "$@" --limit 2 \
        --out "reports/final/vram/$label.json" --traces-dir "$TRACES/$label"
}

run base --brains base
run thinking --brains thinking
ARCA_AGENT_RLM_ADAPTER=rlm/weights/grpo2_lora run rlm_grpo2 --brains rlm
ARCA_AGENT_RLM_ADAPTER=rlm/weights/agent_sft_lora run rlm_agent_sft --brains rlm
echo "ALL_DONE $(date +%T)"
