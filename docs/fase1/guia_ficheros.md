# Fase 1 · Qué hace cada fichero

Mapa de todo lo que interviene en la fase 1 (razonamiento: destilación, SFT, GRPO y
evaluación), agrupado por función y en el orden en que se usa. Los nombres de los módulos de
`rlm/` los fija la plantilla del profesor y la API los importa por nombre: no se mueven.

Documentos relacionados: [como_probar.md](como_probar.md) (cómo hacerle preguntas al modelo),
[resultados.md](resultados.md) (todas las cifras), [cronologia.md](cronologia.md) (qué se hizo
y por qué) y [analisis_fallos_fase1.md](analisis_fallos_fase1.md).

## 1. El dominio: reglas, problemas y verificación

| Fichero | Qué hace |
|---|---|
| [`rlm/realestate_rules.py`](../../rlm/realestate_rules.py) | **Motor de reglas, única fuente de verdad del dominio.** Funciones puras que calculan cada magnitud citando la norma: `acquisition_cost` (ITP sobre el mayor de precio y valor de referencia, IVA 10 % + AJD en obra nueva), `net_yield`, `is_large_holder` (Ley 12/2023), `legal_rent_cap` (LAU art. 17.6 y 17.7), `rental_income_tax` y `rental_reduction_pct` (LIRPF art. 23, amortización del 3 % sin suelo), `mortgage_payment` (sistema francés), `cash_on_cash` y `max_price_for_target_yield`. También `rental_reduction_pct_2026` (RDL 29/2026), que el dataset no usa. Lo reutilizan las fases 2 y 4. |
| [`rlm/realestate_problems.py`](../../rlm/realestate_problems.py) | **Generador del dataset.** Para cada familia: `sample_params` sortea los datos (cerca de los umbrales donde cambia la regla), `solve` llama al motor y devuelve respuesta, valores intermedios (`checkpoints`) y ramas, y `render` redacta el enunciado en español con varias plantillas y los datos en orden aleatorio. Deduplica por huella entre particiones y comprueba que la respuesta no aparezca en el enunciado. Escribe `train.jsonl`, `test.jsonl`, `test_ood.jsonl` y `dataset_stats.json`. |
| [`rlm/generate_problems.py`](../../rlm/generate_problems.py) | Ejemplo del profesor (coste de envío de paquetes) con el mismo patrón `sample_params / solve / render`. No lo usamos para nuestros datos; se conserva como referencia. |
| [`rlm/verifier.py`](../../rlm/verifier.py) | Verificadores. Los de la plantilla (`NumericVerifier`, `ExactMatchVerifier`) y el nuestro, **`EuroVerifier`**: entiende formato español e inglés (`208.850,00 €`, `208850 euros`, `4,37 %`), exige **un único número distinto** en la respuesta (no premia dar un rango) y acepta una tolerancia de 0,01 absoluta + 0,05 % relativa. |
| [`rlm/rewards.py`](../../rlm/rewards.py) | Recompensas de la plantilla: `format_reward` (estructura exacta `<think>…</think><answer>…</answer>`), `accuracy_reward` genérica, `extract_answer`, `has_valid_format`. |
| [`rlm/realestate_rewards.py`](../../rlm/realestate_rewards.py) | Recompensas del dominio para GRPO. `euro_accuracy_reward` sustituye a la genérica (que leía `208.850,00` como 208,85). Tercera recompensa, en dos versiones: `breakdown_reward` ("desglose trazable", GRPO 1: 0,5 por la unidad junto a la cifra final + 0,5 por los valores intermedios presentes, solo si acierta) y `process_reward` (recompensa por pasos, GRPO 2: fracción de valores intermedios del motor que el razonamiento **calcula**, acierte o no). `verify_row` elige el verificador para filas del dominio o de control (GSM8K). |

## 2. Datos

