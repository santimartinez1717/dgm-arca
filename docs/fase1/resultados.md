# Fase 1 · Resultados: datos, entrenamiento, evaluación y test

Todas las cifras de la fase 1 en un sitio. Cada tabla dice de qué fichero sale; el contexto de
cada experimento está en [`EXPERIMENTS.md`](../../EXPERIMENTS.md) y el orden en que pasaron, en
[cronologia.md](cronologia.md).

## Resumen

| | |
|---|---|
| Alumno | Qwen3-1.7B + LoRA rango 16 |
| Profesor | Qwen3-4B en modo thinking, con hoja de reglas (`TEACHER_RULES`) |
| Dataset | 2.400 train / 300 test / 150 fuera de distribución, generados por el motor de reglas |
| Modelo final | **GRPO 2** (`rlm/weights/grpo2_lora`) |
| **pass@1 en test (2.048 tokens)** | base 10,3 % → SFT 1 37,7 % → GRPO 1 38,3 % → SFT 3 40,3 % → **GRPO 2 47,3 %** |
| pass@1 en test (1.024 tokens) | base 3,3 % → SFT 1 32,0 % → GRPO 1 36,3 % |
| Fuera de distribución (2.048) | SFT 1 6,0 % · GRPO 1 18,0 % · SFT 3 9,3 % · GRPO 2 20,7 % |

Desde el 18/11 la cifra principal es la de **2.048 tokens**: las trazas del profesor miden unos
1.900 tokens en las familias largas y cortar a 1.024 penalizaba al alumno por longitud, no por
razonar mal.

## 1. El dataset

Generado con `uv run python -m rlm.realestate_problems --out-dir rlm/data` (semilla 0).

| Partición | Problemas | Familias |
|---|---|---|
| train | 2.400 | 6 × 400 |
| test | 300 | 6 × 50 |
| test_ood | 150 | 2 composiciones × 75 (`becomes_large_holder`, `max_price_capped`) |

Sin solapamiento entre particiones (deduplicación por huella de parámetros, con test). Fugas de
la respuesta en el enunciado: una en train y otra en test.

Cobertura de ramas en train (`rlm/data/dataset_stats.json`); ninguna rama pasa del 36 % de su
familia:

| Familia | Rama | Reparto |
|---|---|---|
| `acquisition_cost` | base imponible | precio 203 · valor de referencia 197 |
| `acquisition_cost` | tipo de vivienda | usada 319 · obra nueva 81 |
| `legal_rent` | regla que limita | renta anterior 126 · sin zona 74 · índice 79 · zona sin tope 61 · mercado por debajo 60 |
| `legal_rent` | gran tenedor | sí 99 · no 301 |
| `irpf_rental` | reducción | 50 %: 143 · 70 %: 51 · 90 %: 41 · 60 %: 39 · rendimiento negativo: 126 |
| `irpf_rental` | límite intereses + reparaciones activo | 33 |
| `cash_on_cash` | flujo de caja negativo | 115 |
| `net_yield` | con meses vacíos | 268 |

Verificador (`EuroVerifier`): una sola cifra distinta en la respuesta, tolerancia 0,01 + 0,05 %.

## 2. Línea base (sin entrenar)

Test completo, greedy (`reports/fase1/eval_base_*.json`).

| | Qwen3-0.6B, 1.024 | Qwen3-1.7B, 1.024 | Qwen3-1.7B, 2.048 |
|---|---|---|---|
| **pass@1** | 1,7 % (5) | 3,3 % (10) | 10,3 % (31) |
| Formato válido | 16,7 % | 0,7 % | 3,3 % |
| Cortadas | 52 % | 81,3 % | 35,0 % |
| Tokens medios | 840 | 983 | 1.578 |
| Aciertos entre las terminadas | 3,5 % (5/144) | 17,9 % (10/56) | — |

Por familia (aciertos de 50): 0,6B a 1.024 → acquisition 3, legal 2, resto 0. 1,7B a 1.024 →
acquisition 5, legal 4, net_yield 1. 1,7B a 2.048 → acquisition 8, legal 10, net_yield 13.

**Elección del alumno: 1,7B.** El pass@1 no difiere significativamente (Fisher p ≈ 0,30), pero
cuando termina acierta cinco veces más (p ≈ 0,001): su límite era la longitud.

## 3. Destilación

Qwen3-4B, 4 trazas por problema, temperatura 0,6. Aceptación = trazas que pasan el verificador
y no citan la hoja ni la clave.

### 3.1. Ronda 1 (octubre)

