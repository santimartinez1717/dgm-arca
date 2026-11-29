#!/usr/bin/env bash
# Issue 18, "cerrar el círculo": the agent's accepted traces as SFT data for the RLM brain,
# measured on the bench before and after. Every stage resumes if the Slurm session ends:
# run the same command in the next one.
#
#   bash scripts/fase4/cerrar_circulo.sh antes      # bench, brain=rlm with GRPO 2 (full config)
#   bash scripts/fase4/cerrar_circulo.sh collect    # traces on the 300 synthetic tasks (brain=base)
#   COLLECT_BRAIN=rlm bash scripts/fase4/cerrar_circulo.sh collect   # same tasks, brain=rlm (GRPO 2)
#   bash scripts/fase4/cerrar_circulo.sh convert    # accepted traces of both -> sft_train.jsonl
#   bash scripts/fase4/cerrar_circulo.sh train      # LoRA from GRPO 2 -> rlm/weights/agent_sft_lora
#   bash scripts/fase4/cerrar_circulo.sh despues    # bench, brain=rlm with agent_sft_lora
#   bash scripts/fase4/cerrar_circulo.sh compare    # table and McNemar, antes vs despues
#
# COLLECT_MINUTES (default 200) caps the collection; TRAIN_ARGS adds arguments to train_traces.
# Launch it with nohup as the lanzar-dgx skill says, e.g.
#   PYTHONUNBUFFERED=1 nohup bash scripts/fase4/cerrar_circulo.sh collect > logs/fase4_18_collect.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/../.."
stage="${1:?stage: antes | collect | convert | train | despues | compare}"

TRACES=outputs/agent_traces
INIT=rlm/weights/grpo2_lora
ADAPTER=rlm/weights/agent_sft_lora

if [ "$stage" != "compare" ]; then
    # One process on the 17 GB MIG at a time (CLAUDE.md): wait until the GPU is free.
    while ps -eo args | grep -v grep | grep -qE "python -m (rlm|tool_use|agent|api)\.|arca-api"; do
        echo "GPU busy, waiting ($(date +%H:%M))"
        sleep 60
    done
fi
source smoke/dgx_env.sh
export PYTHONUNBUFFERED=1
mkdir -p logs reports/fase4 "$TRACES"

echo "=== #18 $stage · $(git log --oneline -1 | cut -c1-7) · $(date +%H:%M)"
echo "    session ends in $(( (${SLURM_JOB_END_TIME:-$(date +%s)} - $(date +%s)) / 60 )) min"
case "$stage" in
    antes | despues)
        if [ "$stage" = antes ]; then adapter="$INIT"; else adapter="$ADAPTER"; fi
        [ -f "$adapter/adapter_model.safetensors" ] || { echo "no adapter at $adapter" >&2; exit 1; }
        # Same flags as scripts/fase4/eval_agent.sh json, only brain=rlm and the full agent.
        ARCA_AGENT_RLM_ADAPTER="$adapter" uv run python -m agent.evaluate --brains rlm \
            --configs full --out "reports/fase4/circulo_$stage.json" \
            --traces-dir "reports/fase4/circulo_trazas_$stage" --resume
        ;;
    collect)
        # brain=base keeps the file names of the first 61 runs; another brain gets a suffix.
        brain="${COLLECT_BRAIN:-base}"
        suffix=""; [ "$brain" = base ] || suffix="_$brain"
        ARCA_AGENT_RLM_ADAPTER="$INIT" uv run python -m agent.collect_traces \
            --tasks agent/bench/train_tasks.jsonl --brain "$brain" \
            --runs "$TRACES/runs$suffix.jsonl" --out "$TRACES/sft$suffix.jsonl" \
            --report "reports/fase4/traces_acceptance$suffix.json" \
            --max-minutes "${COLLECT_MINUTES:-200}"
        ;;
    convert)
        # The filters (check, auditor, median of steps) apply per brain; the examples add up.
        : > "$TRACES/sft_train.jsonl"
        for suffix in "" _rlm; do
            [ -f "$TRACES/runs$suffix.jsonl" ] || continue
            uv run python -m agent.collect_traces --only-convert --runs "$TRACES/runs$suffix.jsonl" \
                --out "$TRACES/sft$suffix.jsonl" --report "reports/fase4/traces_acceptance$suffix.json"
            cat "$TRACES/sft$suffix.jsonl" >> "$TRACES/sft_train.jsonl"
        done
        echo "$(wc -l < "$TRACES/sft_train.jsonl") examples in $TRACES/sft_train.jsonl"
        ;;
    train)
        # shellcheck disable=SC2086 # TRAIN_ARGS is a list of arguments
        uv run python -m agent.train_traces --data "$TRACES/sft_train.jsonl" --init-adapter "$INIT" \
            --output "$ADAPTER" ${TRAIN_ARGS:-}
        ;;
    compare)
        uv run python scripts/fase4/compare_circulo.py reports/fase4/circulo_antes.json \
            reports/fase4/circulo_despues.json --out reports/fase4/circulo_comparacion.md
        ;;
    *)
        echo "unknown stage $stage" >&2
        exit 2
        ;;
esac
echo "=== TODO TERMINADO ($(date +%H:%M))"