| Fichero | Qué es |
|---|---|
| `rlm/data/train.jsonl` | 2.400 problemas (400 por familia, seis familias). Fuera de git: se regenera con `uv run python -m rlm.realestate_problems --out-dir rlm/data` (semilla 0). |
| [`rlm/data/test.jsonl`](../../rlm/data/test.jsonl) | 300 problemas de test (50 por familia). Cada línea: `question`, `answer`, `family`, `unit`, `tolerance_abs`, `tolerance_rel`, `checkpoints`, `params`, `branches`, `template_id`. |
| [`rlm/data/test_ood.jsonl`](../../rlm/data/test_ood.jsonl) | 150 problemas fuera de distribución: dos composiciones de reglas que no salen en train (`becomes_large_holder` y `max_price_capped`, 75 cada una). |
| [`rlm/data/dataset_stats.json`](../../rlm/data/dataset_stats.json) | Cobertura de ramas por familia y comprobación de fugas. |
| [`rlm/data/test_audit.csv`](../../rlm/data/test_audit.csv) | 50 problemas de test para auditoría manual, firmada por quien la revisa. |
| `rlm/data/sft_traces*.jsonl` | Trazas del profesor, una por línea (`trace`, `verified`, `truncated`, `mentions_rules`…), con su `.report.json` de aceptación al lado. Fuera de git. Hay una por tanda: `probe20`, `probe20_rules`, la principal, `hard`, `cash`, `irpf`, `obra_nueva` y las de información privilegiada `priv_*` con su `.rewritten.jsonl`. La lista completa con cifras está en [resultados.md](resultados.md#3-destilación). |
| [`rlm/data/README.md`](../../rlm/data/README.md) | Formato de los datos (de la plantilla). |

## 3. Destilación (el profesor genera trazas)

| Fichero | Qué hace |
|---|---|
| [`rlm/distill.py`](../../rlm/distill.py) | Qwen3-4B en modo thinking genera 4 trazas por problema; el verificador tira las incorrectas. El profesor lleva en el prompt de sistema **`TEACHER_RULES`**, un resumen de las reglas (`--no-rules` lo quita); el alumno nunca la ve. Guarda cada lote al terminarlo y `--resume` continúa una ejecución cortada. Opciones de la ronda 2: `--privileged` (añade la **clave** del motor: valores intermedios y respuesta), `--only-unsolved` (solo problemas sin traza correcta), `--families`, `--exclude`. Filtra fugas (`RULES_LEAK`: citar la hoja o la clave) y limpia "background knowledge" (`scrub_leaks`). **Si cambia una regla en `realestate_rules.py`, hay que cambiar también `TEACHER_RULES`.** |
| [`rlm/rewrite_traces.py`](../../rlm/rewrite_traces.py) | Segunda pasada de la destilación con clave: el mismo profesor, sin modo thinking, reescribe cada traza correcta "como si no hubiera visto la clave", y se verifica de nuevo (respuesta, valores intermedios calculados, sin citas, en inglés, recapitalizada si sale en minúsculas). |
| [`rlm/generation.py`](../../rlm/generation.py) | Generación por lotes con padding a la izquierda, compartida por `distill.py` y `evaluate.py`. |
| [`rlm/data.py`](../../rlm/data.py) | Prompt de sistema de R1-Zero (`<think>`/`<answer>`), `build_prompt`, carga de nuestro JSONL y de GSM8K, y la mezcla con un 10 % de GSM8K como grupo de control. |

## 4. Entrenamiento

| Fichero | Qué hace |
|---|---|
| [`rlm/train_sft.py`](../../rlm/train_sft.py) | SFT con LoRA (rango 16) sobre las trazas verificadas, con `SFTTrainer` en formato prompt/completion (la pérdida solo cuenta la respuesta del asistente). `--max-per-problem` y `--max-per-family` equilibran familias; limpia las fugas o descarta la traza. |
| [`rlm/train_grpo.py`](../../rlm/train_grpo.py) | GRPO con TRL desde un adaptador de SFT (`--init-adapter`). Tres recompensas: formato, exactitud en euros y la tercera (`--third-reward breakdown` o `process`), con pesos 0,5 / 2,0 / 0,5. Pistas para familias sin señal (`--hint-families`, `--hint-share`, `--hint-level`), `--lr-scheduler`, `--beta` (KL, 0 por defecto), checkpoints cada `--save-steps`. En la MIG desactiva la atención de cuDNN y usa micro-lotes de 2. |
| [`rlm/hints.py`](../../rlm/hints.py) | Pistas en español añadidas al enunciado de `irpf_rental` y `cash_on_cash` para que GRPO tenga algún acierto en el grupo. Nivel 1: el método; nivel 2: además el primer valor intermedio (la cuota, la amortización) y, en irpf, la reducción que corresponde. |
| [`rlm/grpo_step.py`](../../rlm/grpo_step.py) | **Un paso de GRPO escrito a mano** sobre tensores: ventajas normalizadas por grupo, ratio de políticas en espacio logarítmico, objetivo recortado y penalización KL. Es lo que se explica en la defensa; lo comprueba `tests/test_grpo_step.py`. |

## 5. Evaluación y diagnóstico

| Fichero | Qué hace |
|---|---|
| [`rlm/evaluate.py`](../../rlm/evaluate.py) | pass@1 greedy de uno o varios modelos (`--adapters base=none sft=… grpo=…`) sobre test u OOD, global y por familia, con formato válido, cortadas y tokens medios. Guarda cada respuesta en el JSON (para el análisis de fallos) y un gráfico `.png`. `--history trainer_state.json` dibuja las curvas de GRPO. 2.048 tokens por defecto. |
| [`rlm/sample_check.py`](../../rlm/sample_check.py) | "¿Tendrá señal GRPO?": muestrea k=8 respuestas por problema a temperatura 1 y da pass@8, problemas útiles (con aciertos y fallos) y la recompensa por pasos de las fallidas. Con `--hint-level` mide el efecto de las pistas. |
| [`rlm/eval_mlx.py`](../../rlm/eval_mlx.py) | La misma evaluación sobre el modelo fusionado y cuantizado a 8 bits con MLX (para servir en Mac), comparada problema a problema con la de PyTorch. Sin ejecutar todavía. |

## 6. Servir y publicar

| Fichero | Qué hace |
|---|---|
| [`rlm/inference.py`](../../rlm/inference.py) | `ReasoningModel`, lo que hay detrás de `POST /reasoning`: carga base + adaptador (o el modelo MLX), genera en greedy con 2.048 tokens, separa `thinking` y `answer` y, si llega `expected_answer`, pasa el verificador. Se configura con `ARCA_RLM_ADAPTER`, `ARCA_RLM_BASE_MODEL`, `ARCA_RLM_VERIFIER` (`euro`) y `ARCA_RLM_MLX`. También se puede llamar desde la terminal. |
| [`api/shared_model.py`](../../api/shared_model.py) | Una sola copia de Qwen3-1.7B para todas las fases: la fase 1 genera con el adaptador GRPO 2 activado y la 2 con él desactivado. Todo en un hilo; sin atención de cuDNN. |
| [`api/schemas.py`](../../api/schemas.py), [`api/backends.py`](../../api/backends.py), [`api/app.py`](../../api/app.py) | Contrato de `/reasoning` (`question`, `expected_answer?`, `max_new_tokens?` → `thinking`, `answer`, `raw`, `has_valid_format`, `verifier`, `tokens_generated`, `model`) y carga perezosa de cada fase. |
| [`rlm/upload_hub.py`](../../rlm/upload_hub.py) | Sube a Hugging Face (privados) los adaptadores finales con su ficha: `umbral-qwen3-1.7b-grpo2-lora`, `…-grpo2-mlx-8bit`, `…-sft3-lora` y `…-grpo1-lora`. |
| [`scripts/serve_dgx.sh`](../../scripts/serve_dgx.sh) | Arranca la API en la GPU de la DGX con el GRPO 2 y la calienta. Guía en [`docs/servir_api.md`](../servir_api.md). |

## 7. Pesos (`rlm/weights/`, fuera de git)

| Carpeta | Modelo | pass@1 test (2.048) |
|---|---|---|
| `smoke_lora` | Smoke test, Qwen3-0.6B sobre GSM8K | — |
| `sft_lora` | SFT 1 | 37,7 % |
| `grpo_sin_dominio_lora` | GRPO 1 con la recompensa del dominio rota (215 pasos; ablación) | — |
| `final_rlm_lora` | GRPO 1 | 38,3 % |
| `sft2_lora` | SFT 2 (evaluado solo a 1.024: 30,0 %) | — |
| `sft3_lora` | SFT 3 | 40,3 % |
| **`grpo2_lora`** | **GRPO 2, modelo final** (lo sirve la API) | **47,3 %** |
| `grpo2_merged`, `grpo2_mlx_8bit` | GRPO 2 fusionado; y fusionado + 8 bits MLX para Mac | — |

Los de GRPO guardan `checkpoint-*/trainer_state.json` (curvas) y `completions/` (las respuestas
de cada paso, usadas para buscar reward hacking).

## 8. Scripts de lanzamiento (`scripts/fase1/`)

Cada uno encadena los pasos de una sesión de la DGX y escribe en `logs/fase1/`. Se lanzan con
`nohup bash scripts/fase1/<script>.sh > logs/fase1/<script>.log 2>&1 &` (ver la skill
`lanzar-dgx`).

| Script | Qué lanza |
|---|---|
| `distill_probe.sh` | Prueba de destilación de 20 problemas con Qwen3-4B, con tiempo y memoria pico. |
| `distill_hard.sh` | Pasada extra de destilación con las familias difíciles (`legal_rent` + `irpf_rental` a 2.048, `cash_on_cash` a 3.072). |
| `distill_irpf.sh` | Tanda de `irpf_rental` con 3.072 tokens y orden fijo de cálculo (se quedó corta: 16 trazas). |
| `eval_sft.sh` | Evalúa el SFT 1 a 1.024 y 2.048 y la base a 2.048. |
| `eval_grpo.sh` | Evalúa el GRPO 1 a 1.024 y 2.048 y la ablación del paso 200 con y sin recompensa del dominio. |
| `distill_priv.sh` | Ronda 2: destilación con clave (`irpf_rental`, `legal_rent`, `cash_on_cash`) + reescritura, y obra nueva sin clave. |
| `relevo.sh` | Para `distill_priv.sh` al llegar a `cash_on_cash` y lanza `sft2.sh` para que quepa en la sesión. |
| `sft2.sh` | SFT 2, su evaluación y el muestreo de las familias difíciles. |
| `sesion3.sh` | Muestreo del SFT 2 y destilación con clave de `cash_on_cash` + reescritura. |
| `sft3.sh` | SFT 3 con todas las trazas, evaluación a 2.048 y muestreo con pistas. |
| `grpo2.sh` | GRPO 2 en dos etapas (250 pasos con pistas, 150 sin) y evaluación a 2.048. Reanuda desde el último checkpoint. |
| `eval_ood.sh` | Evaluación fuera de distribución de SFT 1, GRPO 1, SFT 3 y GRPO 2. |

## 9. Resultados (`reports/fase1/`)

| Fichero | Contenido |
|---|---|
| `eval_base_06b*.json`, `eval_base_17b*.json` | Línea base de Qwen3-0.6B y 1.7B (sonda de 32 problemas, 1.024 y 2.048 tokens). |
| `eval_sft_17b*.json`, `eval_sft2_17b.json`, `eval_sft3_17b_2048.json` | Los tres SFT. |
| `eval_grpo_17b*.json`, `eval_grpo2_17b_2048.json` | GRPO 1 y GRPO 2. |
| `eval_grpo200_{dominio,sin_dominio}.json` | Ablación de la recompensa del dominio (checkpoint 200). |
| `eval_ood_*_2048.json` | Fuera de distribución de los cuatro modelos. |
| `sample_check_*.json` | Muestreos pass@8, sin y con pistas. |
| `grpo_curvas.png`, `grpo2_vs_grpo1_curves.png` | Curvas de entrenamiento de GRPO. |
| `*.png` junto a cada `eval_*.json` | pass@1 por familia. |

Los nombres sin sufijo `_2048` son evaluaciones a 1.024 tokens.

## 10. Tests (`uv run pytest -q`)

| Test | Qué comprueba |
|---|---|
| `tests/test_realestate_rules.py`, `tests/test_rental_reduction_2026.py` | El motor de reglas, rama por rama, con casos calculados a mano. |
| `tests/test_realestate_problems.py` | El generador: particiones sin solapamiento, determinista, familias OOD ausentes de train, respuestas que se verifican en formato español. |
| `tests/test_verifier.py` | `EuroVerifier` y los casos raros (formatos, rangos, varias cifras, unidades). |
| `tests/test_rewards.py`, `tests/test_realestate_rewards.py` | Recompensas de formato, exactitud, desglose y por pasos. |
| `tests/test_grpo_step.py` | El paso de GRPO a mano. |
| `tests/test_generate_problems.py` | El generador de ejemplo de la plantilla. |

## 11. Documentación de la fase

| Documento | Qué cuenta |
|---|---|
| [`rlm/README.md`](../../rlm/README.md) | Enunciado de la fase (del profesor). |
| [`docs/fase1_plan.md`](../fase1_plan.md) | Plan de la fase (del profesor). |
| [`EXPERIMENTS.md`](../../EXPERIMENTS.md) | Una entrada por cada cosa lanzada o decidida. Fuente de todo lo de aquí. |
| [`analisis_fallos_fase1.md`](analisis_fallos_fase1.md) | Cinco fallos analizados y cómo cambiaron con el GRPO 2. |
| [`sesion_24h_fase1.md`](sesion_24h_fase1.md) | Guía de la sesión larga de octubre (destilación, SFT, GRPO 1). |
