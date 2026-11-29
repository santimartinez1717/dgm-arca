#!/usr/bin/env bash
# Fase 3, puntos 3 y 4 sobre el corpus ampliado (58 documentos), un proceso de GPU cada vez:
#   1. glosario lego → legal en la recuperación                         (~5 min)
#   2. preguntas con fecha, con y sin fechar AEAT/resoluciones/PDF       (~2 × 25 min)
#   3. opción 2 (memoria de problemas resueltos): prueba con 24 y test   (~3 h, ≤20 GB)
# Uso, desde la raíz del repositorio y cuando acabe lo anterior en la GPU:
#   source smoke/dgx_env.sh
#   PYTHONUNBUFFERED=1 nohup bash scripts/fase3/puntos_3_y_4.sh [PID que esperar] \
#       > logs/fase3_puntos_3_y_4.log 2>&1 &
set -euo pipefail
if [ -n "${1:-}" ]; then
    echo "waiting for PID $1 $(date +%H:%M)"
    while kill -0 "$1" 2>/dev/null; do sleep 30; done
fi

echo "== glossary $(date +%H:%M)"
uv run python -m rag.eval_glossary

export ARCA_RAG_THINKING=1 ARCA_RAG_MAX_NEW_TOKENS=1536
echo "== dated, documents dated $(date +%H:%M)"
uv run python -m rag.eval_generation --name temporal_fecha_think_docs_fechados \
    --gold rag/gold/temporal.jsonl --unanswerable ""
echo "== dated, documents always visible $(date +%H:%M)"
ARCA_RAG_DATE_STATIC_DOCS=0 uv run python -m rag.eval_generation \
    --name temporal_fecha_think_docs_sin_fechar --gold rag/gold/temporal.jsonl --unanswerable ""
unset ARCA_RAG_THINKING ARCA_RAG_MAX_NEW_TOKENS

echo "== option 2, smoke $(date +%H:%M)"
uv run python -m rag.eval_case_memory --limit 24 --batch-size 8 \
    --out reports/fase3/phase3_case_memory_smoke.json
echo "== option 2, full test $(date +%H:%M)"
uv run python -m rag.eval_case_memory --batch-size 8

echo "== done $(date +%H:%M)"
