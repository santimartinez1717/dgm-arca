#!/usr/bin/env bash
# Fase 3, extras en la GPU, en este orden:
#   1. juez de fidelidad (Qwen3-4B): primero las respuestas con juicio a mano, luego el resto
#   2. opción 2 (memoria de casos), prueba corta con 24 problemas
#   3. ajuste de Qwen3-Embedding: 1.500 pares, entrenamiento y evaluación
#   4. opción 2 con los 300 problemas del test (2-3 h)
# Uso, desde la raíz del repositorio:
#   source smoke/dgx_env.sh
#   PYTHONUNBUFFERED=1 nohup bash scripts/fase3/rag_extras.sh > logs/fase3_extras.log 2>&1 &
set -euo pipefail

echo "== judge $(date +%H:%M)"
uv run python -m rag.eval_judge temporal_fecha_think temporal_hoy_think base base_think rlm_think

echo "== case memory smoke $(date +%H:%M)"
uv run python -m rag.eval_case_memory --limit 24 --out reports/fase3/phase3_case_memory_smoke.json

echo "== finetune embeddings $(date +%H:%M)"
uv run python -m rag.finetune_embed --pairs 1500
uv run python -m rag.finetune_embed --eval

echo "== case memory full $(date +%H:%M)"
uv run python -m rag.eval_case_memory

echo "== done $(date +%H:%M)"
