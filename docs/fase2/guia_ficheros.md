# Fase 2 · Qué hace cada fichero

Mapa de todo lo que interviene en la fase 2 (herramientas: definiciones, bucle, banco, comparación
con la fase 1 y SFT para tool use), agrupado por función y en el orden en que se usa. Los módulos
de `tool_use/` los importa la API por nombre: no se mueven.

Documentos relacionados: [fase2.md](fase2.md) (el relato de la fase, para el informe),
[resultados.md](resultados.md) (todas las cifras), [cronologia.md](cronologia.md) (qué se hizo y
por qué) e [investigacion_fase2.md](investigacion_fase2.md) (qué herramientas construir).

## 1. Las herramientas

| Fichero | Qué hace |
|---|---|
| [`tool_use/registry.py`](../../tool_use/registry.py) | **Registro de herramientas.** Convierte una función con anotaciones y docstring en su definición JSON Schema (vía Pydantic), valida los argumentos antes de ejecutar y devuelve el error como texto. Cambios sobre la plantilla: cada línea de `Args:` pasa a la `description` de su propiedad (`split_docstring`), sin `title`, restricciones en los tipos (`Field(ge=0)`, `Literal`, rangos) y `requires_confirmation` para las que tienen efecto. |
| [`tool_use/calculators.py`](../../tool_use/calculators.py) | **Las cinco calculadoras**, capa fina sobre `rlm/realestate_rules.py` (el motor sigue siendo la única fuente de verdad): `acquisition_cost`, `rental_returns`, `max_offer_price`, `legal_rent_cap` y `rental_income_tax`. Porcentajes como los escribe la gente (`8` = 8 %), deducen lo que el usuario no sabe (ITP por comunidad, régimen del IRPF por la fecha), devuelven cada cifra con su regla y avisos cuando el caso se sale de lo modelado. Rechazan cifras incompatibles (renta y beneficio neto a la vez, renta mensual ≥ 10.000 €, 12 meses vacíos) en vez de elegir una en silencio. |
| [`tool_use/itp_rates.py`](../../tool_use/itp_rates.py) | Tipo general del ITP de segunda mano en las 17 comunidades, con el enlace a la fuente oficial junto a cada fila (`verified=True`) y notas de los tramos. Es un dato, no una regla: se revisa con cada ley de presupuestos autonómica. |
| [`tool_use/regions.py`](../../tool_use/regions.py) | Traduce lo que escribe el usuario (comunidad, provincia o municipio, también en catalán o euskera) a la comunidad, con el código INE de los 2.616 municipios del SERPAVI. Si el nombre es ambiguo, error con las opciones. Sustituyó al `Literal` de 17 comunidades. |
| [`tool_use/public_data.py`](../../tool_use/public_data.py) | **Herramientas de consulta con API real:** `lookup_property` (CartoCiudad + servicio libre del Catastro: uso, m², año, municipio y comunidad), `get_market_rates` (Euríbor a 12 meses del Banco de España e IRAV del INE) y `get_rent_reference` (zona tensionada según el BOE y rentas del SERPAVI). |
| [`tool_use/portfolio.py`](../../tool_use/portfolio.py) | **Herramientas con estado:** `save_to_portfolio` (SQLite, pide confirmación; superficie y zona tensionada opcionales: sin zona, la consulta ella en la tabla del BOE) y `get_portfolio` (la cartera y si el propietario es gran tenedor). Migra solas las bases con el esquema antiguo. |
| [`tool_use/tools.py`](../../tool_use/tools.py) | Junta las 10 herramientas en el registro de `/tools`. `calculator`, la calculadora genérica de la plantilla, queda fuera: solo se usa en la ablación `arithmetic`. |
| [`tool_use/build_data.py`](../../tool_use/build_data.py) | Regenera los dos ficheros de datos desde sus fuentes oficiales: zonas tensionadas (10 resoluciones trimestrales del BOE, marzo 2024 a octubre 2026) y rentas del SERPAVI (Excel de 71 MB, no versionado). |
| [`tool_use/data/stressed_zones.json`](../../tool_use/data/stressed_zones.json) | 322 zonas tensionadas declaradas, con lo que dice cada declaración (umbral de gran tenedor a 5 viviendas, tope del índice a las no alquiladas, declaración parcial). |
| [`tool_use/data/serpavi_municipalities.csv`](../../tool_use/data/serpavi_municipalities.csv) | Renta mediana declarada a Hacienda por municipio (2.616 municipios, solo con ≥ 10 contratos). |

## 2. El bucle

