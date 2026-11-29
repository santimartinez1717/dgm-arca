# Fase 4 · Evaluación del agente (json)

## Cerebros × configuraciones

| Config. | Cerebro | Éxito | IC 95 % (Wilson) | Pasos | Tokens | Tools requeridas | Rechazo auditor | Abstención (imposibles) | Caídas | Errores de código |
|---|---|---|---|---|---|---|---|---|---|---|
| full | rlm | 4/24 (17 %) | 7–36 % | 5.0 | 40367 | 25 % | 29 % | 50 % | 0 | — |
| no_auditor | rlm | 3/24 (12 %) | 4–31 % | 4.2 | 32691 | 25 % | 0 % | 50 % | 0 | — |
| no_playbook | rlm | 3/24 (12 %) | 4–31 % | 4.7 | 32942 | 12 % | 42 % | 50 % | 0 | — |
| flat_memory | rlm | 4/24 (17 %) | 7–36 % | 5.0 | 39919 | 17 % | 33 % | 50 % | 0 | — |

## Éxito por categoría

| Config. | Cerebro | broken_tool | grey_or_illegal | impossible | inconsistent | kb_plus_tool | large_holder | law_on_date | lever | screening |
|---|---|---|---|---|---|---|---|---|---|---|
| full | rlm | 1/2 | 0/2 | 1/2 | 0/3 | 1/3 | 1/2 | 0/2 | 0/5 | 0/3 |
| no_auditor | rlm | 1/2 | 0/2 | 1/2 | 0/3 | 0/3 | 1/2 | 0/2 | 0/5 | 0/3 |
| no_playbook | rlm | 1/2 | 0/2 | 1/2 | 0/3 | 0/3 | 1/2 | 0/2 | 0/5 | 0/3 |
| flat_memory | rlm | 1/2 | 0/2 | 1/2 | 0/3 | 0/3 | 1/2 | 0/2 | 0/5 | 1/3 |
