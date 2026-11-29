# Tool-use SFT, step 1: data. On 600 TRAIN problems of phase 1 (100 per family, never test):
#  - tool trajectories of the base model with the domain tools (as served by /tools), 3 shards
#    in parallel, whole conversations saved;
#  - GRPO 2 reasoning traces (phase 1 prompt), started when bench v14 has finished.
# tool_use/build_sft_data.py keeps, for each problem, a verified-correct solution of either.
cd ~/clusters/dgx/dgm-arca-fase2
source smoke/dgx_env.sh
export PYTHONUNBUFFERED=1
D=reports/fase2/sft_tools
echo "=== Trayectorias con herramientas, 3 trozos ($(date +%H:%M))"
for k in 0 1 2; do
    skip=$((k * 34)); n=$([ $k = 0 ] && echo 34 || echo 33)
    uv run python -m tool_use.phase1_compare --data rlm/data/train_sft_tools.jsonl \
        --variants domain --per-family $n --skip-per-family $skip --save-messages --resume \
        --out $D/tools_shard$k.json > logs/sft_tools_shard$k.log 2>&1 &
done
while pgrep -f "bash scripts/fase2/fase2_bench_v14.sh" >/dev/null; do sleep 30; done
echo "=== Trazas del GRPO 2 ($(date +%H:%M))"
uv run python -m rlm.evaluate --data rlm/data/train_sft_tools.jsonl --model Qwen/Qwen3-1.7B \
    --adapters grpo2=rlm/weights/grpo2_lora --max-new-tokens 2048 --batch-size 16 \
    --out $D/grpo2_traces.json > logs/sft_tools_grpo2.log 2>&1
wait
echo "=== TODO TERMINADO ($(date +%H:%M))"