| Fichero | Qué hace |
|---|---|
| [`tool_use/executor.py`](../../tool_use/executor.py) | **El bucle de cinco pasos, sin frameworks:** prompt con las definiciones, generación, ejecución validada de cada `<tool_call>`, resultado como mensaje `tool`, nueva generación. Encadenado hasta `max_turns`, llamadas en paralelo en el mismo turno, errores como observación, recordatorio al final de cada turno de resultados (`CHAIN_HINT`: seguir encadenando y responder en el idioma del usuario), deduplicación de llamadas idénticas, tope de 4 por turno, aviso si repite una llamada que falló, dos formatos de prompt (`native` y `course`) y política de confirmación (`auto`/`deny`). Recibe cualquier objeto con `generate(messages, tools)`. |
| [`tool_use/parser.py`](../../tool_use/parser.py) | Detecta las llamadas en la salida del modelo (`<tool_call>{json}</tool_call>`, también varias, y las mal cerradas) y separa el texto. |
| [`api/backends.py`](../../api/backends.py) | `POST /tools`: modelo, adaptador y pensamiento según `ARCA_TOOLS_MODEL`, `ARCA_TOOLS_ADAPTER` y `ARCA_TOOLS_THINKING`. Sirve el modelo base, sin adaptador. |

## 3. Evaluación

| Fichero | Qué hace |
|---|---|
| [`tool_use/bench/cases.jsonl`](../../tool_use/bench/cases.jsonl) | **Banco de 40 casos** de preguntas de usuario: 20 `single`, 8 `no_tool`, 6 `chain`, 4 `parallel` y 2 `mapping`, con la herramienta y los argumentos esperados. |
| [`tool_use/evaluate.py`](../../tool_use/evaluate.py) | Pasa el banco y mide selección (la primera llamada es la esperada), argumentos (±0,5 % en números, texto sin tildes; un argumento de más solo vale si es el valor por defecto), secuencia (en `chain` y `parallel`) y llamadas innecesarias. `--rescore` vuelve a puntuar un informe guardado, `--ids` pasa una muestra, `--thinking` y `--prompt-style` cambian el modelo y el formato. |
| [`tool_use/phase1_compare.py`](../../tool_use/phase1_compare.py) | **Con y sin herramientas sobre el test de la fase 1**, mismo verificador (`EuroVerifier`): `none`, `arithmetic` (solo calculadora) y `domain` (el registro). `--skip-per-family` elige problemas no vistos, `--resume` continúa, `--save-messages` guarda las conversaciones (datos del SFT). |
| [`scripts/fase2/answer_language.py`](../../scripts/fase2/answer_language.py) | Cuenta cuántas respuestas que usaron herramientas están en español (todas las preguntas del banco lo están). |

## 4. SFT para tool use (el reto del enunciado)

| Fichero | Qué hace |
|---|---|
| [`tool_use/build_sft_data.py`](../../tool_use/build_sft_data.py) | Para cada problema de **train** de la fase 1, una sola solución verificada: la conversación del modelo base con herramientas si acertó; si no, el razonamiento del GRPO 2 si acertó él; si no, nada. Parte cada conversación en un ejemplo por turno del asistente. |
| [`tool_use/train_sft_tools.py`](../../tool_use/train_sft_tools.py) | Sigue entrenando el propio adaptador GRPO 2 (no uno nuevo) con esos datos; la pérdida solo cae en los turnos del modelo. `max_length` 8.192, porque las 10 definiciones ocupan ~4.800 tokens. Resultado: `rlm/weights/grpo2_tools_lora`. |

## 5. Servir la API (infraestructura que salió en esta fase)

| Fichero | Qué hace |
|---|---|
| [`api/shared_model.py`](../../api/shared_model.py) | **Una sola copia de Qwen3-1.7B para todas las fases**; cada petición activa su adaptador o ninguno. Fase 1 + fase 2 en 4,31 GB en vez de 8,35. Carga y genera en un solo hilo (en MPS se colgaba con dos) y desactiva la atención de cuDNN en GPU (la primera petición de cada longitud tardaba 145 s). |
| [`smoke/docker_dgx.sh`](../../smoke/docker_dgx.sh) | `docker compose` dentro de la DGX: busca los `/dev/nvidia-caps/nvidia-capN` de la partición MIG de la sesión y los pasa al contenedor con un override. |
| [`docker-compose.yml`](../../docker-compose.yml), [`Dockerfile`](../../Dockerfile) | La API en Docker, con el `.env` como único `env_file`. |
| [`scripts/serve_dgx.sh`](../../scripts/serve_dgx.sh), [`scripts/calentar_api.py`](../../scripts/calentar_api.py) | Arrancar la API en la DGX y calentar y comprobar todos los endpoints antes de una demo. Guía en [`docs/servir_api.md`](../servir_api.md). |

## 6. Pesos (`rlm/weights/`, fuera de git)

| Carpeta | Modelo | Dónde se usa |
|---|---|---|
| — (modelo base) | Qwen3-1.7B sin adaptador | `/tools` |
| `grpo2_tools_lora` | GRPO 2 de la fase 1 + SFT para tool use | Candidato al cerebro `rlm` de la fase 4 (4/24 en el banco del agente) |

