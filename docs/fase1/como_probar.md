# Fase 1 · Cómo hacerle preguntas al modelo y cómo probarlo

El modelo final de la fase 1 es **Qwen3-1.7B + el adaptador LoRA GRPO 2**
(`rlm/weights/grpo2_lora`, en Hugging Face como `umbral-qwen3-1.7b-grpo2-lora`, privado). Acierta
el **47,3 %** de los 300 problemas de test con 2.048 tokens. Aquí se explica qué preguntas
entiende, las cuatro formas de hacérselas (API, terminal, lote de preguntas del test y
evaluación completa) y cómo leer la respuesta.

## 1. Qué preguntas entiende

El modelo resuelve cálculos de inversión en vivienda para alquilar en España, en seis familias.
El enunciado da los **datos** (precio, tipo de ITP de la comunidad, índice SERPAVI, valor
catastral…) y el modelo tiene que saber las **reglas** (sobre qué base va el ITP, que la obra
nueva paga IVA, qué tope de renta se aplica, qué reducción del IRPF corresponde). La respuesta es
siempre una cifra en euros o en %, con dos decimales.

| Familia | Qué pregunta | Acierto (GRPO 2) |
|---|---|---|
| `acquisition_cost` | Desembolso total de la compra (ITP o IVA + AJD, notaría, agencia, reforma) | 46/50 |
| `net_yield` | Rentabilidad neta anual sobre la inversión | 34/50 |
| `legal_rent` | Renta máxima legal del primer año en zona tensionada (gran tenedor, índice, contrato anterior) | 30/50 |
| `max_price` | Precio máximo de compra para alcanzar una rentabilidad objetivo | 22/50 |
| `cash_on_cash` | Rentabilidad sobre el capital propio, restando la cuota de la hipoteca | 8/50 |
| `irpf_rental` | Rendimiento neto reducido del alquiler en el IRPF (gastos, amortización, reducción) | 2/50 |

Ejemplos reales del test, con su respuesta correcta:

| Familia | Pregunta | Respuesta |
|---|---|---|
| `acquisition_cost` | Estoy analizando un piso de segunda mano que se vende por 338.500 €. El barrio tiene metro a cinco minutos. No necesita reforma. El tipo de ITP de la comunidad es del 3,5 %. No hay comisión de agencia. El valor de referencia del Catastro es 369.500 €. Notaría, registro y gestoría suman 4.120 €. ¿Cuál es el desembolso total de la operación? Da el resultado en euros, con dos decimales. | 355552.50 |
| `net_yield` | El edificio es de 1978 y tiene la ITE favorable. Un piso me costó 319.000 € con todos los gastos y lo alquilo a 1.740 € mensuales. El IBI es de 475 € al año. La gestora cobra un 4 % de lo cobrado. Espero tenerlo alquilado todo el año. Calculo un 3 % de los ingresos cobrados para mantenimiento. La comunidad cuesta 33 € al mes. El seguro de hogar e impago cuesta 226 € al año. ¿Cuál es su rentabilidad neta? Da el resultado en %, con dos decimales. | 5.74 |
| `max_price` | El piso generaría 19.770 € netos al año. Quiero un 7 % neto. Impuesto de transmisiones: 8 % sobre el precio. Otros gastos de compra: 11.800 €. ¿Hasta qué precio de compra me sale la operación? Indica la cifra en euros con dos decimales. | 250582.01 |
| `cash_on_cash` | Invierto 200.000 € en total en un piso y financio 105.000 € con una hipoteca a 15 años al 2,75 % fijo. El piso genera 9.840 € netos al año antes de la hipoteca. La vivienda tiene orientación sur y dos baños. ¿Qué rentabilidad obtengo sobre el dinero que pongo yo (cash-on-cash)? Da el resultado en %, con dos decimales. | 1.36 |

El resto (300 en total, con `legal_rent` e `irpf_rental`) está en
[`rlm/data/test.jsonl`](../../rlm/data/test.jsonl): campo `question` y respuesta en `answer`.
Las 150 preguntas fuera de distribución, en [`rlm/data/test_ood.jsonl`](../../rlm/data/test_ood.jsonl).

**Para escribir una pregunta nueva**, conviene seguir el estilo del test:
- dar todos los datos numéricos que hacen falta (el tipo de ITP de la comunidad, no "en Madrid");
- pedir la unidad y los dos decimales al final ("Da el resultado en euros, con dos decimales");
- se pueden añadir frases de relleno ("tiene orientación sur"): el test las lleva y el modelo
  está entrenado para ignorarlas.

La respuesta correcta de una pregunta nueva se calcula con el motor de reglas, que es el mismo
que generó el dataset. En la carpeta del repositorio:

```bash
CUDA_VISIBLE_DEVICES="" uv run python -c "
from rlm.realestate_rules import acquisition_cost, cash_on_cash, max_price_for_target_yield
print(acquisition_cost(price=338500, reference_value=369500, new_build=False, itp_rate=0.035,
                       ajd_rate=0.0, notary_registry=4120, agency_fee=0, renovation=0).total)
print(cash_on_cash(total_investment=200000, loan=105000, annual_rate=0.0275, years=15,
                   annual_net_operating_income=9840).cash_on_cash_pct)
print(max_price_for_target_yield(annual_net_operating_income=19770, target_yield=0.07,
                                 itp_rate=0.08, fixed_costs=11800))
"
# 355552.5 · 1.36 · 250582.01, las respuestas del test
```

