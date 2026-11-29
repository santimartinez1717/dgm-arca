# Plan · Proyecto final MGP: Umbral, de la fase 4 al agente final

## Contexto

Enunciado (`docs/enunciado_proyecto_final.pdf`): diseñar, implementar y evaluar un agente
(eficacia **y coste**). Se valora más el análisis que el rendimiento: alternativas, trade-offs,
ablaciones, métricas adecuadas y una sección de escalabilidad/limitaciones.

- **Hoy 29/11 (antes de 23:59, Moodle):** repositorio, landing page e informe técnico de 3 páginas.
- **1-2/12:** presentación de ~20 min con diapositivas, enseñando la landing.
- Ahora: 18:50. La sesión DGX muere el 01/12 a las 05:51.

Punto de partida: la fase 4 está construida (bucle ReAct, expediente, auditor, playbook de
palancas, banco de 24 tareas, `agent/evaluate.py`, `agent/code_agent.py`, UI) pero **la
evaluación no se ha ejecutado**: `docs/fase4/informe_fase4.md` tiene todas las cifras ⟦pendiente⟧.
Issues abiertas: #16 (CodeAgent), #17 (UI + GIF), #19 (informe/README/diagrama).

**El cambio respecto a dgm-arca (decidido):**
1. **Cuarto cerebro: Qwen3.8-27B-FP8 del servicio central**, sin entrenar, frente al
   Qwen3-1.7B entrenado (SFT + GRPO). Es la comparación eficacia/coste que pide el enunciado.
2. **Multiagente ligero:** el 27B planifica y sintetiza, el agente ReAct ejecuta con las tools,
   y el auditor determinista verifica. Se compara contra el agente único en el mismo banco.

Tesis de la presentación: *«el modelo decide qué mirar, el motor pone los números, el auditor
no deja pasar ninguno inventado»*, y la pregunta medida: ¿compensa entrenar un 1,7B o basta un
27B sin entrenar? ¿Y repartir el trabajo entre agentes?

## Reparto

- **Santi (S):** cerebro 27B, multiagente, informe.
- **Bernardo (B):** evaluación local (base, rlm, thinking), ablaciones, trazas, repo.
- **Kike (K):** landing page (GitHub Pages) y diapositivas.
- **Los tres:** speech.

Issues en GitHub con la etiqueta `final`, formato de `docs/fase4/issues/` (Responsable · Hito ·
Depende de · Contexto · Qué hay que hacer · Hecho cuando). Las issues #16, #17 y #19 se cierran
remitiendo a las nuevas.

## Hitos de hoy (horas orientativas)

| Hora | Hito |
|---|---|
| 19:00-19:30 | H0: issues creadas, docs sueltos commiteados, endpoint 27B probado, eval local **lanzada** |
| 19:30-21:30 | H1: cerebro 27B y multiagente implementados y lanzados en paralelo (no usan nuestra GPU) |
| **22:00** | **Congelación de cifras.** Lo que no haya terminado se informa como parcial, con su N |
| 22:00-23:15 | H2: informe, README, landing con las cifras finales |
| 23:30 | H3: PDF del informe + enlace del repo y de la landing subidos a Moodle |
| 30/11 | H4: diapositivas, speech, ensayo cronometrado |

## Issues

### F0 · (S) Arranque — 15 min
- Commit de lo que hay sin commitear (`docs/fase1/*.md`, `docs/estructura.md`, `docs/preguntas_prueba.md`).
- Rama `final` desde `main`. Carpetas: `docs/final/`, `scripts/final/`, `reports/final/`, `site/`.
- Conseguir **URL, nombre del modelo y clave** del servicio central (documento guía del
  profesor). Probar con un `curl` a `/v1/chat/completions`. **Plan B si no responde en 30 min:**
  Qwen3-8B local en la MIG de 71 GB (~16 GB, dentro del presupuesto de 25 GB) como «cerebro grande».