| Tanda | Fichero | Tokens | Aceptación | Notas |
|---|---|---|---|---|
| Prueba sin hoja (20 problemas) | `sft_traces_probe20` | 3.072 | 18,8 % (15/80) | 71,7 min, 15,6 GB |
| Prueba con hoja (20 problemas) | `sft_traces_probe20_rules` | 1.536 | 37,5 % (30/80) | 45,4 min, 11,6 GB; 34 cortadas, 11 citan la hoja, 5 equivocadas |
| Principal (206 de 400 problemas) | `sft_traces` | 2.048 | 56,9 % (469/824) | 8 h, cortada por fin de sesión |
| Familias difíciles: legal + irpf (100) | `sft_traces_hard` | 2.048 | 47,5 % | 4,5 h, 12,8 GB |
| Familias difíciles: cash (30) | `sft_traces_cash` | 3.072 | 32,5 % | 2,8 h, 14,1 GB |
| irpf con orden fijo | `sft_traces_irpf` | 3.072 | 5 de 16 | se quedó corta |

Aceptación por familia:

| Familia | Prueba sin hoja | Prueba con hoja | Principal | Pasada extra |
|---|---|---|---|---|
| `acquisition_cost` | 31 % | 81 % | 99 % | — |
| `net_yield` | 75 % | 100 % | 81 % | — |
| `max_price` | 0 % | 62 % | 89 % | — |
| `legal_rent` | 35 % | 35 % | 38 % | **67 %** |
| `irpf_rental` | 0 % | 8 % | 25 % | 32 % |
| `cash_on_cash` | 0 % | 0 % | 14 % | **32 %** |

Total de la ronda 1: **698 trazas verificadas** (legal 180, acquisition 138, max_price 114,
net_yield 107, irpf 101, cash 58). Mediana de las aceptadas: unos 790 tokens.

### 3.2. Ronda 2 (noviembre): información privilegiada

Con `--privileged --only-unsolved` el profesor ve la **clave** del motor (valores intermedios y
respuesta) en problemas que no resolvía solo; después `rewrite_traces.py` reescribe cada traza
correcta sin mencionar la clave y la verifica de nuevo.

| Tanda | Tokens | Aceptación directa | Citan la clave | Tras reescribir |
|---|---|---|---|---|
| Piloto `irpf_rental` (20 problemas) | 2.048 | 6 de 80* | 78 % | **42** de 59 (19 problemas) |
| `irpf_rental` (16 problemas) | 2.048 | 26,6 % (17/64) | 70 % | 30 de 46 (13 problemas) |
| `legal_rent` (20 problemas) | 2.048 | 36,2 % (29/80) | 55 % | **63 de 63** (20 problemas) |
| `cash_on_cash` (32 problemas) | 3.072 | 7,8 % (10/128) | 73 % | 51 de 128 (26 problemas) |
| Obra nueva, sin clave (40 problemas) | 2.048 | 141 de 160 (88 %)** | — | — |

\* Cifra de `EXPERIMENTS.md`; el `.report.json` del piloto da 12 de 80 y la diferencia no está
documentada. \*\* Las verificadas que quedan en el fichero; su `.report.json` da 54,4 %.

En el piloto, 59 de 59 trazas terminadas daban la respuesta correcta con la clave, frente a 0
de 20 problemas resueltos sin ella. Las reescritas son mucho más cortas (171 palabras de mediana
frente a 728) y no más repetitivas (similitud de 4-gramas 0,075 frente a 0,071).

Longitud de las trazas de entrenamiento (tokenizador de Qwen3):

| Trazas | Mediana | Más largas que 1.024 |
|---|---|---|
| cash_on_cash | 1.870 | 93 % |
| irpf_rental (sin clave) | 1.437 | 90 % |
| legal_rent (sin clave) | 1.053 | 52 % |
| irpf / legal reescritas | 383 / 190 | 0 % |
| acquisition_cost | 645 | 3 % |

## 4. Entrenamientos

### 4.1. SFT

Todos desde Qwen3-1.7B base, LoRA rango 16, 2 épocas, lr 2e-4, lote efectivo 16
(`--batch-size 2 --grad-accum 8`), `--max-length 3328`, `--max-per-problem 3`. Pico de 5,3 GB.

| | Tope por familia | Trazas usadas | Pasos | Duración | Loss | Adaptador |
|---|---|---|---|---|---|---|
| SFT 1 (15/10) | 150 | 596 de 252 problemas | 76 | 23,6 min | 0,52 → 0,28 | `sft_lora` |
| SFT 2 (17/11) | 150 | 688 (de 974) | 86 | 34 min | final 0,35 | `sft2_lora` |
| SFT 3 (18/11) | 200 | 857 | 108 | 35 min | — | `sft3_lora` |

