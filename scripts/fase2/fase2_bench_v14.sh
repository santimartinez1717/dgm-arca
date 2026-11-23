# Bench v14: does an explicit tool-call format in the system prompt (prompt style "course", as
# the phase 4 ReAct prompt does) bring back the calls the GRPO 2 adapter lost with the native
# template (v9: 27/40 selection)? Base model with the same prompt for comparison. Code da42ac2+.
# On the 71 GB MIG the two runs (~5 GB each) go in parallel, next to other phases' jobs.
cd ~/clusters/dgx/dgm-arca-fase2
source smoke/dgx_env.sh
export PYTHONUNBUFFERED=1
echo "=== Bancos en paralelo, prompt course, $(git log --oneline -1 | cut -c1-7) ($(date +%H:%M))"
uv run python -m tool_use.evaluate --adapter rlm/weights/grpo2_lora --prompt-style course \
    --out reports/fase2/phase2_bench_grpo2_course_v14.json > logs/fase2_bench_v14_grpo2.log 2>&1 &
uv run python -m tool_use.evaluate --prompt-style course \
    --out reports/fase2/phase2_bench_base_course_v14.json > logs/fase2_bench_v14_base.log 2>&1 &
wait
grep -h tool_selection_accuracy logs/fase2_bench_v14_grpo2.log logs/fase2_bench_v14_base.log
echo "=== TODO TERMINADO ($(date +%H:%M))"
