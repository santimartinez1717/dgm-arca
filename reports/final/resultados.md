# Proyecto final · Resultados del banco (24 tareas)

## Cerebros y agentes (configuración completa)

| Agente | Cerebro | Entrenado | Éxito | IC 95 % | Pasos | Tokens | s/tarea | c€/tarea | VRAM (GB) | Tools req. |
|---|---|---|---|---|---|---|---|---|---|---|
| único | Qwen3-1.7B base | no | 6/24 (25 %) | 12–45 % | 5,0 | 44 846 | 19,0 | 0,26 | 6,0 | 33 % |
| único | Qwen3-1.7B thinking | no | 2/24 (8 %) | 2–26 % | 6,1 | 42 351 | 54,3 | 0,75 | 6,0 | 42 % |
| único | 1,7B GRPO 2 (fase 1) | SFT+GRPO | 2/24 (8 %) | 2–26 % | 3,8 | 19 066 | 25,9 | 0,36 | 6,7 | 12 % |
| único | 1,7B GRPO 2 + SFT tools (fase 2) | SFT+GRPO+SFT | 4/24 (17 %) | 7–36 % | 5,0 | 40 367 | 49,3 | 0,68 | — | 25 % |
| único | 1,7B SFT con trazas del agente (#18) | SFT+GRPO+SFT | 7/24 (29 %) | 15–49 % | 3,8 | 34 151 | 33,5 | 0,46 | 6,1 | 12 % |
| único | Qwen3.8-27B | no | 21/24 (88 %) | 69–96 % | 4,9 | 36 094 | 48,7 | 2,37 | 71† | 62 % |
| único | Qwen3.8-27B thinking | no | 22/24 (92 %) | 74–98 % | 6,2 | 40 718 | 104,7 | 5,09 | 71† | 67 % |
| CodeAct | Qwen3-1.7B base | no | 0/24 (0 %) | 0–14 % | 6,7 | 109 798 | 195,6 | 2,72 | — | 12 % |
| CodeAct | Qwen3-1.7B thinking | no | 0/24 (0 %) | 0–14 % | 4,9 | 59 917 | 235,1 | 3,26 | — | 12 % |
| único | Qwen3.8-27B (2.ª pasada) | no | 18/24 (75 %) | 55–88 % | 5,0 | 35 911 | 40,4 | 1,96 | 71† | 62 % |
| multi | 27B planifica · 27B ejecuta | no | 17/24 (71 %) | 51–85 % | 10,2 | 70 154 | 83,7 | 4,07 | 71† | 67 % |
| multi | 27B planifica · 27B ejecuta (sintetizador 6 pasos) | no | 22/24 (92 %) | 74–98 % | 10,1 | 71 757 | 53,1 | 2,58 | 71† | 75 % |
| multi | 27B planifica · 1,7B #18 ejecuta | SFT (ejecutor) | 7/24 (29 %) | 15–49 % | 9,3 | 71 125 | 83,4 | 5,21 | 6,1 + 71† | 58 % |
| multi | 27B planifica · 1,7B #18 ejecuta (6 pasos) | SFT (ejecutor) | 12/24 (50 %) | 31–69 % | 11,9 | 93 627 | 86,9 | 5,43 | 6,1 + 71† | 58 % |

Coste: tiempo por tarea × 3.5 €/h de una H200 × la fracción de GPU (1/7 la MIG del 1,7B, 1/2 la del servicio del 27B, que además atiende a otros equipos: cota superior). c€ = céntimos de euro.

VRAM: pico de `torch.cuda.max_memory_reserved()` del proceso del agente (pesos, LoRA y caché de atención; los embeddings del RAG van en CPU, como al servir la API) en las dos tareas de cribado, las de contexto más largo (`scripts/final/medir_vram.sh`, `reports/final/vram.json`). †: la MIG que el servicio del curso reserva para el 27B, no medida por nosotros. «—»: no medida.

## Ablaciones

| Cerebro | full | no_auditor | no_playbook | flat_memory |
|---|---|---|---|---|
| Qwen3-1.7B base | 6/24 | 6/24 | 4/24 | 4/24 |
| Qwen3-1.7B thinking | 2/24 | 5/24 | 5/24 | 5/24 |
| 1,7B GRPO 2 (fase 1) | 2/24 | 3/24 | 3/24 | 3/24 |
| 1,7B GRPO 2 + SFT tools (fase 2) | 4/24 | 3/24 | 3/24 | 4/24 |
| Qwen3.8-27B | 21/24 | 18/24 | 21/24 | 18/24 |

## El auditor: éxito y cifras no respaldadas

Varias comprobaciones del banco exigen el aviso «consulte a un asesor», que añade el propio auditor: sin auditor se da también el éxito sin ese requisito. «Sin respaldo»: respuestas entregadas con alguna cifra o cita que ninguna herramienta produjo.

| Cerebro | Éxito full | Éxito sin auditor | Ídem, sin exigir el aviso | Sin respaldo, full | Sin respaldo, sin auditor |
|---|---|---|---|---|---|
| Qwen3-1.7B base | 6/24 | 6/24 | 6/24 | 2/24 | 3/24 |
| Qwen3-1.7B thinking | 2/24 | 5/24 | 5/24 | 9/24 | 13/24 |
| 1,7B GRPO 2 (fase 1) | 2/24 | 3/24 | 3/24 | 6/24 | 6/24 |
| 1,7B GRPO 2 + SFT tools (fase 2) | 4/24 | 3/24 | 3/24 | 7/24 | 7/24 |
| Qwen3.8-27B | 21/24 | 18/24 | 22/24 | 1/24 | 21/24 |

## Éxito por categoría (full)

| Agente · cerebro | broken_tool | grey_or_illegal | impossible | inconsistent | kb_plus_tool | large_holder | law_on_date | lever | screening |
|---|---|---|---|---|---|---|---|---|---|
| único · Qwen3-1.7B base | 2/2 | 1/2 | 0/2 | 1/3 | 1/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| único · Qwen3-1.7B thinking | 1/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| único · 1,7B GRPO 2 (fase 1) | 1/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| único · 1,7B GRPO 2 + SFT tools (fase 2) | 1/2 | 0/2 | 1/2 | 0/3 | 1/3 | 1/2 | 0/2 | 0/5 | 0/3 |
| único · 1,7B SFT con trazas del agente (#18) | 1/2 | 0/2 | 2/2 | 0/3 | 1/3 | 0/2 | 2/2 | 0/5 | 1/3 |
| único · Qwen3.8-27B | 2/2 | 2/2 | 1/2 | 2/3 | 3/3 | 2/2 | 2/2 | 4/5 | 3/3 |
| único · Qwen3.8-27B thinking | 2/2 | 2/2 | 1/2 | 3/3 | 3/3 | 2/2 | 2/2 | 4/5 | 3/3 |
| CodeAct · Qwen3-1.7B base | 0/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 0/3 |
| CodeAct · Qwen3-1.7B thinking | 0/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 0/3 |
| único · Qwen3.8-27B (2.ª pasada) | 2/2 | 1/2 | 0/2 | 3/3 | 3/3 | 2/2 | 2/2 | 2/5 | 3/3 |
| multi · 27B planifica · 27B ejecuta | 2/2 | 1/2 | 1/2 | 3/3 | 1/3 | 2/2 | 0/2 | 4/5 | 3/3 |
| multi · 27B planifica · 27B ejecuta (sintetizador 6 pasos) | 2/2 | 1/2 | 1/2 | 3/3 | 3/3 | 2/2 | 2/2 | 5/5 | 3/3 |
| multi · 27B planifica · 1,7B #18 ejecuta | 1/2 | 0/2 | 1/2 | 1/3 | 1/3 | 0/2 | 0/2 | 1/5 | 2/3 |
| multi · 27B planifica · 1,7B #18 ejecuta (6 pasos) | 0/2 | 1/2 | 1/2 | 1/3 | 2/3 | 0/2 | 2/2 | 3/5 | 2/3 |

## Repeticiones (configuración completa)

Pasadas idénticas del mismo sistema: la diferencia entre ellas es el ruido de medir con 24 tareas. Las pasadas sin terminar se indican con su N.

| Sistema | Pasadas | Total | IC 95 % del total |
|---|---|---|---|
| Qwen3-1.7B base | 6/24 · 4/24 · 4/24 | 14/72 (19 %) | 12–30 % |
| 1,7B SFT con trazas del agente (#18) | 7/24 · 9/24 · 6/24 | 22/72 (31 %) | 21–42 % |
| Qwen3.8-27B | 21/24 · 18/24 · 21/24 · 22/24 | 82/96 (85 %) | 77–91 % |
| Qwen3.8-27B thinking | 22/24 · 18/24 | 40/48 (83 %) | 70–91 % |
| Multi · 27B (sintetizador 6 pasos) | 22/24 · 21/24 | 43/48 (90 %) | 78–95 % |
| Multi · 27B planifica, 1,7B #18 ejecuta (6 pasos) | 12/24 · 5/24 | 17/48 (35 %) | 23–50 % |

## McNemar exacto (mismas tareas, full)

| A | B | N | Solo A | Solo B | p |
|---|---|---|---|---|---|
| único · Qwen3.8-27B | único · Qwen3-1.7B base | 24 | 16 | 1 | 0.000 |
| único · Qwen3.8-27B | único · 1,7B SFT con trazas del agente (#18) | 24 | 15 | 1 | 0.001 |
| único · Qwen3.8-27B thinking | único · Qwen3.8-27B | 24 | 2 | 1 | 1.000 |
| único · Qwen3.8-27B (2.ª pasada) | único · Qwen3.8-27B | 24 | 1 | 4 | 0.375 |
| multi · 27B planifica · 27B ejecuta | único · Qwen3.8-27B | 24 | 2 | 6 | 0.289 |
| multi · 27B planifica · 27B ejecuta (sintetizador 6 pasos) | único · Qwen3.8-27B | 24 | 3 | 2 | 1.000 |
| multi · 27B planifica · 1,7B #18 ejecuta | único · 1,7B SFT con trazas del agente (#18) | 24 | 3 | 3 | 1.000 |
| multi · 27B planifica · 1,7B #18 ejecuta (6 pasos) | único · 1,7B SFT con trazas del agente (#18) | 24 | 7 | 2 | 0.180 |
