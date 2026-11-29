# Final · F1 Evaluación local del agente: base, rlm y thinking, más ablaciones

**Responsable:** Bernardo · **Hito:** lanzar en H0, resultados antes de las 22:00 · **Depende de:** nada

## Contexto
`agent/evaluate.py` está hecho pero nunca se ha ejecutado entero: todas las cifras de
`docs/fase4/informe_fase4.md` están ⟦pendiente⟧. Es lo que más tarda: lanzarlo primero.

## Qué hay que hacer
- [ ] Skill `lanzar-dgx`; línea en `GPU_USAGE.md`; comprobar `pgrep -af "python -m (rlm|tool_use|rag|agent)|arca-api"`.
- [ ] `agent.evaluate --brains base rlm thinking --configs full` (72 ejecuciones).
- [ ] Detrás: `--brains base --configs no_auditor no_playbook flat_memory` (72).
- [ ] Si se corta, relanzar: es reanudable.
- [ ] Salida en `reports/final/eval_local.{json,md}` + entrada en EXPERIMENTS.md (`registrar-experimento`).

## Hecho cuando
Tabla cerebro × configuración con éxito (IC Wilson), pasos, tokens y McNemar. Lo que no acabe a
las 22:00 se informa con su N real.
