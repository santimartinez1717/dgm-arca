# Tool-use SFT, steps 2-4, after scripts/fase2/sft_tools_data.sh: build the data, keep training
# the GRPO 2 adapter on it, and measure the result three ways, in parallel on the 71 GB MIG:
#  a) tool bench (40 cases, native template): did it get the call format back? (GRPO 2: 27/40)
#  b) the same 120 test problems with tools: does it beat both parents? (base+tools 51,
#     GRPO 2 54, either of the two 77)
#  c) phase 1 test without tools (300, 2048 tokens): does it keep its reasoning? (GRPO 2: 47.3 %)
cd ~/clusters/dgx/dgm-arca-fase2
while ps -eo args | grep -v grep | grep -qE "train_sft_tools.jsonl"; do sleep 30; done
set -e
source smoke/dgx_env.sh
export PYTHONUNBUFFERED=1
D=reports/fase2/sft_tools
A=rlm/weights/grpo2_tools_lora
echo "=== Datos ($(date +%H:%M))"
uv run python -m tool_use.build_sft_data --tools $D/tools_shard*.json \
    --reasoning $D/grpo2_traces.json --out rlm/data/sft_tools.jsonl
echo "=== SFT desde grpo2_lora ($(date +%H:%M))"
uv run python -m tool_use.train_sft_tools --data rlm/data/sft_tools.jsonl \
    --init-adapter rlm/weights/grpo2_lora --output $A
set +e
echo "=== Evaluaciones en paralelo ($(date +%H:%M))"
uv run python -m tool_use.evaluate --adapter $A \
    --out reports/fase2/phase2_bench_grpo2_tools_v15.json > logs/sft_tools_eval_bench.log 2>&1 &
uv run python -m tool_use.phase1_compare --variants domain --per-family 20 --adapter $A \
    --out reports/fase2/phase2_vs_phase1_grpo2_tools.json > logs/sft_tools_eval_compare.log 2>&1 &
uv run python -m rlm.evaluate --data rlm/data/test.jsonl --model Qwen/Qwen3-1.7B \
    --adapters grpo2_tools=$A --max-new-tokens 2048 --batch-size 16 \
    --out reports/fase1/eval_grpo2_tools_2048.json > logs/sft_tools_eval_phase1.log 2>&1 &
wait
echo "=== TODO TERMINADO ($(date +%H:%M))"