Reparto por familia: SFT 1 → legal 150, acquisition 105, irpf 102, max_price 92, net_yield 91,
cash 56. SFT 2 → acquisition 150, legal 150, irpf 150, max_price 92, net_yield 91, cash 55.
SFT 3 → acquisition 200, legal 200, irpf 169, cash 105, max_price 92, net_yield 91.

### 4.2. GRPO

Un problema por paso, 8 respuestas, sin KL (`--beta 0`), pesos formato / exactitud / tercera
recompensa = 0,5 / 2,0 / 0,5, 10 % de control GSM8K. En la MIG: sin atención de cuDNN y
micro-lotes de 2 (10,6 GB de pico).

| | GRPO 1 sin dominio | **GRPO 1** | **GRPO 2** |
|---|---|---|---|
| Fecha | 15/10 | 18/10 | 18/11 |
| Desde | SFT 1 | SFT 1 | SFT 3 |
| Pasos | 215 (cortado) | 400 | 400 (250 con pistas + 150 sin) |
| Tokens por respuesta | 1.536 | 1.536 | 2.048 |
| Learning rate | 5e-6 | 5e-6 | 2e-5 constante |
| Tercera recompensa | desglose (rota: 0,01-0,05) | desglose (arreglada) | por pasos |
| Pistas | — | — | nivel 2 en irpf y cash, `--hint-share 1.0` |
| Tiempo | — | 5 h 21 min (~50 s/paso) | ~40 s/paso; 7 h 20 min con la evaluación |
| Adaptador | `grpo_sin_dominio_lora` | `final_rlm_lora` | `grpo2_lora` |

Curvas del GRPO 1 (medias de 100 pasos):

| Pasos | Formato | Exactitud | Dominio | Cortadas | Longitud |
|---|---|---|---|---|---|
| 1-100 | 0,61 | 0,31 | 0,38 | 39 % | 1.112 |
| 101-200 | 0,73 | 0,32 | 0,41 | 27 % | 1.022 |
| 201-300 | 0,82 | 0,36 | 0,48 | 18 % | 938 |
| 301-400 | 0,83 | 0,34 | 0,49 | 17 % | 899 |

Curvas del GRPO 2 (medias de 50 pasos; las pistas se quitan en el paso 250):

| Pasos | Exactitud | Recompensa por pasos | Pasos sin señal | Longitud | Cortadas |
|---|---|---|---|---|---|
| 1–50 | 0,51 | 0,49 | 11 | 1.171 | 21 % |
| 51–100 | 0,46 | 0,64 | 4 | 1.074 | 16 % |
| 101–150 | 0,48 | 0,64 | 9 | 918 | 7 % |
| 151–200 | 0,48 | 0,64 | 10 | 888 | 4 % |
| 201–250 | 0,53 | 0,65 | 7 | 898 | 6 % |
| 251–300 (sin pistas) | 0,43 | 0,48 | 9 | 1.073 | 11 % |
| 301–350 | 0,42 | 0,54 | 8 | 1.040 | 10 % |
| 351–400 | 0,40 | 0,61 | 7 | 1.013 | 7 % |

Gráficos: `reports/fase1/grpo_curvas.png` (GRPO 1 con y sin dominio) y
`reports/fase1/grpo2_vs_grpo1_curves.png`.

## 5. Evaluación en test (300 problemas, greedy)

### 5.1. A 2.048 tokens (cifra principal)

| | Base | SFT 1 | GRPO 1 | SFT 3 | **GRPO 2** |
|---|---|---|---|---|---|
| **pass@1** | 10,3 % | 37,7 % | 38,3 % | 40,3 % | **47,3 %** |
| Aciertos | 31 | 113 | 115 | 121 | **142** |
| Formato válido | 3,3 % | 69,0 % | 92,0 % | 77,3 % | 94,3 % |
| Cortadas | 35,0 % | 31,0 % | 8,0 % | 22,7 % | 5,7 % |
| Tokens medios | 1.578 | 1.255 | 857 | 1.062 | 896 |
| `acquisition_cost` | 8 | 36 | 37 | 43 | **46** |
| — obra nueva (de 11) | — | 0 | 0 | 6 | **8** |
| `net_yield` | 13 | 34 | 32 | **35** | 34 |
| `max_price` | 0 | **28** | 21 | 23 | 22 |
| `legal_rent` | 10 | 15 | 23 | 14 | **30** |
| `irpf_rental` | 0 | 0 | 2 | **3** | 2 |
| `cash_on_cash` | 0 | 0 | 0 | 3 | **8** |

