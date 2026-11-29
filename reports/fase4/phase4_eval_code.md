# Fase 4 · Evaluación del agente (code)

## Cerebros × configuraciones

| Config. | Cerebro | Éxito | IC 95 % (Wilson) | Pasos | Tokens | Tools requeridas | Rechazo auditor | Abstención (imposibles) | Caídas | Errores de código |
|---|---|---|---|---|---|---|---|---|---|---|
| full | base | 0/24 (0 %) | 0–14 % | 6.7 | 109798 | 12 % | — | 50 % | 0 | 4.8 |
| full | thinking | 0/24 (0 %) | 0–14 % | 4.9 | 59917 | 12 % | — | 100 % | 0 | 3.7 |

## Éxito por categoría

| Config. | Cerebro | broken_tool | grey_or_illegal | impossible | inconsistent | kb_plus_tool | large_holder | law_on_date | lever | screening |
|---|---|---|---|---|---|---|---|---|---|---|
| full | base | 0/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 0/3 |
| full | thinking | 0/2 | 0/2 | 0/2 | 0/3 | 0/3 | 0/2 | 0/2 | 0/5 | 0/3 |

## McNemar entre cerebros (exacto, pares discordantes)

| Config. | A | B | Solo A | Solo B | p |
|---|---|---|---|---|---|
| full | base | thinking | 0 | 0 | 1.000 |
