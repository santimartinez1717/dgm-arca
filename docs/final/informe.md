# Umbral: un agente que analiza pisos para alquilar sin inventarse una cifra

Bernardo Ordás · Enrique Rodríguez · Santiago Martínez Díe — Modelos Generativos Profundos, ICAI 2026-27.
Código: github.com/santimartinez1717/dgm-arca · Web: santimartinez1717.github.io/dgm-arca

## 1. El problema

El pequeño inversor que compra un piso para alquilarlo en España (la mayoría de los arrendadores)
decide con una hoja de cálculo y una «rentabilidad bruta» (renta × 12 / precio) que se parece poco
a la real. Comete tres errores caros: **ignora el tope legal de la renta** en zona tensionada
(art. 17.6-17.7 LAU tras la Ley 12/2023), **no ve el umbral de gran tenedor** y **calcula mal
los impuestos**: ITP sobre el valor de referencia, amortización solo de la construcción, y una
reducción del IRPF del 50 al 90 % según el contrato, que el RDL 29/2026 cambia para los
contratos firmados desde el 1/12/2026.

**Qué automatiza el agente.** Recibe una pregunta, a menudo con un CSV de pisos, y la convierte
en el trabajo de un analista: completar los datos, calcular la rentabilidad neta y el IRPF con
la ley vigente en la fecha del contrato, buscar **palancas legales** que mejoren la operación
(fecha de firma, rebaja de renta, rehabilitación, precio máximo), justificarlas con citas del BOE
y la AEAT, y descartar lo que no cumple. El número de pasos depende de lo que encuentra: es un
bucle ReAct, no una cadena fija. **Requisito duro:** ninguna cifra puede salir del modelo.

## 2. Diseño del sistema

![Arquitectura](arquitectura.png)

El sistema se construyó en cuatro capas, cada una medida por separado:

1. **Motor de reglas** (`rlm/realestate_rules.py`): la única fuente de verdad de la fiscalidad y
   de los topes de renta. Genera problemas verificables y calcula todas las cifras del agente.
2. **Modelo de razonamiento** (Qwen3-1.7B + LoRA): SFT con trazas de un profesor (Qwen3-4B) y
   GRPO con la recompensa del motor. pass@1 en test: 10,3 % → 37,7 % (SFT) → **47,3 %** (GRPO 2).
3. **Herramientas**: el motor como tools, más datos públicos (índice SERPAVI, zonas tensionadas,
   Euríbor) y una cartera persistente. Con tools, el 1,7B base pasa de 1 a 20 aciertos de 60.
4. **Conocimiento** (RAG): 58 normas troceadas semánticamente, recuperación híbrida BM25 +
   densa, versiones por fecha («la ley vigente el día de la firma»). Recall@5 = 0,549.

**El agente** junta las tres en un bucle ReAct (`agent/react_agent.py`) con tres decisiones:

- **Ingesta determinista.** El CSV se lee en código y pasa a un **expediente** (SQLite) que va
  siempre al principio del contexto y no se resume nunca. Copiar 15 pisos con tool calls serían
  15 ocasiones de equivocarse para un 1,7B.
- **Auditor determinista** (`agent/auditor.py`). Cada número de la respuesta tiene que aparecer
  en una observación de una tool o en el enunciado, y cada cita en un pasaje recuperado. Si no,
  la respuesta vuelve al bucle (como mucho dos veces).
- **Playbook curado de palancas** (`find_levers`, `what_if`): el RAG justifica las palancas, no
  las descubre. Con un acierto@5 del 56 %, descubrirlas con el RAG perdería casi la mitad.

**El cambio para este proyecto.** Añadimos dos alternativas para compararlas en las mismas
condiciones:

- **El cerebro `big`**: el Qwen3.8-27B-FP8 del servicio central del curso, sin entrenar. Llega
  por un cliente OpenAI (`EndpointBrain`).
- **Un multiagente ligero** (`agent/multi_agent.py`). El 27B **planifica** (divide la tarea en
  ≤ 3 subtareas), los **ejecutores** ReAct las resuelven con las tools sobre un expediente
  compartido, el 27B **sintetiza** y el auditor **verifica** la síntesis contra todo el
  expediente.

**Alternativas descartadas, con el dato.** **CodeAct** (smolagents `CodeAgent`, mismas tools):
0/24 con el 1,7B, frente a 6/24 del agente JSON (McNemar p = 0,031), con ~4 errores de Python
por tarea. **Calcular con el LLM**: el mejor 1,7B entrenado acierta el 47 % de los problemas; el
motor, el 100 %. **Que el RAG descubra las palancas**: la recuperación no llega.

