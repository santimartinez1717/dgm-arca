# Final · F2 Cerebro `big`: Qwen3.8-27B-FP8 por el servicio central

**Responsable:** Santi · **Hito:** H1 (21:30) · **Depende de:** F0

## Contexto
El enunciado pide evaluar eficacia **y coste**. La pregunta: ¿compensa entrenar un 1,7B (SFT +
GRPO) o basta un 27B sin entrenar? El 27B corre fuera de nuestra GPU: va en paralelo a F1.

## Qué hay que hacer
- [ ] `EndpointBrain` en `agent/react_agent.py` con el protocolo `Brain`
  (`generate(messages, tools) -> (text, prompt_tokens, completion_tokens)`), cliente OpenAI-compatible.
- [ ] Las `tool_calls` de la respuesta se convierten al texto `<tool_call>…</tool_call>`: el parser no cambia.
- [ ] `brains_from_env()` lo registra como `big` si existe `UMBRAL_BIG_URL`.
- [ ] Latencia por llamada en las filas de `agent.evaluate`.
- [ ] Test con servidor simulado.
- [ ] Smoke `--limit 2`, luego `--brains big --configs full no_auditor no_playbook flat_memory` (96).

## Hecho cuando
`reports/final/eval_big.{json,md}` y entrada en EXPERIMENTS.md.