## 7. Scripts de lanzamiento (`scripts/fase2/`)

Cada uno escribe en `logs/` y se lanza con `nohup` (skill `lanzar-dgx`).

| Script | Qué lanza |
|---|---|
| `fase2_bench.sh` | Primer banco: modelo base y adaptador del GRPO 1 de la fase 1. |
| `fase2_bench_v4.sh` … `fase2_bench_v13.sh` | Una versión del banco por cambio de herramientas, prompt o bucle (ver [cronologia.md](cronologia.md)). |
| `fase2_bench_v9.sh` | Base frente al adaptador GRPO 2, con el modelo compartido. |
| `fase2_bench_v14.sh` | Base y GRPO 2 con el prompt de clase (`--prompt-style course`). |
| `fase2_compare.sh` | Con y sin herramientas sobre 60 problemas del test de la fase 1, tres variantes. |
| `fase2_compare2.sh`, `fase2_compare3.sh` | Completar la v1 cortada por un OOM (worktree en `240de15`) y medir v2 y v3. |
| `fase2_compare4.sh` | v4 sobre 60 problemas nuevos (11.º a 20.º de cada familia) y sobre los 60 de antes. |
| `sft_tools_data.sh` | Datos del SFT: conversaciones del base con herramientas y trazas del GRPO 2 en 600 problemas de train. |
| `sft_tools_train_eval.sh` | Construir los datos, entrenar y medir de tres formas en paralelo (120 problemas, banco, test de la fase 1). |

## 8. Resultados (`reports/fase2/` y uno en `reports/fase1/`)

| Fichero | Contenido |
|---|---|
| `phase2_bench_base.json`, `phase2_bench_grpo.json` | Primer banco: base y GRPO 1. |
| `phase2_bench_base_v2.json` … `_v13.json` | Bancos del modelo base tras cada cambio (`_v3_cortado`: con thinking, cortado). |
| `phase2_bench_thinking_muestra.json`, `phase2_bench_base_thinking_cortado.json` | Thinking: muestra de 10 casos y banco completo cortado tras 2. |
| `phase2_bench_grpo2_v9.json` | Adaptador GRPO 2 en el banco. |
| `phase2_bench_{base,grpo2}_course_v14.json` | Prompt de clase. |
| `phase2_bench_grpo2_tools_v15.json` | GRPO 2 + SFT para tool use en el banco. |
| `phase2_vs_phase1.json` | Con y sin herramientas, v1 (`none`, `arithmetic`, `domain`). |
| `phase2_vs_phase1_domain_v2.json` … `_v4.json`, `…_v4_nuevos.json` | Variante `domain` tras cada ajuste; la v4 también sobre problemas no vistos. |
| `phase2_vs_phase1_grpo2_tools.json` | GRPO 2 + SFT con herramientas sobre los 120 problemas. |
| `reports/fase1/eval_grpo2_tools_2048.json` | GRPO 2 + SFT sin herramientas en el test de la fase 1 (300 problemas). |

## 9. Tests (`uv run pytest -q`)

| Test | Qué comprueba |
|---|---|
| `tests/test_tool_registry.py` | Definiciones: descripciones por argumento, sin `title`, validación y errores como texto. |
| `tests/test_tool_parser.py` | El parser con llamadas sueltas, varias, mal formadas y sin cerrar. |
| `tests/test_tool_loop.py` | El bucle con un modelo guionizado: encadenado, paralelo, errores, confirmación, límites. |
| `tests/test_domain_tools.py` | Calculadoras, ITP, regiones, IRPF con los tres regímenes, cartera (también la migración de esquema). |
| `tests/test_public_data.py` | Las APIs con respuestas grabadas el 17/11 (`tests/fixtures/public_data/`). |
| `tests/test_tool_evaluate.py` | Las métricas del banco. |
| `tests/test_sft_tools.py` | Selección de datos del SFT y partición por turnos. |
| `tests/test_rental_reduction_2026.py` | La escala del RDL 29/2026, un caso por letra del artículo (23). |
| `tests/test_api.py` | Contrato de los endpoints. |

## 10. Documentación de la fase

| Documento | Qué cuenta |
|---|---|
| [`tool_use/README.md`](../../tool_use/README.md) | Enunciado de la fase (del profesor). |
| [`investigacion_fase2.md`](investigacion_fase2.md) | Qué hacen ya los portales, simuladores y asistentes, y qué datos públicos hay. |
| [`fase2.md`](fase2.md) | La fase contada para el informe. |
| [`docs/investigacion/rdl_29_2026.md`](../investigacion/rdl_29_2026.md) | El RDL 29/2026 leído en el BOE. |
| [`EXPERIMENTS.md`](../../EXPERIMENTS.md) | Una entrada por cosa lanzada o decidida. Fuente de todo lo de aquí. |