## 3. Experimentos y métricas

**Banco**: 24 tareas en español, en 9 categorías: cribado de un CSV de 15 pisos con la renta
*legal*, palancas, datos inconsistentes, gran tenedor, ley según la fecha, ley + cálculo,
peticiones ilegales (advertir, no calcular), imposibles (abstenerse) y una tool que falla o se
cuelga. Cada tarea exige ≥ 2 tools y tiene un `check` automático. **Las cifras esperadas no están
escritas a mano**: las calcula el motor, y un test comprueba que coinciden.

**Métricas**: éxito (check + respuesta aprobada) con IC de Wilson al 95 %; McNemar exacto
pareado entre sistemas; pasos, tokens y segundos por tarea; uso de las tools requeridas; tasa
de rechazo del auditor. **Coste por tarea** estimado como el tiempo de GPU que ocupa × 3,5 €/h
de una H200 × la fracción de MIG (1/7 para el 1,7B; 1/2 para el servicio del 27B, cota superior
porque lo comparte con otros equipos). **Ablaciones**: sin auditor, sin playbook, y sin
expediente anclado (solo historial).

## 4. Resultados y análisis

| Agente · cerebro | Entrenado | Éxito | IC 95 % | Tokens | s/tarea | c€/tarea |
|---|---|---|---|---|---|---|
| Único · Qwen3-1.7B base | no | 6/24 | 12–45 % | 44.846 | 19 | 0,26 |
| Único · 1,7B GRPO 2 (fase 1) | SFT+GRPO | 2/24 | 2–26 % | 19.066 | 26 | 0,36 |
| Único · 1,7B + SFT con trazas del agente | SFT+GRPO+SFT | 7/24 | 15–49 % | 34.151 | 34 | 0,46 |
| Único · Qwen3.8-27B | no | **21/24** | 69–96 % | 36.094 | 49 | 2,37 |
| Único · Qwen3.8-27B, 2.ª pasada | no | 18/24 | 55–88 % | 35.911 | 40 | 1,96 |
| Único · Qwen3.8-27B thinking | no | 22/24 | 74–98 % | 40.718 | 105 | 5,09 |
| CodeAct · Qwen3-1.7B base | no | 0/24 | 0–14 % | 109.798 | 196 | 2,72 |
| Multi · el 27B planifica y ejecuta | no | 17/24 | 51–85 % | 70.154 | 84 | 4,07 |
| Multi · ídem, sintetizador con 6 pasos | no | **22/24** | 74–98 % | 71.757 | 53 | 2,58 |
| Multi · el 27B planifica, el 1,7B ejecuta | SFT (ejecutor) | 7/24 | 15–49 % | 71.125 | 83 | 5,21 |
| Multi · ídem, 6 pasos por ejecutor | SFT (ejecutor) | 12/24 | 31–69 % | 93.627 | 87 | 5,43 |

*Configuración completa. c€: céntimos de euro por tarea (sección 3). Tabla completa, por
categoría y con McNemar, en `reports/final/resultados.md`.*

![Éxito frente a coste](pareto.png)

**Escalar gana a entrenar.** El 27B sin entrenar resuelve 21 de 24 tareas, y el mejor 1,7B, 7
(McNemar: 15 a 1, p = 0,001). La diferencia está en las tareas largas: palancas 4/5 frente a 0/5.
El 1,7B falla al **copiar** datos entre pasos y al encadenar cuatro o cinco tools, no al calcular,
porque eso lo hace el motor. A cambio, el 27B cuesta unas 5 veces más por tarea (2,4 frente a
0,5 céntimos, cota superior) y ocupa media H200 frente a 1/7. Pensar no le añade nada (22 frente
a 21, p = 1) y duplica el tiempo. **El ruido es grande, así que repetimos**: cuatro pasadas idénticas del 27B dan 21, 18, 21 y 22
(82/96, 85 %, IC 77–91 %); tres del 1,7B con trazas, 22/72 (31 %, IC 21–42 %); tres del 1,7B base,
14/72 (19 %). Con una pasada, diferencias de 3 tareas no significan nada.

**Entrenar para el formato equivocado empeora el agente.** El GRPO 2 de la fase 1 (47 % en
problemas sueltos) baja al 8 % dentro del bucle: aprendió a responder sin tools. Un SFT con
trazas del propio agente que pasaron el check lo sube al 29 %, el mejor 1,7B.

