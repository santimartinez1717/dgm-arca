#!/usr/bin/env bash
# Phase 4 evaluation split into parallel processes, for a GPU with room for several
# (~8 GB each; the MIG 3g.71gb fits five). Each part writes its own checkpoint, so no two
# processes append to the same file; at the end the json parts are merged into
# reports/fase4/phase4_eval.partial.jsonl and one more --resume pass writes the full report
# without running anything. Resumable like eval_agent.sh: run it again and every part goes on.
#
#   PYTHONUNBUFFERED=1 nohup bash scripts/fase4/eval_paralelo.sh > logs/fase4_eval_paralelo.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/../.."
source smoke/dgx_env.sh
export PYTHONUNBUFFERED=1
export ARCA_RLM_ADAPTER=rlm/weights/grpo2_lora
mkdir -p logs reports/fase4/partes
eval_cmd=(uv run python -m agent.evaluate)
brains=(base rlm thinking)
configs=(full no_auditor no_playbook flat_memory)

echo "=== Fase 4 · evaluate en paralelo · $(git log --oneline -1 | cut -c1-7) · $(date +%H:%M)"
pids=()
# The JSON agent. full and no_auditor stay in the main checkpoint (one process: two would
# append to the same file); no_playbook and flat_memory go to reports/fase4/partes/.
"${eval_cmd[@]}" --brains "${brains[@]}" --configs full no_auditor \
    --out reports/fase4/phase4_eval.json --traces-dir reports/fase4/partes/trazas_full \
    --resume > logs/fase4_eval_full_no_auditor.log 2>&1 &
pids+=($!)
echo "json/full+no_auditor: PID $!"
for config in no_playbook flat_memory; do
    "${eval_cmd[@]}" --brains "${brains[@]}" --configs "$config" \
        --out "reports/fase4/partes/phase4_eval_$config.json" \
        --traces-dir "reports/fase4/partes/trazas_$config" --resume \
        > "logs/fase4_eval_$config.log" 2>&1 &
    pids+=($!)
    echo "json/$config: PID $!"
done
# grpo2_tools_lora as brain=rlm (see eval_agent.sh rlm_tools) and the CodeAgent contrast.
ARCA_AGENT_RLM_ADAPTER=rlm/weights/grpo2_tools_lora "${eval_cmd[@]}" --brains rlm \
    --configs "${configs[@]}" --out reports/fase4/phase4_eval_rlm_tools.json \
    --traces-dir reports/fase4/trazas_rlm_tools --resume > logs/fase4_eval_rlm_tools.log 2>&1 &
pids+=($!)
echo "rlm_tools: PID $!"
"${eval_cmd[@]}" --agent code --brains base thinking --configs full \
    --out reports/fase4/phase4_eval_code.json --traces-dir reports/fase4/trazas_code \
    --resume > logs/fase4_eval_code.log 2>&1 &
pids+=($!)
echo "code: PID $!"

failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
if [ "$failed" = 1 ]; then
    echo "=== ALGUNA PARTE FALLÓ ($(date +%H:%M)): mirar logs/fase4_eval_*.log y relanzar" >&2
    exit 1
fi

# Merge the json parts into the main checkpoint (duplicates are harmless: the last row of a
# key wins) and write the full report from it.
# The leading newline ends a torn last line, if any (empty and torn lines are skipped).
{ echo; cat reports/fase4/partes/phase4_eval_*.partial.jsonl; } >> reports/fase4/phase4_eval.partial.jsonl
"${eval_cmd[@]}" --brains "${brains[@]}" --configs "${configs[@]}" \
    --out reports/fase4/phase4_eval.json --traces-dir reports/fase4/trazas --resume
echo "=== TODO TERMINADO ($(date +%H:%M))"
