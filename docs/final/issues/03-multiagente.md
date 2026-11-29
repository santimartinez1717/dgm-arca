# Final · F3 Multiagente ligero: planificador, ejecutores y verificador

**Responsable:** Santi · **Hito:** H1 (21:30) · **Depende de:** F2

## Contexto
Comparar agente único frente a reparto de roles, en el mismo banco y con las mismas métricas.

## Qué hay que hacer
- [ ] `agent/multi_agent.py`, reutilizando `ReActAgent`, `case_file.py` y `auditor.py`:
  1. **Planificador** (`big`, sin tools): subtareas en JSON.
  2. **Ejecutores** (ReAct, cerebro `big` o `rlm`): una subtarea cada uno, mismo expediente.
  3. **Sintetizador** (`big`): respuesta solo con cifras del expediente.
  4. **Verificador**: el auditor determinista; si rechaza, vuelve al sintetizador (≤ 2).
- [ ] Config `multi` en `agent/evaluate.py`.
- [ ] Test con cerebros guionizados.
- [ ] Lanzar `--configs multi --brains big`; si da tiempo, ejecutor `rlm` (27B piensa, 1,7B ejecuta).

## Hecho cuando
Fila `multi` en la tabla de resultados, con tokens y latencia sumados de todos los roles.