**El auditor no sube el éxito: garantiza la procedencia de las cifras.** Sin auditor, el 27B
parece bajar de 21 a 18, pero es un artefacto: varios checks exigen el aviso «consulte a un
asesor», que añade el propio auditor. Sin ese requisito acierta 22/24. Lo que cambia es otra
cosa: **sin auditor, 21 de las 24 respuestas llevan alguna cifra que ninguna herramienta
calculó** (restas y sumas hechas por el modelo: «0,41 puntos», «26.500 €»). Con auditor, 1, que
además se entrega marcada como no aprobada. Cualquier número aprobado se puede rastrear hasta el
motor.

**¿Puede el auditor decidir cuándo escalar al 27B? No.** Simulamos una cascada con las pasadas
ya hechas: el 1,7B #18 responde y, si el auditor no aprueba, la tarea pasa al 27B. Sale 36/72
(50 %) por 1,2 c€, frente a 60/72 (83 %) por 2,1 c€ del 27B solo: peor y sin ahorrar lo
suficiente. La causa: **aprobada no es lo mismo que correcta**. Del 1,7B pasan el check el 40 % de
las respuestas aprobadas; del 27B, el 94 %. El auditor garantiza el origen de las cifras, no que la
respuesta sea la correcta (`scripts/final/cascada.py`).

**Ablaciones.** Con el 27B: sin playbook 21, sin expediente anclado 18 (dos tareas agotan los
pasos releyendo datos). Con el 1,7B base, quitar el playbook o el expediente baja de 6 a 4. Todo
dentro del ruido.

**Multiagente: el cuello de botella era el presupuesto, no el reparto.** Con el 27B en todos los
roles, la primera versión sacó 17/24 frente a 21 del agente único. **5 de los 7 fallos eran del
sintetizador**: volvía a llamar a tools, recibía un rechazo y se quedaba sin sus 3 pasos. Con 6
pasos sube a **22/24**, con el mismo coste por tarea que el agente único (2,6 frente a 2,4 c€) y
el doble de tokens. Igual al agente único (3 a 2 discordantes, p = 1): en este banco, de tareas
de un solo hilo, repartir no mejora. **Con el 1,7B como ejecutor tampoco**: con 6 pasos, una
pasada dio 12/24 y la repetición 5/24; juntas, 17/48 (35 %, IC 23–50 %), lo mismo que el 1,7B solo
(31 %). Sin repetir, habríamos dado por buena una mejora que era ruido. El planificador también divide de más: en el
cribado, tres ejecutores repiten el mismo `screen_properties`. Y aquí vimos **el límite del
auditor**: un ejecutor 1,7B afirmó que pasaban pisos que la herramienta había descartado. Las
cifras existían en la observación, así que el auditor lo dejó pasar.

**CodeAct no se sostiene a 1,7B:** 0/24, con unos cuatro errores de Python por tarea y más del
doble de tokens.

## 5. Escalabilidad y limitaciones

**Hacia producción.**

- **Servir.** Servir el 1,7B y su LoRA con vLLM (lotes continuos, adaptadores por petición) en
  lugar del `generate` de HF.
- **Ejecutar.** Una cola de tareas con el expediente en Postgres por cliente.
- **Mantener.** Actualizar el corpus legal con un trabajo que descargue el BOE y los boletines
  autonómicos y vuelva a fechar las versiones, y monitorizar la tasa de rechazo del auditor
  como alarma.
- **Ampliar.** Faltan el resto de CCAA (ITP, deducciones), datos reales de anuncios y del
  Catastro con su API, y la evaluación por un asesor humano.

**Limitaciones.**

- **El banco es pequeño.** Con 24 tareas, cuatro pasadas idénticas del 27B van de 18 a 22: ninguna
  ablación de una sola pasada es significativa. Hacen falta más tareas.
- **El motor tiene huecos.** Cubre la normativa estatal y unas pocas CCAA. `irpf_rental` sigue
  siendo el punto débil del 1,7B (2/50).
- **Las palancas dependen del playbook.** Hay que curarlas a mano.
- **El auditor no comprueba la lógica.** Verifica que cada cifra exista, no que esté bien
  usada: una cifra copiada en el sitio equivocado lo pasa (lo vimos con el ejecutor 1,7B del
  multiagente).

**Conclusión.** La fiabilidad viene del diseño, no del tamaño del modelo: con cualquier cerebro,
el motor y el auditor hacen que cada cifra aprobada salga de una herramienta. El tamaño decide
cuántas tareas se terminan: el 27B, 21-22 de 24; el 1,7B entrenado, entre 6 y 9, también si el 27B le planifica.
