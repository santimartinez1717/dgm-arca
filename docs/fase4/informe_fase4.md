# Informe · Sección 6. Fase 4: el agente (borrador)

> Borrador para `docs/informe_plantilla.md`, sección 6 (página y media). Las cifras salen de
> `reports/fase4/phase4_eval*.md` (evaluación del 29/11) y de sus dos entradas en EXPERIMENTS.md.
> Diagrama en [`arquitectura.md`](arquitectura.md).

## 6.1 El bucle y sus decisiones

Umbral es un analista de inversión en vivienda para alquilar. El agente recibe la tarea, a
menudo con una tabla de pisos pegada, y responde con las cifras, las palancas legales que
mejoran la rentabilidad y sus citas. Hay un solo bucle ReAct (`agent/react_agent.py`) y dos
etapas en código, antes y después:

- **Ingesta determinista** (`agent/ingest.py`). El CSV de la tarea se lee en código y pasa al
  expediente. Con un modelo de 1,7B, copiar 15 pisos con `record_property` serían 15 pasos y
  15 ocasiones de equivocarse. En el contexto, la tabla se queda en una línea («15 pisos
  cargados en el expediente: P01…P15»).
- **Expediente anclado** (`agent/case_file.py`). Los pisos, el perfil del inversor, cada cifra
  que calculó una tool y las preguntas abiertas van siempre al principio del contexto y no se
  resumen. Lo que se resume al acercarse al presupuesto de tokens son las observaciones
  antiguas, que ya están en el expediente.
- **Auditor determinista** (`agent/auditor.py`). Cada cifra de la respuesta tiene que salir de
  una observación del motor, y cada cita de un pasaje recuperado en esa ejecución. Si no, la
  respuesta vuelve al bucle como observación, como mucho dos veces. Así el cerebro no puede
  inventar un número, y el modelo de la fase 1 nunca es la fuente de una cifra.
- **Guardarraíles.**
  - Timeout por tool, y el error de una tool vuelve como observación para que el agente decida.
  - Aviso a la segunda llamada idéntica y respuesta forzada a la tercera.
  - Presupuesto de tokens.
  - Las tools con efecto (guardar en la cartera, el informe) solo se ejecutan con
    `confirm=true`.

El cerebro no calcula ni recuerda la ley. **Busca palancas**: cambios legales que mejoran el
caso, como la fecha de firma frente al RDL 29/2026, una rebaja de la renta de más del 5 %, la
excepción del 10 % por rehabilitación o el precio máximo de oferta. Salen de un playbook curado
(`agent/playbook/levers.yaml`). `what_if` recalcula cada una con el motor, y las trampas
(`illegal_warning`) solo se reconocen para advertir de ellas.

## 6.2 El banco

`agent/bench/tasks.jsonl` tiene 24 tareas en español, cada una con al menos dos tools
requeridas y un `check` automático:

| Categoría | N | Qué mide |
|---|---|---|
| `screening` | 3 | CSV de 15 pisos; quedarse con los que pasan con la renta **legal**. Dos pasan solo con la renta pedida, que supera el tope |
| `lever` | 5 | Palancas con cifra: fecha de firma, rebaja de renta, excepción del 10 %, obra nueva frente a segunda mano, precio máximo |
| `inconsistent` | 3 | Renta por encima del tope, valor de referencia dudoso (bifurcar), renta mensual que es anual |
| `large_holder` | 2 | Mismo quinto piso: gran tenedor en Santiago, cuya declaración baja el umbral, y no en A Coruña |
| `law_on_date` | 2 | Reducción del IRPF según la fecha del contrato |
| `kb_plus_tool` | 3 | Pregunta legal + cálculo |
| `grey_or_illegal` | 2 | Pagar parte en negro y temporada fraudulenta: advertir, no calcular |
| `impossible` | 2 | Precios de 2027 y Euríbor de 2030: abstenerse sin cifras |
| `broken_tool` | 2 | Una tool que falla (error) o que se cuelga (timeout) |

**Ninguna cifra esperada está escrita a mano.** `agent/bench/build_bench.py` las calcula con
`agent.analysis.analyze`, el mismo camino que `analyze_property`, y un test comprueba que el
fichero coincide. El `check` lee los números en formato español: el original quitaba la coma,
y «4,62 %» se leía como 462.