Ficheros: `eval_base_17b_2048.json`, `eval_sft_17b_2048.json`, `eval_grpo_17b_2048.json`,
`eval_sft3_17b_2048.json`, `eval_grpo2_17b_2048.json`.

### 5.2. A 1.024 tokens (cifras de la ronda 1)

| | Base | SFT 1 | GRPO 1 | SFT 2 |
|---|---|---|---|---|
| **pass@1** | 3,3 % | 32,0 % | 36,3 % | 30,0 % |
| Formato válido | 0,7 % | 47,3 % | 76,7 % | 52,7 % |
| Cortadas | 81,3 % | 52,7 % | 23,3 % | 47,3 % |
| Tokens medios | 983 | 866 | 718 | 811 |
| `acquisition_cost` | 5 | 37 | 39 | 38 |
| `net_yield` | 1 | 32 | 28 | 29 |
| `max_price` | 0 | 18 | 18 | 13 |
| `legal_rent` | 4 | 9 | 23 | 9 |
| `irpf_rental` | 0 | 0 | 1 | 1 |
| `cash_on_cash` | 0 | 0 | 0 | 0 |

(Aciertos de 50 por familia. `EXPERIMENTS.md` da algunas de estas en porcentaje: 74 % = 37,
etc.) Ficheros: `eval_base_17b.json`, `eval_sft_17b.json`, `eval_grpo_17b.json`, `eval_sft2_17b.json`.
En el SFT 2, obra nueva pasó de 1/11 a 9/11 (Fisher p = 0,002).

### 5.3. ¿Son significativas las diferencias? (McNemar exacto)

| Comparación | Tokens | Solo acierta A | Solo acierta B | p |
|---|---|---|---|---|
| SFT 1 → GRPO 1 | 1.024 | 18 | 31 | 0,085 |
| SFT 1 → GRPO 1 | 2.048 | 22 | 24 | 0,88 |
| SFT 1 → SFT 2 | 1.024 | 31 | 25 | 0,50 |
| SFT 1 → SFT 3 | 2.048 | 21 | 29 | 0,32 |
| GRPO 1 → SFT 3 | 2.048 | 27 | 33 | 0,52 |
| **SFT 3 → GRPO 2** | 2.048 | 30 | 51 | **0,026** |
| **GRPO 1 → GRPO 2** | 2.048 | 21 | 48 | **0,002** |
| **SFT 1 → GRPO 2** | 2.048 | 22 | 51 | **0,001** |

Solo el GRPO 2 mejora de forma significativa a los modelos anteriores.

### 5.4. Ablación de la recompensa del dominio (GRPO 1, paso 200, 1.024 tokens)

| | Con recompensa del dominio | Sin ella |
|---|---|---|
| pass@1 | 33,0 % | 35,7 % |
| Formato válido | 65,3 % | 72,7 % |
| Cortadas | 34,7 % | 27,3 % |
| Tokens medios | 781 | 743 |
| Unidad junto a la cifra final | 194 | 218 |
| `legal_rent` / `max_price` / `net_yield` | 16 / 13 / 33 | 21 / 19 / 30 |

McNemar p = 0,32 (21 frente a 29): no hay evidencia de que la recompensa del desglose ayude.
Ficheros: `eval_grpo200_dominio.json`, `eval_grpo200_sin_dominio.json`.

## 6. Muestreo: ¿tendrá señal GRPO? (`rlm.sample_check`)

8 problemas de train por familia, 8 respuestas a temperatura 1 (`reports/fase1/sample_check_*.json`).

| Modelo | Familia | Pista | pass@8 | Respuestas correctas | Cortadas |
|---|---|---|---|---|---|
| SFT 2 (1.536) | legal_rent | — | 7/8 | 53 % | 16 % |
| SFT 2 (1.536) | obra nueva | — | 6/6 | 62 % | 4 % |
| SFT 2 (1.536) | irpf_rental | — | 0/8 | 0 de 64 | 22 % |
| SFT 2 (1.536) | cash_on_cash | — | 0/8 | 0 de 64 | 62 % |
| SFT 3 (2.048) | irpf_rental | — | 1/8 | 2 % | |
| SFT 3 (2.048) | irpf_rental | nivel 2 | 1/8 | 3 % | |
| SFT 3 (2.048) | irpf_rental | nivel 2 con la reducción | **8/8** | 23 % | |
| SFT 3 (2.048) | cash_on_cash | — | 1/8 | 2 % | |
| SFT 3 (2.048) | cash_on_cash | nivel 2 | **8/8** | **77 %** | |

En el GRPO 1, de 552 respuestas de `irpf_rental` muestreadas, ninguna era correcta.