El resto de funciones (`net_yield`, `legal_rent_cap`, `rental_income_tax`…) y sus argumentos
están en [`rlm/realestate_rules.py`](../../rlm/realestate_rules.py).

## 2. Por la API (`POST /reasoning`)

Es como lo corrige el profesor. La petición lleva la pregunta y, si se quiere el veredicto, la
respuesta esperada:

```json
{"question": "…", "expected_answer": "355552.50", "max_new_tokens": 2048}
```

Solo `question` es obligatorio. `max_new_tokens` vale 2.048 por defecto, la misma longitud con la
que se midió el 47,3 %; con menos se cortan más respuestas.

### 2.1. Arrancarla

**En la DGX** (lo más rápido, 30-40 tokens/s). Comprobar antes que la GPU está libre:

```bash
cd ~/clusters/dgx/dgm-arca
pgrep -af "python -m (rlm|tool_use)"     # no debe devolver nada
bash scripts/serve_dgx.sh                # espera, calienta el modelo y escribe "API lista"
```

La primera petición tarda unos 20 s más porque carga el modelo; `serve_dgx.sh` ya la hace.

**Fuera de la DGX** (portátil con NVIDIA y Docker, o Mac con MLX): pasos en
[`docs/servir_api.md`](../servir_api.md). Para exponerla con la URL pública de ngrok, también ahí.

### 2.2. Preguntar

Desde el navegador: `http://localhost:8000/docs` → **POST /reasoning** → *Try it out* → pegar
el JSON → *Execute*. Desde la terminal:

```bash
curl -s -X POST http://localhost:8000/reasoning -H "Content-Type: application/json" -d '{
  "question": "El piso generaría 19.770 € netos al año. Quiero un 7 % neto. Impuesto de transmisiones: 8 % sobre el precio. Otros gastos de compra: 11.800 €. ¿Hasta qué precio de compra me sale la operación? Indica la cifra en euros con dos decimales.",
  "expected_answer": "250582.01"
}' | python3 -m json.tool
```

Con la URL de ngrok, lo mismo cambiando `http://localhost:8000` por la URL. `GET /health` dice si
la fase 1 está `ready`.

### 2.3. Qué devuelve

| Campo | Qué es |
|---|---|
| `thinking` | El razonamiento, lo que hay entre `<think>` y `</think>` (en inglés: el profesor razonaba en inglés). |
| `answer` | Lo que hay entre `<answer>` y `</answer>`, por ejemplo `250582.01 €`. Si falta la etiqueta, lo que venga tras `</think>`. |
| `raw` | La salida completa, sin tocar. |
| `has_valid_format` | `true` si la salida es exactamente `<think>…</think><answer>…</answer>`. Falso casi siempre significa que se cortó a los 2.048 tokens (pasa en el 6 % del test). |
| `verifier` | Solo si se mandó `expected_answer`: `is_correct`, `predicted` (la cifra extraída), `expected` y `detail`. |
| `tokens_generated` | Tokens generados (unos 900 de media en el test). |
| `model` | `Qwen/Qwen3-1.7B+grpo2_lora`. |

**Cuándo `is_correct` es verdadero** (`EuroVerifier`, [`rlm/verifier.py`](../../rlm/verifier.py)):
- acepta `250.582,01 €`, `250582.01`, `250,582.01 euros` o `5,74 %`;
- la respuesta debe contener **una sola cifra distinta**: "entre 4,2 y 4,4 %" es incorrecto
  aunque el valor esté en el rango;
- tolerancia de 0,01 + 0,05 % del valor esperado (unos 125 € en 250.000 €).

Es el mismo verificador que usa `rlm/evaluate.py`, así que `is_correct` de la API coincide con lo
que cuenta la evaluación.

## 3. Desde la terminal, sin API

Útil para mirar una pregunta suelta sin levantar el servidor. Necesita la GPU libre (o mucha
paciencia en CPU):

```bash
source smoke/dgx_env.sh
ARCA_RLM_ADAPTER=rlm/weights/grpo2_lora ARCA_RLM_VERIFIER=euro \
    uv run python -m rlm.inference "Invierto 200.000 € en total en un piso y financio 105.000 € con una hipoteca a 15 años al 2,75 % fijo. El piso genera 9.840 € netos al año antes de la hipoteca. ¿Qué rentabilidad obtengo sobre el dinero que pongo yo (cash-on-cash)? Da el resultado en %, con dos decimales."
```

Imprime el mismo JSON que la API, pero sin veredicto (esta forma no recibe la respuesta
esperada). El modelo base se lee de `adapter_config.json`; sin `ARCA_RLM_ADAPTER` responde
el modelo base sin entrenar, lo que sirve para comparar.

## 4. Unas cuantas preguntas del test contra la API

