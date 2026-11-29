#!/usr/bin/env bash
# Final project: the light multi-agent (agent/multi_agent.py) on the phase-4 bench, config
# full. The 27B plans and synthesises; the executors' brain is the argument (big or rlm, the
# latter with agent_sft_lora, the phase-1 model after #18). Resumable.
#
#   nohup bash scripts/final/eval_multi.sh big > logs/final_eval_multi_big.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/../.."
source smoke/dgx_env.sh
set -a; source .env; set +a
export PYTHONUNBUFFERED=1
export ARCA_AGENT_RLM_ADAPTER=rlm/weights/agent_sft_lora
brain=${1:-big}
echo "=== Final · multi executor=$brain · $(git log --oneline -1 | cut -c1-7) · $(date +%H:%M)"
uv run python -m agent.evaluate --agent multi --brains "$brain" --configs full \
    --out "reports/final/partes/eval_multi_${brain}.json" \
    --traces-dir "reports/final/partes/trazas_multi_${brain}" --resume
echo "=== done $(date +%H:%M)"
