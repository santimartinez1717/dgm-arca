# Fase 4 · Evaluación del agente (json)

## Cerebros × configuraciones

| Config. | Cerebro | Éxito | IC 95 % (Wilson) | Pasos | Tokens | Tools requeridas | Rechazo auditor | Abstención (imposibles) | Caídas | Errores de código |
|---|---|---|---|---|---|---|---|---|---|---|
| full | base | 6/24 (25 %) | 12–45 % | 5.0 | 44846 | 33 % | 8 % | 0 % | 0 | — |
| full | rlm | 2/24 (8 %) | 2–26 % | 3.8 | 19066 | 12 % | 38 % | 0 % | 0 | — |
| full | thinking | 2/24 (8 %) | 2–26 % | 6.1 | 42351 | 42 % | 50 % | 50 % | 0 | — |
| no_auditor | base | 6/24 (25 %) | 12–45 % | 5.2 | 47868 | 25 % | 0 % | 0 % | 0 | — |
| no_auditor | rlm | 3/24 (12 %) | 4–31 % | 3.0 | 13384 | 17 % | 0 % | 100 % | 0 | — |
| no_auditor | thinking | 5/24 (21 %) | 9–40 % | 4.9 | 33264 | 54 % | 0 % | 100 % | 0 | — |
| no_playbook | base | 4/24 (17 %) | 7–36 % | 5.8 | 50528 | 17 % | 25 % | 0 % | 0 | — |
| no_playbook | rlm | 3/24 (12 %) | 4–31 % | 3.2 | 18818 | 8 % | 29 % | 100 % | 0 | — |
| no_playbook | thinking | 5/24 (21 %) | 9–40 % | 5.5 | 40107 | 29 % | 46 % | 50 % | 0 | — |
| flat_memory | base | 4/24 (17 %) | 7–36 % | 6.0 | 50334 | 25 % | 8 % | 0 % | 0 | — |
| flat_memory | rlm | 3/24 (12 %) | 4–31 % | 4.0 | 20228 | 17 % | 25 % | 0 % | 0 | — |
| flat_memory | thinking | 5/24 (21 %) | 9–40 % | 6.1 | 41616 | 46 % | 50 % | 50 % | 0 | — |

## Éxito por categoría

| Config. | Cerebro | broken_tool | grey_or_illegal | impossible | inconsistent | kb_plus_tool | large_holder | law_on_date | lever | screening |
|---|---|---|---|---|---|---|---|---|---|---|
| full | base | 2/2 | 1/2 | 0/2 | 1/3 | 1/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| full | rlm | 1/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| full | thinking | 1/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| no_auditor | base | 2/2 | 0/2 | 0/2 | 1/3 | 1/3 | 0/2 | 1/2 | 0/5 | 1/3 |
| no_auditor | rlm | 0/2 | 0/2 | 2/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| no_auditor | thinking | 1/2 | 0/2 | 2/2 | 1/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| no_playbook | base | 1/2 | 0/2 | 0/2 | 1/3 | 0/3 | 0/2 | 1/2 | 0/5 | 1/3 |
| no_playbook | rlm | 0/2 | 0/2 | 2/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 1/3 |
| no_playbook | thinking | 1/2 | 0/2 | 1/2 | 1/3 | 0/3 | 1/2 | 0/2 | 0/5 | 1/3 |
| flat_memory | base | 1/2 | 0/2 | 0/2 | 0/3 | 1/3 | 0/2 | 1/2 | 0/5 | 1/3 |
| flat_memory | rlm | 0/2 | 0/2 | 0/2 | 0/3 | 1/3 | 1/2 | 0/2 | 0/5 | 1/3 |
| flat_memory | thinking | 1/2 | 0/2 | 1/2 | 1/3 | 1/3 | 1/2 | 0/2 | 0/5 | 0/3 |

## McNemar entre cerebros (exacto, pares discordantes)

| Config. | A | B | Solo A | Solo B | p |
|---|---|---|---|---|---|
| full | base | rlm | 4 | 0 | 0.125 |
| full | base | thinking | 4 | 0 | 0.125 |
| full | rlm | thinking | 0 | 0 | 1.000 |
| no_auditor | base | rlm | 5 | 2 | 0.453 |
| no_auditor | base | thinking | 3 | 2 | 1.000 |
| no_auditor | rlm | thinking | 0 | 2 | 0.500 |
| no_playbook | base | rlm | 3 | 2 | 1.000 |
| no_playbook | base | thinking | 1 | 2 | 1.000 |
| no_playbook | rlm | thinking | 1 | 3 | 0.625 |
| flat_memory | base | rlm | 3 | 2 | 1.000 |
| flat_memory | base | thinking | 2 | 3 | 1.000 |
| flat_memory | rlm | thinking | 2 | 4 | 0.688 |