Para probar la API como lo hará el profesor: elegir problemas del test, mandarlos con su respuesta
y contar aciertos. Con la API arrancada:

```bash
python3 - <<'EOF'
import json, random, urllib.request
URL = "http://localhost:8000/reasoning"          # o la URL de ngrok
rows = [json.loads(l) for l in open("rlm/data/test.jsonl")]
random.seed(0)
sample = random.sample(rows, 6)                  # una muestra al azar
hits = 0
for r in sample:
    body = json.dumps({"question": r["question"], "expected_answer": r["answer"]}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=600))
    ok = out["verifier"]["is_correct"]
    hits += ok
    print(f'{r["family"]:17} esperado {r["answer"]:>10}  modelo {out["verifier"]["predicted"]!s:>10}  '
          f'{"OK" if ok else "--"}  formato={out["has_valid_format"]}  {out["tokens_generated"]} tokens')
print(f"{hits}/{len(sample)} correctas")
EOF
```

Cada pregunta tarda 20-60 s en la DGX. Con 6 preguntas la cifra es solo orientativa: el 47,3 %
sale de las 300.

## 5. La evaluación completa (las cifras de los informes)

Para reproducir el 47,3 % hay que pasar los 300 problemas con `rlm/evaluate.py`: greedy, 2.048
tokens, lotes de 16. Tarda unos 70 min en la MIG y necesita la GPU entera (parar la API antes):

```bash
source smoke/dgx_env.sh
pgrep -af "python -m (rlm|tool_use)"     # vacío
PYTHONUNBUFFERED=1 nohup uv run python -m rlm.evaluate --data rlm/data/test.jsonl \
    --model Qwen/Qwen3-1.7B --adapters grpo2=rlm/weights/grpo2_lora \
    --max-new-tokens 2048 --out reports/fase1/eval_grpo2_17b_2048.json \
    > logs/fase1/eval_grpo2.log 2>&1 &
tail -f logs/fase1/eval_grpo2.log
```

Variantes:
- **Comparar modelos** en una pasada: `--adapters base=none sft3=rlm/weights/sft3_lora grpo2=rlm/weights/grpo2_lora`.
- **Fuera de distribución**: `--data rlm/data/test_ood.jsonl` (o `scripts/fase1/eval_ood.sh`).
- **Prueba rápida**: `--n-examples 30`.
- **Curvas de GRPO**: `uv run python -m rlm.evaluate --history rlm/weights/grpo2_lora/checkpoint-400/trainer_state.json --mark 250`.

El JSON guarda, por modelo, cada respuesta (`question`, `family`, `expected`, `raw`,
`predicted`, `is_correct`, `has_valid_format`, `n_tokens`, `truncated`) y un resumen. Las cifras
del resumen y de los informes ya guardados están en [resultados.md](resultados.md). Para no
volver a ejecutar nada, basta con leer esos JSON:

```bash
python3 -c "
import json; rows = json.load(open('reports/fase1/eval_grpo2_17b_2048.json'))['grpo2']['rows']
print(sum(r['is_correct'] for r in rows), '/', len(rows))
fallos = [r for r in rows if r['family'] == 'irpf_rental' and not r['is_correct']]
print(fallos[0]['question']); print(fallos[0]['raw'][-600:])"
```

## 6. Probar el código sin GPU

Los tests de la fase 1 corren en CPU en segundos y no cargan ningún modelo:

```bash
uv run pytest -q tests/test_realestate_rules.py tests/test_realestate_problems.py \
    tests/test_verifier.py tests/test_rewards.py tests/test_realestate_rewards.py \
    tests/test_grpo_step.py
```

Para probar un cambio en `distill.py`, `train_sft.py`, `train_grpo.py` o `evaluate.py` sin
ocupar la GPU, se usa un modelo diminuto en CPU, como en la prueba del 29/09:

```bash
CUDA_VISIBLE_DEVICES="" uv run python -m rlm.evaluate --data rlm/data/test.jsonl \
    --model HuggingFaceTB/SmolLM2-135M-Instruct --adapters base=none --n-examples 3 \
    --max-new-tokens 16 --out /tmp/prueba_eval.json
```

Acierta 0, como es de esperar: solo comprueba que el código corre de principio a fin.

## 7. Qué esperar (y dónde falla)

- Va bien en coste de adquisición (92 %, obra nueva incluida), rentabilidad neta (68 %) y renta
  legal (60 %).
- En `max_price` plantea bien la ecuación casi siempre pero falla la división: 49 de 49
  respuestas terminadas quedan a menos del 1 %, solo 22 dentro de la tolerancia.
- `cash_on_cash` (16 %) falla al calcular a mano la potencia de la cuota de la hipoteca.
- `irpf_rental` (4 %) elige mal la reducción del art. 23.2 (aplica el 70 % casi por defecto).
- Con preguntas de reglas combinadas que no vio al entrenar (OOD) baja al 20,7 %.

El detalle de cada fallo, con ejemplos, está en [analisis_fallos_fase1.md](analisis_fallos_fase1.md).
La aritmética que falla es lo que resuelve la calculadora de la fase 2 (`POST /tools`).