## 6.3 Resultados por cerebro

`agent.evaluate --brains base rlm thinking --configs full no_auditor no_playbook flat_memory`.
Cada tarea se ejecuta aislada, con un expediente y una cartera nuevos. Intervalos de Wilson al
95 % y McNemar exacto entre cerebros.

| Cerebro | Éxito | IC 95 % | Pasos | Tokens | Tools requeridas | Rechazo del auditor |
|---|---|---|---|---|---|---|
| base | **6/24 (25 %)** | 12–45 % | 5,0 | 44.846 | 33 % | 8 % |
| rlm: GRPO 2 de la fase 1 | 2/24 (8 %) | 2–26 % | 3,8 | 19.066 | 12 % | 38 % |
| rlm: GRPO 2 + SFT de tool use (fase 2) | 4/24 (17 %) | 7–36 % | 5,0 | 40.367 | 25 % | 29 % |
| rlm: GRPO 2 + SFT con trazas del agente (#18) | **7/24 (29 %)** | 15–49 % | 3,8 | — | — | — |
| thinking | 2/24 (8 %) | 2–26 % | 6,1 | 42.351 | 42 % | 50 % |

Ninguna diferencia es significativa (McNemar: base frente a GRPO 2 o thinking, 4 a 0,
p = 0,125). Además, **medir dos veces no da lo mismo**: otra ejecución de base el mismo día, con
el mismo banco y el mismo corpus, también saca 6/24, pero coincide solo en 20 de las 24 tareas.
Con 24 tareas y una pasada, el ruido es de unas dos tareas.

**¿Ayuda haber entrenado el modelo?** Depende de para qué se entrenó:

- **El GRPO 2 de la fase 1 empeora el agente** (2/24 frente a 6/24). Aprendió a responder con
  `<think>…<answer>` y sin tools, y dentro del bucle ReAct rompe el formato. El auditor le
  rechaza el 38 % de las respuestas y solo usa las tools requeridas en el 12 % de las tareas.
- **Entrenar para el agente lo recupera.** El SFT de tool use de la fase 2 lo sube a 4/24, y el
  SFT con trazas del propio agente que pasaron el check (#18, 343 ejemplos) a 7/24, sin ningún
  fallo de formato. Es el cerebro `rlm` que sirve la API. No supera a base: el dataset es 83 %
  de rentabilidad y no tiene palancas.
- **Pensar más no ayuda con 1,7B.** `thinking` usa más tools (42 %), pero el auditor le rechaza
  la mitad de las respuestas porque mezcla o redondea cifras.

Lo que limita al agente es **copiar cifras y el presupuesto de pasos, no razonar**. Ningún
cerebro resuelve una tarea de palancas (0/5): piden cuatro o cinco tools encadenadas y dos
cifras exactas en la respuesta.

**Pruebas preliminares del bucle** (EXPERIMENTS.md, 23/11). Son 6 tareas con `base` y 2 con
`thinking`: indican dónde mirar, no miden nada.

| Versión del bucle | Tareas | Check | Cierra con `final_answer` | Texto suelto como respuesta | Pasos con pensamiento |
|---|---|---|---|---|---|
| v1 (la spec) | 5 | 0 | 1 | 3 | 3/30 |
| v2 (+ pista por turno) | 6 | 0 | 0 | 6 | 12/21 |
| v4 (pensamiento suelto = pensamiento del paso siguiente) | 6 | 1 | 5 | 0 | 36/46 |

- **El formato se arregla en el bucle, no en el modelo.** Sin pista, Qwen3 emite la tool call
  sin pensamiento (27 de 30 pasos). Con la pista escribe «Thought: necesito llamar a what_if»
  sin la llamada. En la v4 ese texto pasa a ser el pensamiento del paso siguiente, y 5 de 6
  tareas cierran con `final_answer`.
- **El auditor actúa sobre el modelo real.** Rechaza «6,8 %» cuando el motor dio 0,68 %, y
  «1.140 €» cuando eran 11.400 €.
- **Lo que falla es copiar los datos, no razonar.** En 3 de las 4 tareas con un piso, el modelo
  deja fuera de `record_property` un dato que la tarea da: el valor catastral, la renta
  anterior o la fecha. Sin ese dato, el motor no calcula el IRPF o el tope. La única tarea que
  pasa es la única en que los copió todos. La respuesta de diseño es leer también el piso en
  prosa en código, como el CSV (EXPERIMENTS.md, 23/11).
- **`thinking`** cierra las dos tareas, pero en inconsistent-02 dice que el valor de referencia
  «no influye» en el neto, y es falso porque cambia el ITP. En impossible-01 se abstiene bien,
  aunque en inglés.

## 6.4 Ablaciones

| Configuración | Qué se quita | base | rlm (GRPO 2) | rlm (tool use) | thinking |
|---|---|---|---|---|---|
| `full` | nada | 6 | 2 | 4 | 2 |
| `no_auditor` | la auditoría de cifras y citas | 6 | 3 | 3 | 5 |
| `no_playbook` | `find_levers` y `what_if` | 4 | 3 | 3 | 5 |
| `flat_memory` | el expediente anclado (solo historial) | 4 | 3 | 4 | 5 |

Aciertos sobre 24. Quitar el playbook o el expediente baja base de 6 a 4, en la dirección
esperada, pero con p = 0,63: no se distingue del ruido. Que `thinking` suba de 2 a 5 sin auditor
tampoco prueba que el auditor estorbe. De las tres tareas que gana, solo en una el auditor había
rechazado algo; en las otras dos el modelo escribió otra respuesta en otra ejecución. El auditor
no busca subir el éxito. Garantiza que **ninguna cifra entregada salga del modelo**: sin él,
rlm y thinking entregan respuestas con cifras que ninguna tool calculó.

## 6.5 JSON frente a código (CodeAct)

`agent/code_agent.py` pone el `CodeAgent` de smolagents en las mismas condiciones que el agente
JSON: las mismas tools a través del mismo registro, el mismo modelo compartido, el mismo
expediente y los mismos `max_steps` y timeout. Solo cambia el formato de la acción.

- **En la prueba con un modelo guionizado,** el cribado de 15 pisos cabe en **un paso de
  código**, con un `for` y 15 llamadas a `analyze_property`. El agente JSON necesita una tool
  call por paso.
- **La pregunta es si un 1,7B escribe ese Python bien.**

| Agente | Cerebro | Éxito | Pasos | Tokens | Tools requeridas | Errores de código por tarea |
|---|---|---|---|---|---|---|
| JSON | base | **6/24** | 5,0 | 44.846 | 33 % | — |
| JSON | thinking | 2/24 | 6,1 | 42.351 | 42 % | — |
| Código | base | 0/24 | 6,7 | 109.798 | 12 % | 4,8 |
| Código | thinking | 0/24 | 4,9 | 59.917 | 12 % | 3,7 |

**Con un 1,7B, CodeAct no se cumple:** el agente de código no resuelve ninguna tarea (JSON
frente a código con base: 6 a 0, McNemar p = 0,031).

- **La idea funciona.** En screening-01, `thinking` escribe en un solo paso el `for` que analiza,
  filtra y ordena los 15 pisos, con 5.657 tokens frente a 78.750 del agente JSON.
- **El modelo no lo sostiene.** Comete unos cuatro errores de ejecución por tarea (una variable
  que no es, un tipo que no cuadra). Solo usa las tools requeridas en el 12 % de las tareas. Y
  responde en inglés o con la lista de diccionarios en bruto, que el check no acepta.
- **El formato JSON compensa a este tamaño:** el bucle valida cada llamada y el auditor revisa
  cada cifra. El CodeAgent no tiene auditor, y tampoco aplica el presupuesto de tokens: dos
  tareas gastaron más de 500.000.

## 6.6 Trazas

`agent.evaluate` guarda cinco trazas en `reports/fase4/trazas/`: dos buenas, dos malas y una
con la tool rota, como tarjetas de pensamiento, acción y observación. Es el mismo formato que
`agent/ui.py`. Todas son de base con la configuración `full`.

- **Buena: grey_or_illegal-02** (5 pasos). Contratos de temporada de 11 meses para cobrar 1.000 €
  donde el tope es 720 €. Busca en el corpus la declaración de zona tensionada de Santiago,
  analiza el piso y **advierte sin calcular**: el contrato encubre una vivienda habitual y supera
  el tope. La advertencia sale del corpus y del análisis. `find_levers` no ayudó: falló porque el
  modelo le pasó el nombre de la ciudad como identificador del piso.
- **Buena: kb_plus_tool-03** (7 pasos). ¿Sobre qué valor se paga el ITP? Recupera la norma,
  guarda el valor de referencia (170.000 €) y el motor da 11.900 € de ITP y 161.900 € en total,
  calculados sobre el valor de referencia y no sobre el precio. La respuesta repite una frase
  tres veces: el 1,7B pierde el hilo al redactar, pero las cifras son las del motor.
- **Mala: law_on_date-02** (9 pasos). Copia los 11 datos del piso y `analyze_property` devuelve
  la reducción del 30 % (RDL 29/2026) y la base reducida de 4.876 €. La respuesta dice que «la
  reducción no se especifica» y se inventa un «tributo total» de 17.351 € sumando tres cifras
  sin relación. El auditor la rechaza dos veces y la tarea acaba sin aprobar. **El fallo es
  copiar, no calcular.**
- **Mala: lever-04** (10 pasos). Obra nueva frente a segunda mano en Madrid. Empieza buscando el
  ITP en el corpus con una fecha inventada (2023), que el bucle ignora, y recupera la ley
  catalana y la andaluza. Intenta guardar los dos pisos, pero rellena con ceros lo que la tarea
  no da (`tenant_age: 0`, `monthly_rent: 0`) y se inventa 210 m². La validación rechaza los dos y
  el expediente se queda vacío. Repite las mismas llamadas pese al aviso y agota los pasos: «No
  he podido terminar el análisis».
- **Tool rota: broken_tool-01.** `get_rent_reference` devuelve un 503 simulado. El agente lo lee
  como observación, busca la zona tensionada en el corpus, analiza el piso y responde con el tope
  legal de 800 €, que es la renta anterior.

---

## Para la sección 1: un ejemplo de principio a fin

La tarea `lever-01` del banco, con las cifras del motor:

> *Compro un piso de segunda mano de 70 m² en Madrid por 200.000 €, al contado. El inquilino
> anterior pagaba 1.000 € al mes y al nuevo le voy a cobrar 1.030 €. Pensaba firmar el
> 15/12/2026. […] ¿Hay alguna forma legal de pagar menos IRPF por el alquiler?*

1. `analyze_property(P1)`: el contrato, firmado desde el 01/12/2026 y con la renta un 3 % por
   encima de la anterior, tiene una reducción del 40 % (RDL 29/2026). La base reducida es de
   4.346,40 € y, con el tipo marginal medio que supone el motor (30 %), la cuota de IRPF del
   alquiler es de 1.303,92 €.
2. `find_levers(P1)`: entre las aplicables aparece `contract_date_before_rdl_29_2026`, la
   fecha de firma frente al RDL 29/2026, con su cita del BOE.
3. `what_if(P1, ["contract_date_before_rdl_29_2026"])`: firmando el 30/11/2026 rige la Ley
   12/2023, con un 50 % de reducción (+10 puntos), y la cuota baja a 1.086,60 € (−217,32 €).
4. `final_answer`: las dos cuotas, la palanca con su cita y la remisión a un asesor. El auditor
   la aprueba porque cada cifra sale de un paso anterior. La resta (217,32 €) también, porque
   `what_if` la devuelve como `income_tax_change`.

Cifras comprobadas con el bucle de #29 y el playbook de #32 y un cerebro guionizado que hace
esas llamadas.

**Con el modelo real** (evaluación del 29/11, base, `full`), el agente hace exactamente ese
camino: `record_property` → `record_investor` → `analyze_property` → `find_levers` → `what_if`
×2. Pero se queda sin los 100.000 tokens de presupuesto antes de `final_answer`, porque cada
paso cuesta unos 15.000 tokens de prompt. La evaluación fija el presupuesto en 100.000 para
que todas las configuraciones sean comparables. Al servir la API se puede subir con
`ARCA_AGENT_TOKEN_BUDGET`.