## 7. Fuera de distribución (`test_ood.jsonl`, 2.048 tokens)

| Modelo | Test | OOD | Conserva | large_holder (75) | max_price_capped (75) | Cortadas | Aciertos entre terminadas |
|---|---|---|---|---|---|---|---|
| SFT 1 | 37,7 % | 6,0 % | 16 % | 7 | 2 | 75 % | 24 % (9/37) |
| GRPO 1 | 38,3 % | 18,0 % | 47 % | 21 | 6 | 37 % | 28 % (27/95) |
| SFT 3 | 40,3 % | 9,3 % | 23 % | 11 | 3 | 59 % | 23 % (14/62) |
| GRPO 2 | 47,3 % | **20,7 %** | 44 % | **28** | 3 | 31 % | 30 % (31/103) |

McNemar: SFT 1 → GRPO 1, 5 frente a 23 (p = 0,001); SFT 3 → GRPO 2, 1 frente a 18 (p = 0,0001);
GRPO 1 → GRPO 2, 11 frente a 15 (p = 0,56). Se reproduce "SFT memoriza, RL generaliza", sobre todo
porque GRPO termina las respuestas. Ficheros: `eval_ood_{sft,grpo,sft3,grpo2}_2048.json`.

## 8. Fallos del modelo final

Cinco patrones (detalle en [analisis_fallos_fase1.md](analisis_fallos_fase1.md)), contados en
test a 2.048:

| Patrón | GRPO 1 | GRPO 2 |
|---|---|---|
| Obra nueva sin IVA | 0 de 11 aciertos | 8 de 11 aciertos |
| Cash-on-cash sin la cuota | 22 de 43 fallos | 9 de 35 |
| IRPF sin amortización | 34 de 42 fallos | 8 de 44 |
| max_price: ecuación bien, división mal | 24 de 27 fallos a menos del 1 % | 27 de 27 (49 de 49 terminadas a menos del 1 %) |
| Bucle de repetición | 43 de 300 salidas | 31 de 300 |
| Cita "background knowledge" | 80 de 300 | 0 de 300 |

Lo que queda tras el GRPO 2:

| Familia | Aciertos | A menos del 0,5 % | A menos del 1 % | Terminadas |
|---|---|---|---|---|
| max_price | 22 | 43 | 49 | 49 |
| cash_on_cash | 8 | 9 | 15 | 43 |
| irpf_rental | 2 | 4 | 4 | 46 |

Reducción del IRPF bien elegida (respuestas terminadas con rendimiento positivo): SFT 3, 13 de 28;
GRPO 2, 5 de 36 (error más común: 50 % → 70 %, 11 veces).

**Reward hacking:** no encontrado en las 3.200 respuestas del GRPO 2 (densidad de números estable,
13-14 por cada 100 palabras; las fallidas con recompensa por pasos completa usan menos cifras
distintas, 23,9 frente a 28,5).

## 9. Recursos (MIG 1g.18gb, ~17,2 GB)

| Proceso | Memoria pico | Tiempo |
|---|---|---|
| Smoke test (0,6B, 384 tokens, 40 pasos) | 7,3 GB | 11,9 min |
| Destilación 4B, lotes de 2, 2.048 tokens | 12,8-13,2 GB | ~5 min por lote |
| Destilación 4B, 3.072 tokens | 14,1 GB | ~9,3 min por lote |
| SFT 1,7B (`--max-length 3328`) | 5,3 GB | 24-35 min |
| GRPO 1,7B, micro-lotes de 2, sin cuDNN | 10,6 GB | 40-80 s por paso |
| Evaluación de 300 problemas a 2.048 | — | 69-80 min |
| API (fases 1 y 2 compartiendo modelo) | 4,3 GB | 30-40 tokens/s |

## 10. Adaptadores publicados (Hugging Face, privados)

| Repositorio | Modelo | pass@1 (2.048) |
|---|---|---|
| `umbral-qwen3-1.7b-grpo2-lora` | GRPO 2, modelo final | 47,3 % |
| `umbral-qwen3-1.7b-grpo2-mlx-8bit` | GRPO 2 fusionado y cuantizado para Mac | sin medir |
| `umbral-qwen3-1.7b-sft3-lora` | SFT 3 | 40,3 % |
| `umbral-qwen3-1.7b-grpo1-lora` | GRPO 1 | 38,3 % |

Pendiente: comprobar que el pass@1 no baja con la API servida sin atención de cuDNN (el 47,3 %
se midió con el backend por defecto) y medir el modelo MLX con `rlm/eval_mlx.py`.
