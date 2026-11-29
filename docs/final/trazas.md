# Trazas comentadas del agente (issue #53)

Cinco ejecuciones reales del banco de la fase 4 (`agent/bench/tasks.jsonl`, configuración `full`),
medidas el 29/11/2026 en la DGX con el corpus recortado de fase4:

- dos buenas;
- dos malas, las dos de `lever-01`;
- la tool rota.

Los cerebros son `base` (Qwen3-1.7B sin adaptador) y `rlm` después del SFT con las trazas del
agente (`rlm/weights/agent_sft_lora`, issue #18). Las trazas completas están en
`reports/fase4/circulo_trazas_*/` y las filas en `reports/fase4/circulo_{base,despues}.json`.

> ⟦pendiente⟧ Cuando estén las evaluaciones de la entrega final (`big`, multiagente), cambiar
> o añadir trazas de esos cerebros.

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