### F1 · (B) Evaluación local de la fase 4 — lanzar ya
Con la skill `lanzar-dgx`, registrar en `GPU_USAGE.md`:
- `agent.evaluate --brains base rlm thinking --configs full` (72 ejecuciones).
- Detrás, en el mismo proceso: `--brains base --configs no_auditor no_playbook flat_memory` (72).
- Es reanudable (`agent/evaluate.py` relee filas ya hechas): si se corta, se relanza.
- **Hecho cuando:** `reports/final/eval_local.{json,md}` y entrada en EXPERIMENTS.md
  (skill `registrar-experimento`).

### F2 · (S) Cerebro `big`: Qwen3.8-27B por el servicio central
- `agent/react_agent.py`: clase `EndpointBrain` con el mismo protocolo `Brain`
  (`generate(messages, tools) -> (text, prompt_tokens, completion_tokens)`), cliente
  OpenAI-compatible (`httpx`, sin dependencia nueva si ya está). Convierte las `tool_calls` de
  la respuesta al texto `<tool_call>…</tool_call>` que ya parsea el bucle, para no tocar el parser.
- Registrarlo en `brains_from_env()` como `big` si existe `UMBRAL_BIG_URL`; si no, no aparece.
- Medir **latencia por llamada** además de tokens (el `_Run` ya cuenta tokens).
- Test en `tests/` con un servidor simulado (respuesta con `tool_calls` → texto parseable).
- Lanzar `agent.evaluate --brains big --configs full no_auditor no_playbook flat_memory`
  (96 ejecuciones, CPU: corre en paralelo a F1).

### F3 · (S) Multiagente ligero: planificador → ejecutor → verificador
- `agent/multi_agent.py`, reutilizando `ReActAgent`, `case_file.py` y `auditor.py`:
  1. **Planificador** (`big`): descompone la tarea en subtareas JSON (p. ej. «cribar el CSV»,
     «palancas de P3», «buscar el tope legal»). Sin tools.
  2. **Ejecutores** (ReAct con cerebro `rlm` o `big`): una subtarea cada uno, **mismo expediente**.
  3. **Sintetizador** (`big`): redacta la respuesta solo con las cifras del expediente.
  4. **Verificador**: el auditor determinista existente; rechazo → vuelve al sintetizador (≤ 2).
- Config `multi` en `agent/evaluate.py` para medirlo en el mismo banco, con las mismas métricas.
- Lanzar `--configs multi --brains big` y, si da tiempo, `multi` con ejecutor `rlm`
  (27B piensa, 1,7B entrenado ejecuta: la combinación más barata).
- Test con cerebros guionizados (como los tests actuales del bucle).

### F4 · (B) Coste y trazas
- Tabla de coste por cerebro: tokens medios, latencia media, VRAM (`torch.cuda.max_memory_reserved`,
  1,7B ≈ 5 GB frente a 71 GB de MIG del 27B), y **€ por tarea estimado** con el precio de
  GPU-hora de la fracción de MIG (suposición explícita en el informe).
- Gráfico éxito vs coste (frontera de Pareto) por cerebro y configuración: `reports/final/pareto.png`.
- Las cinco trazas que guarda `agent.evaluate` + la de `lever-01` real: dos buenas y dos malas,
  comentadas en `docs/final/trazas.md` (sustituye la 6.6 pendiente).
- #16 CodeAgent: solo si sobra tiempo tras las 22:00 → si no, «trabajo futuro» en el informe.

### F5 · (B) Repo entregable
- `README.md` de entrada: problema, arquitectura (diagrama mermaid de `docs/fase4/arquitectura.md`
  ampliado con `big` y multiagente), cómo ejecutar, resultados, enlace a landing e informe.
- `uv run ruff check`, `ruff format`, `pytest -q` en verde. Cerrar #16, #17, #19.
- Merge de `final` en `main` y **push desde la terminal del usuario** (Claude no tiene credenciales).

### F6 · (K) Landing page en GitHub Pages
- `site/index.html` estático (sin build), desplegado con `.github/workflows/pages.yml`
  (`actions/upload-pages-artifact` con `site/`) — activar Pages en Settings → Source: Actions.
