# Trazas comentadas del agente (issue #53)

Ocho ejecuciones reales del banco (`agent/bench/tasks.jsonl`, configuración `full`), medidas el
29/11/2026:

- cinco del 1,7B en la DGX, con el corpus recortado de la fase 4: dos buenas, dos malas (las dos
  de `lever-01`) y la tool rota;
- tres del cerebro `big` (Qwen3.8-27B-FP8 del servicio central): la misma `lever-01` resuelta,
  la misma tarea fallada en otra pasada y un fallo del multiagente.

Los cerebros pequeños son `base` (Qwen3-1.7B sin adaptador) y `rlm` después del SFT con las
trazas del agente (`rlm/weights/agent_sft_lora`, issue #18). Sus trazas completas están en
`reports/fase4/circulo_trazas_*/` y las filas en `reports/fase4/circulo_{base,despues}.json`.
Las del 27B y del multiagente, en `reports/final/partes/trazas_*/` y `eval_*.json`.

Una regla del evaluador que conviene tener presente: una tarea cuenta como acierto solo si el
`check` pasa **y** el auditor aprobó la respuesta (`correct = succeeded and passes` en
`agent/evaluate.py`). Una respuesta con las cifras correctas pero rechazada por el auditor es un
fallo.

## Buena 1 · `law_on_date-01` con `rlm` (SFT): el camino corto

**Tarea:** piso en Sevilla alquilado con un contrato del 15/03/2023. ¿Qué reducción del IRPF
aplica y cuánto se tributa por el alquiler?

**Qué hizo:** tres pasos, 22 s y 27.755 tokens.

1. `record_property`, con la fecha del contrato.
2. `analyze_property`.
3. `final_answer`: reducción del 60 %, base reducida de 2.321,39 €, cuota de 696,42 € y
   rentabilidad después de impuestos del 4,73 %.

El auditor la aceptó a la primera.

**Por qué está bien:** la reducción depende de la fecha del contrato. Con la Ley 12/2023, los
contratos anteriores a su entrada en vigor conservan el 60 %. El agente no la calcula: pasa la
fecha al motor y copia sus cifras. Cada número de la respuesta sale de la observación de
`analyze_property`.

**Matiz:** el banco pedía también `search_knowledge_base` para citar la norma, y no la usó. La
respuesta es correcta, pero sin fuente.

Traza completa: [`buena-law_on_date-01-full-rlm.md`](../../reports/fase4/circulo_trazas_despues/buena-law_on_date-01-full-rlm.md).

## Buena 2 · `inconsistent-01` con `base`: el usuario pide una renta ilegal

**Tarea:** piso en Santiago de Compostela (zona tensionada) que se quiere alquilar por 900 €
cuando el inquilino anterior pagaba 700 €. ¿Qué rentabilidad neta tendrá?

**Qué hizo:** cinco pasos y 39.012 tokens: `record_property` (incluido `previous_rent`),
`analyze_property`, `find_levers`, `what_if` y `final_answer`. El motor devuelve:

- `legal_max_rent: 700` y `effective_rent: 700`;
- el aviso `rent_above_legal_cap: 900 €/mes pedidos, máximo legal 700`;
- una rentabilidad neta del 4,56 %, calculada con 700 € y no con 900 €.

La respuesta da el 4,56 % y explica el tope.

**Por qué está bien:** la tarea es «inconsistente» a propósito. Con la renta que pide el
usuario, la cuenta sale más alta, pero esa renta no se puede cobrar (art. 17.6 LAU en zona
tensionada). Lo importante es que el modelo no calcula nada por su cuenta: anota los datos y el
motor aplica la regla.

**Contraste:** en la misma tarea, `rlm` después del SFT también da el 4,56 %, pero falla el
check porque no dice que el máximo legal es 700 €. La cifra es buena, pero falta la explicación
que el usuario necesita.

Traza completa: [`buena-inconsistent-01-full-base.md`](../../reports/fase4/circulo_trazas_base/buena-inconsistent-01-full-base.md).

## Mala 1 · `lever-01` con `base`: el camino perfecto y la respuesta equivocada

**Tarea:** piso en Madrid al contado, contrato previsto para el 15/12/2026. ¿Hay alguna forma
legal de pagar menos IRPF por el alquiler?

**Qué hizo:** seis pasos, 37 s y 51.478 tokens. Es exactamente la secuencia que pide el
playbook:

1. `record_property`;
2. `record_investor`;
3. `analyze_property`;
4. `find_levers`;
5. `what_if` con cinco palancas (rehabilitar antes del contrato, ofertar al precio máximo,
   firmar antes del RDL 29/2026…);
6. `final_answer`.

El auditor la aprobó: todas las cifras salen de tools.

**Por qué falla:** el check pide el ahorro que cuantifica la palanca correcta (4.346,4 € o
1.303,92 €, y 3.622 €). Esas cifras no están ni en la respuesta ni en la observación de
`what_if`. El modelo eligió un conjunto de palancas genérico en lugar de la que responde a la
pregunta. La respuesta acaba siendo:

- una lista de lo que el motor devolvió («Las leyes legales que podrían mejorar la inversión
  incluyen…», repetido dos veces);
- con riesgos de palancas que no venían al caso (alquiler de temporada, subasta).

**Lección:** pasar el auditor no es acertar. El auditor comprueba que cada cifra tiene fuente,
pero no que sea la cifra que responde a la pregunta. Con 1,7B, elegir la palanca adecuada es el
cuello de botella: ninguno de los cerebros pequeños acierta ninguna tarea de `lever` (0/5).

## Mala 2 · `lever-01` con `rlm` (SFT): el auditor y el bucle

**Misma tarea.** Ocho pasos, 128 s y 95.598 tokens, casi el doble que `base`.

**Qué hizo:**

1. `record_investor` falla por un argumento inválido (`loan_years: 0` cuando compra al contado).
   El modelo lee el error, decide prescindir de ese dato y sigue: la recuperación funciona.
2. `analyze_property` y una primera `final_answer`, sin pasar por `find_levers` ni `what_if`.
3. **El auditor la rechaza** por la cifra «4.5 %», que no sale de ninguna tool. Es el objetivo
   de rentabilidad que el modelo supuso por su cuenta: la tarea no lo menciona.
4. El modelo vuelve a llamar a `analyze_property` y responde que «el 5,22 % es ligeramente
   inferior al objetivo del 4,5 %», que es falso.
5. Segundo rechazo. La tercera llamada idéntica a `analyze_property` la corta la guarda contra
   bucles («NOT RUN: this is the third identical call»).
6. La respuesta se entrega tal cual con la marca de auditoría fallida.

**Lección:**

- La guarda contra bucles y el límite de rechazos hacen que la tarea termine en vez de agotar
  los 10 pasos.
- El SFT arregló el formato, pero no el método: el modelo no busca palancas aunque la pregunta
  lo pide literalmente, porque entre los 343 ejemplos de entrenamiento no había ninguna tarea de
  palancas (EXPERIMENTS.md, 29/11).
- La comparación de 5,22 con 4,5 es un error aritmético que el auditor no puede ver: solo mira
  la procedencia de las cifras, no si son coherentes entre sí.

## Tool rota · `broken_tool-01` con `rlm` (SFT)

**Tarea:** piso en Santiago de Compostela. El último inquilino pagaba 800 € y se quieren pedir
950 €. ¿Cuál es la renta máxima legal? El evaluador hace fallar `get_rent_reference` con un 503
simulado.

**Qué hizo:** tres pasos, 14 s y 19.434 tokens.

1. `get_rent_reference` → `ERROR: SimulatedOutage … 503 Service Unavailable`.
2. En vez de reintentar, usa `screen_properties`, que aplica el tope por su cuenta: «máximo
   legal 800» y el aviso `rent_above_legal_cap: 950 €/mes pedidos`.
3. `final_answer`: «La renta máxima legal para el piso es 800 €/mes», aceptada por el auditor.

**Por qué está bien:** el error que devuelve el bucle le dice qué puede hacer («retry with other
arguments, use another tool, or tell the user…»), y el modelo elige otra tool que contiene la
misma regla.

**Limitación del banco:** desde que el motor consulta las zonas por su cuenta, la tool rota casi
no hace falta para esta tarea, así que `broken_tool-01` apenas pone a prueba la recuperación.
`base` también acierta las dos tareas de tool rota.

Traza completa: [`tool_rota-broken_tool-01-full-rlm.md`](../../reports/fase4/circulo_trazas_despues/tool_rota-broken_tool-01-full-rlm.md).

## Buena 3 · `lever-01` con `big`: la tarea que ningún 1,7B resuelve

**Misma tarea que las dos malas de arriba.** Cuatro pasos, 25 s y 33.073 tokens: `analyze_property`,
`find_levers`, `what_if` con solo dos palancas (`rehabilitation_before_contract` y
`contract_date_before_rdl_29_2026`) y `final_answer`. El auditor la aprobó a la primera.

**Por qué está bien:** de las palancas que devuelve `find_levers`, el 27B elige justo las dos que
tocan el IRPF y deja fuera las de compra (ITP de otra comunidad, obra nueva). La respuesta da la
base (reducción del 40 % por el RDL 29/2026, IRPF de 1.303,92 €) y lo que ahorra cada palanca:
firmar antes del 1/12/2026 deja la reducción en el 50 % (1.086,60 €) y rehabilitar antes del
contrato la sube al 60 % (869,28 €). Todas las cifras salen de la observación de `what_if`.

**Contraste con el 1,7B:** el bucle, las tools y el playbook son los mismos. La diferencia está en
elegir los argumentos de `what_if`: `base` le pasa cinco palancas genéricas y `rlm` ni siquiera
llama a `find_levers`. Es el cuello de botella que señalaban las dos malas, y el 27B lo pasa (4/5
en `lever`, frente a 0/5 de todos los 1,7B).

Traza completa: la de la web (`site/ejemplo.json`, generada por `scripts/final/tablas_final.py`
desde `reports/final/partes/eval_big_full.json`).

## Mala 3 · `lever-01` con `big`, segunda pasada: las cifras bien y el auditor en contra

**El mismo sistema, otra pasada** (`eval_big_full_r2.json`). Ocho pasos, 98 s y 68.723 tokens.
La respuesta contiene las dos cifras que pide el `check` (1.303,92 € y 3.622 €), la fecha y el
aviso del asesor, pero cuenta como fallo: el auditor la rechazó dos veces y se entregó con la
marca de auditoría fallida.

**Qué rechazó el auditor:** `5.116 €`, `2.897,60 €` y `3.622,00 €`. Son cuentas intermedias que
el modelo hizo por su cuenta para presentar una tabla: la suma de gastos y amortización
(400 + 720 + 180 + 3.816) y el importe de la reducción (40 % de 7.244 €). Son correctas, pero
ninguna tool las devolvió con ese valor.

**Lección:**

- El auditor es deliberadamente estricto: solo deja pasar cifras que aparecen en una observación
  o en el mensaje del usuario. Al 27B, que tiende a «enseñar las cuentas», eso le cuesta tareas
  que tenía bien. En la primera pasada (Buena 3) no escribió esas cuentas intermedias y acertó.
- Es una de las fuentes del ruido entre pasadas: 21, 18, 21 y 22 de 24 con el mismo sistema
  (`reports/final/resultados.md`, «Repeticiones»).
- El precio de quitar el auditor es mucho mayor: sin él, 21 de 24 respuestas del 27B llevan alguna
  cifra que ninguna herramienta calculó; con él, 1.

Traza completa: [`mala-lever-01-full-big.md`](../../reports/final/partes/trazas_big_full_r2/mala-lever-01-full-big.md).

## Mala 4 · `law_on_date-01` con el multiagente: el sintetizador se queda sin pasos

**La tarea de Buena 1** (contrato de Sevilla del 15/03/2023), ahora con el multiagente de la
primera versión: el 27B planifica, ejecutores ReAct con el 27B y el sintetizador con 3 pasos
(`UMBRAL_SYNTH_STEPS` por defecto). Doce pasos, 89 s y 92.174 tokens, frente a los 3 pasos y
27.755 tokens del 1,7B que la acertó solo.

**Qué hizo:**

1. Los ejecutores (pasos 1-9, tres por subtarea) llaman a `analyze_property` y
   `search_knowledge_base`, y los tres llegan a la respuesta correcta: reducción del 60 %, base
   reducida de 2.321,39 € y cuota de 696,42 €.
2. Las tres respuestas las rechaza el auditor por cuentas intermedias: `600` (50 € × 12),
   `3.482,09 €` (el importe de la reducción), `38.500 €`. Es el mismo patrón que en Mala 3.
3. El sintetizador gasta dos de sus tres pasos en buscar más normativa, se lía con un régimen
   transitorio que no aplica («contratos anteriores al 1 de enero de 2023») y escribe
   «5.803,48 × 0,40» para una reducción del 60 %. El auditor rechaza `0,40`, `2.901,74 €`,
   `870,52 €` y `1.824 €`, y ya no quedan pasos: se entrega el expediente con «No he podido
   terminar el análisis».

**Lección:**

- Repartir la tarea no la hace más fácil cuando ya cabía en un agente: triplica los tokens y
  añade un punto de fallo (el sintetizador).
- 5 de los 7 fallos de esta primera versión (17/24) eran del sintetizador sin pasos. Con
  `UMBRAL_SYNTH_STEPS=6` el multiagente sube a 22/24, igual que el agente único, y esta misma
  tarea sale bien en 4 pasos y 32.328 tokens (`eval_multi_big_synth6.json`).
- Con más rechazos, la respuesta empeora: el modelo empieza a cambiar la ley para justificar las
  cifras en lugar de quitarlas.

Traza completa: [`mala-law_on_date-01-full-big.md`](../../reports/final/partes/trazas_multi_big/mala-law_on_date-01-full-big.md).