- Secciones obligatorias: **problema** (los tres errores caros del inversor, de `docs/propuesta.md`),
  **arquitectura** (diagrama de las cuatro fases + multiagente), **ejemplos** (traza de `lever-01`
  como tarjetas pensamiento/acción/observación; GIF de `agent/ui.py` si existe), **resultados**
  (tabla por cerebro, Pareto, ablaciones, curva base 3,3 % → GRPO 2 47,3 % de la fase 1).
- Estructura y textos ya a las 21:00 con cifras de relleno; las cifras reales entran a las 22:30.

### F7 · (S, con B) Informe técnico de 3 páginas
`docs/final/informe.md` → PDF (pandoc o LaTeX, lo que haya en la DGX). Secciones del enunciado:
1. Definición del problema (½ pág): usuario, tres errores caros, por qué un agente.
2. Diseño y decisiones (¾ pág): motor como fuente de verdad; fases 1-3 en un párrafo; bucle,
   expediente, auditor, playbook; multiagente; alternativas descartadas (RAG que descubre
   palancas, CodeAct, calcular con el LLM) con el dato que las descartó.
3. Experimentos y métricas (¾ pág): banco de 24 tareas con `check` automático, éxito con IC de
   Wilson, McNemar, pasos, tokens, latencia, coste.
4. Resultados y análisis (¾ pág): cerebros, ablaciones, single vs multi, fallos.
5. Escalabilidad y limitaciones (¼ pág): servir con vLLM y batching, cola de tareas, caché
   del expediente, actualización del corpus legal, más CCAA; limitaciones: banco pequeño,
   `irpf_rental` 2/50, dependencia del playbook curado, sin datos de anuncios reales.
Reutiliza `docs/fase4/informe_fase4.md`, `docs/fase1/resultados.md`, `docs/fase4/diseno.md`.

### F8 · (K) Diapositivas — 30/11
~16 diapositivas para 20 min, mismo orden que el speech. Tablas y gráficos de `reports/final/`.
Una diapositiva de demo que abre la landing.

### F9 · (S, borrador Claude) Speech repartido — 30/11
`docs/final/speech.md`, texto por persona, ~6-7 min cada uno:

| Bloque | Quién | Min | Contenido |
|---|---|---|---|
| 1 · Problema y visión | **Santi** | 0-6 | El inversor y sus tres errores caros; por qué un agente y no una calculadora; arquitectura en una imagen; cómo llegamos (RLM → tools → RAG → agente, una frase por fase) |
| 2 · Diseño del agente | **Bernardo** | 6-13 | Bucle ReAct, expediente anclado, auditor, palancas; el cambio: 27B y multiagente; alternativas descartadas y por qué; ejemplo `lever-01` paso a paso |
| 3 · Resultados y cierre | **Kike** | 13-20 | Banco y métricas; cerebros y coste (Pareto); ablaciones; single vs multi; escalabilidad y limitaciones; **demo de la landing**; conclusión |

Ensayo cronometrado el 30/11; preguntas probables preparadas (¿por qué no solo el 27B?,
¿el banco es pequeño?, ¿qué pasa si la ley cambia?).

## Riesgos y reglas

- **GPU:** F1 es el único proceso local en GPU; F2/F3 van contra el endpoint (CPU). Comprobar
  `pgrep -af "python -m (rlm|tool_use|rag|agent)|arca-api"` y `GPU_USAGE.md` antes de lanzar.
- **Congelación a las 22:00:** lo que esté a medias entra con su N real, nunca estimado a mano.
- Si el endpoint 27B no está a las 19:30 → plan B (Qwen3-8B local) y el multiagente usa ese.
- Todo resultado pasa por EXPERIMENTS.md antes de entrar al informe.

## Verificación

- `uv run pytest -q` (incluye tests nuevos de `EndpointBrain` y `multi_agent` con cerebros
  guionizados) y `ruff` en verde.
- Smoke real: `agent.evaluate --limit 2 --brains big --configs full multi` antes del lanzamiento largo.
- La landing abre en la URL de GitHub Pages con las cuatro secciones y cifras que coinciden
  con `reports/final/*.md`.
- El PDF del informe tiene ≤ 3 páginas y ninguna cifra ⟦pendiente⟧.
- Ensayo de la presentación ≤ 20 min.
