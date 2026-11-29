# Umbral: un agente que analiza pisos para alquilar sin inventarse una cifra

**Bernardo Ordás · Enrique Rodríguez · Santiago Martínez Díe**  
Modelos Generativos Profundos · ICAI · curso 2026-27  
Código: github.com/santimartinez1717/dgm-arca  ·  Web: santimartinez1717.github.io/dgm-arca

## 1. El problema

El pequeño inversor que compra un piso para alquilarlo en España decide con una hoja de cálculo y
una «rentabilidad bruta» (renta × 12 / precio) que se parece poco a la real. Comete tres errores
caros:

- **ignora el tope legal de la renta** en zona tensionada (art. 17.6-17.7 LAU tras la Ley 12/2023);
- **no ve el umbral de gran tenedor**;
- **calcula mal los impuestos**: el ITP sobre el valor de referencia, la amortización solo de la
  construcción y una reducción del IRPF del 50 al 90 % que depende de la fecha del contrato (el
  RDL 29/2026 la cambia para los contratos desde el 1/12/2026).

**Qué automatiza el agente.** Recibe una pregunta, a menudo con un CSV de pisos, y hace el trabajo
de un analista:

1. completa los datos que faltan;
2. calcula la rentabilidad neta y el IRPF con la ley vigente en la fecha del contrato;
3. busca **palancas legales** que mejoren la operación (fecha de firma, rebaja de renta,
   rehabilitación, precio máximo) y las justifica con citas del BOE y la AEAT;
4. advierte de lo que no es legal.

El número de pasos depende de lo que encuentra, así que es un bucle y no una cadena fija.
**Requisito de diseño:** ninguna cifra de la respuesta puede salir del modelo, porque un error de
un punto en la rentabilidad cambia la decisión de compra.

## 2. Diseño del sistema y decisiones de arquitectura

![Arquitectura](arquitectura.png)

**Cuatro capas, construidas y medidas por separado** (las fases 1 a 3 del curso):

1. **Motor de reglas** (`rlm/realestate_rules.py`): la única fuente de verdad de la fiscalidad y
   de los topes de renta. Calcula todas las cifras y genera las respuestas esperadas del banco.
2. **Modelo de razonamiento**: Qwen3-1.7B + LoRA, con SFT sobre trazas de un profesor (Qwen3-4B)
   y GRPO con el motor como recompensa. pass@1 en problemas sueltos: base 10,3 % → SFT 37,7 % → GRPO **47,3 %**.
3. **Herramientas**: el motor como tools, más datos públicos (índice SERPAVI, zonas tensionadas,
   Euríbor) y una cartera persistente. Con ellas, el 1,7B base pasa de 1 a 20 aciertos de 60.
4. **Conocimiento** (RAG): 58 normas troceadas semánticamente, recuperación híbrida BM25 + densa y
   versiones fechadas para recuperar «la ley vigente el día de la firma». El pasaje correcto aparece entre los cinco primeros recuperados en el 56 % de las preguntas (Hit@5).

**El agente** (`agent/react_agent.py`) es un bucle ReAct que usa las cuatro, con dos etapas
deterministas alrededor. El cerebro es intercambiable, y para este proyecto añadimos dos
variantes que se comparan en las mismas condiciones:

- **El cerebro `big`**: el Qwen3.8-27B-FP8 del servicio central del curso, sin entrenar.
- **Un multiagente ligero** (`agent/multi_agent.py`):
  1. el 27B **planifica** y divide la tarea en un máximo de 3 subtareas;
  2. los **ejecutores** ReAct (27B o 1,7B) las resuelven sobre un expediente compartido;
  3. el 27B **sintetiza** la respuesta;
  4. el auditor la **verifica** contra todo el expediente.

**Decisiones, la alternativa descartada y el dato que lo decidió:**

| Decisión | Alternativa | Por qué |
|---|---|---|
| El motor calcula y el modelo elige qué calcular | Que el LLM calcule | El mejor 1,7B, tras SFT + GRPO, acierta el 47 % de los problemas del motor |
| **Auditor determinista**: cada número debe aparecer en una observación o en la pregunta, y cada cita en un pasaje recuperado. Si no, la respuesta vuelve al bucle (≤ 2 veces) | Confiar en el prompt | Sin auditor, 21 de 24 respuestas del 27B llevan alguna cifra que ninguna tool calculó |
| **Ingesta determinista** del CSV a un **expediente** (SQLite) anclado al inicio del contexto y que no se resume nunca | Que el modelo copie los datos con tool calls | 15 pisos son 15 ocasiones de equivocarse; sin expediente, el 27B baja de 21 a 18 |
| **Catálogo de palancas revisado a mano** (`find_levers`, `what_if`); el RAG solo las justifica | Que el RAG las descubra | Con un Hit@5 del 56 %, se perdería casi la mitad |
| Acciones en JSON | CodeAct (`CodeAgent` de smolagents, mismas tools) | 0/24 frente a 6/24 con el 1,7B (McNemar p = 0,031), con ~4 errores de Python por tarea |

## 3. Experimentos y métricas

**Banco**: 24 tareas en español en 9 categorías: cribado de un CSV de 15 pisos con la renta
*legal*, palancas, datos inconsistentes, gran tenedor, ley según la fecha, ley + cálculo, peticiones
ilegales (advertir, no calcular), preguntas imposibles (abstenerse) y una tool que falla o se
cuelga. Cada tarea exige al menos 2 tools y tiene un `check` automático. **Las cifras esperadas no están
escritas a mano**: las calcula el motor, y un test comprueba que coinciden.

**Métricas:**

- **Éxito**: el check pasa *y* el auditor aprueba la respuesta. Se da con su intervalo de Wilson al
  95 %, y los sistemas se comparan con McNemar exacto sobre las mismas tareas.
- **Eficiencia**: pasos, tokens y segundos por tarea, uso de las tools requeridas y tasa de rechazo
  del auditor.
- **Coste**: segundos de GPU por tarea × 3,5 €/h de una H200 × la fracción de GPU que ocupa el
  cerebro. Para el 1,7B es 1/7 (nuestra MIG de 18 GB, la más pequeña). Para el 27B es 1/2 (la MIG
  de 71 GB del servicio), una cota superior porque el servicio atiende también a otros equipos.
  También damos el **coste por tarea resuelta** (coste ÷ éxito) y la **VRAM** de pico
  (`torch.cuda.max_memory_reserved`).

**Ablaciones y ruido**: el agente sin auditor, sin catálogo de palancas y sin expediente anclado; y hasta
cuatro pasadas idénticas de cada sistema para medir cuánto varía el éxito de una pasada a otra.

## 4. Resultados y análisis

| Sistema (configuración completa) | Éxito | IC 95 % | Tokens | s/tarea | c€/tarea | c€/resuelta | VRAM (GB) |
|---|---|---|---|---|---|---|---|
| Único · Qwen3-1.7B base | 6/24 | 12–45 % | 44.846 | 19 | 0,26 | 1,1 | 6,0 |
| Único · 1,7B GRPO 2 (fase 1) | 2/24 | 2–26 % | 19.066 | 26 | 0,36 | 4,3 | 6,7 |
| Único · 1,7B + SFT con trazas del agente | 7/24 | 15–49 % | 34.151 | 34 | 0,46 | 1,6 | 6,1 |
| Único · Qwen3.8-27B | **21/24** | 69–96 % | 36.094 | 49 | 2,37 | 2,7 | 71† |
| Único · Qwen3.8-27B thinking | 22/24 | 74–98 % | 40.718 | 105 | 5,09 | 5,5 | 71† |
| CodeAct · Qwen3-1.7B base | 0/24 | 0–14 % | 109.798 | 196 | 2,72 | — | — |
| Multi · 27B en todos los roles | 17/24 | 51–85 % | 70.154 | 84 | 4,07 | 5,7 | 71† |
| Multi · ídem, síntesis con 6 pasos | **22/24** | 74–98 % | 71.757 | 53 | 2,58 | 2,8 | 71† |
| Multi · 27B planifica, 1,7B ejecuta (6 pasos) | 12/24 | 31–69 % | 93.627 | 87 | 5,43 | 10,9 | 6,1 + 71† |

*Una pasada por sistema; el ruido entre pasadas se discute abajo. c€: céntimos de euro. †: la MIG que
el servicio reserva para el 27B, que no medimos nosotros.
Tabla completa, con ablaciones, categorías y McNemar: `reports/final/resultados.md`.*

![Éxito frente a coste](pareto.png)

**Escalar gana a entrenar, y sale más barato de lo que parece.** El 27B sin entrenar resuelve 21
de 24 tareas, y el mejor 1,7B, 7 (15 a 1 tareas discordantes, McNemar p = 0,001). Por tarea cuesta
5 veces más, pero **por tarea resuelta solo 1,7 veces** (2,7 frente a 1,6 c€). El coste real está
en la memoria: el agente con el 1,7B cabe en 6-6,7 GB de VRAM, un tercio de nuestra MIG, y el 27B
necesita una de 71 GB. Pensar no le añade nada al 27B (22 frente a 21, p = 1) y duplica el
tiempo. La frontera de Pareto pasa por el 1,7B base, el 1,7B con trazas, el 27B y el multiagente.

**Dónde falla el modelo pequeño.** No al calcular, porque eso lo hace el motor, sino al **elegir**
y al **encadenar**. En las palancas el 1,7B saca 0/5 y el 27B 4/5. Un ejemplo es `lever-01`
(«¿hay alguna forma legal de pagar menos IRPF?»):

- **El 27B lo resuelve en 4 pasos.** Llama a `analyze_property` y a `find_levers`, y pasa a
  `what_if` solo las dos palancas que tocan el IRPF: firmar antes del 1/12/2026 deja la reducción
  en el 50 % (1.086,60 € de cuota) y rehabilitar antes del contrato la sube al 60 % (869,28 €).
- **El 1,7B recorre el mismo camino pero elige mal.** Pasa a `what_if` cinco palancas genéricas,
  y la respuesta no contiene el ahorro que se pregunta.

Trazas comentadas en `docs/final/trazas.md`.

**El ruido es grande, así que repetimos.** Cuatro pasadas idénticas del 27B dan 21, 18, 21 y 22
(82/96, 85 %, IC 77–91 %). Tres del 1,7B con trazas dan 22/72 (31 %, IC 21–42 %), y tres del base
14/72 (19 %). Con una sola pasada, una diferencia de 3 tareas no significa nada. La distancia entre
el 27B y el 1,7B sí se sostiene: los intervalos agregados no se solapan.

**Entrenar para el formato equivocado empeora el agente.** El GRPO 2 de la fase 1 (47 % en
problemas sueltos) baja al 8 % dentro del bucle, porque aprendió a responder sin tools. Un SFT
con trazas del propio agente que habían pasado el check lo sube al 29 %, el mejor 1,7B.

**El auditor no sube el éxito: garantiza de dónde sale cada cifra.** Sin auditor, el 27B parece
bajar de 21 a 18, pero es un artefacto. Varios checks exigen el aviso «consulte a un asesor», que
añade el propio auditor, y sin ese requisito el 27B acierta 22/24. Lo que cambia es otra cosa: sin
auditor, **21 de 24 respuestas llevan alguna cifra que ninguna herramienta calculó** («0,41
puntos», «26.500 €»); con auditor, 1, y se entrega marcada como no aprobada.

El precio está en el otro lado. El auditor rechaza también **cuentas correctas hechas por el
modelo**. En la 2.ª pasada de `lever-01`, el 27B desglosó la reducción (40 % de 7.244 € =
2.897,60 €): la cifra es correcta, pero ninguna tool la devolvió, así que el auditor la rechazó dos
veces y la tarea cuenta como fallo. Es una de las fuentes del ruido entre pasadas.

**¿Puede el auditor decidir cuándo escalar al 27B? No: aprobada no es lo mismo que correcta.**
Simulamos una cascada con las pasadas ya hechas: responde el 1,7B #18 y, si el auditor no aprueba,
la tarea pasa al 27B. Sale 36/72 (50 %), frente al 83 % del 27B solo: peor, y ahorra poco. De las
respuestas aprobadas por el auditor, pasan el check el 40 % de las del 1,7B y el 94 % de las del
27B. El auditor garantiza de dónde salen las cifras, no que la respuesta sea la correcta
(`scripts/final/cascada.py`).

**Ablaciones.** Con el 27B, quitar el catálogo de palancas deja 21/24 y quitar el expediente anclado, 18/24
(dos tareas agotan los pasos releyendo datos). Con el 1,7B base, cualquiera de los dos baja de 6
a 4. Todo queda dentro del ruido: con este banco, las ablaciones de una sola pasada no son
concluyentes.

**Multiagente: el cuello de botella era el presupuesto, no el reparto.** Con el 27B en todos los
roles, la primera versión sacó 17/24, frente a 21 del agente único. **5 de los 7 fallos eran del
sintetizador**: volvía a buscar normativa, recibía un rechazo del auditor y agotaba sus 3 pasos.
Con 6 pasos sube a **22/24**, igual que el agente único (3 a 2 discordantes, p = 1). Cuesta casi
lo mismo por tarea (2,6 frente a 2,4 c€) y gasta el doble de tokens. En un banco de tareas de un solo hilo, repartir no
mejora. **Con el 1,7B de ejecutor tampoco**: con el 27B planificando, una pasada dio 12/24 y la
repetición 5/24. Juntas, 17/48 (35 %, IC 23–50 %), lo mismo que el 1,7B solo (31 %). Sin repetir,
habríamos dado por buena una mejora que era ruido: el 1,7B falla al ejecutar, no al planificar.

## 5. Escalabilidad y limitaciones

**Hacia producción:**

- **Servir**: el 1,7B y sus adaptadores con vLLM (lotes continuos, LoRA por petición) en lugar del
  `generate` de HF.
- **Ejecutar**: una cola de tareas, con el expediente en Postgres por cliente.
- **Mantener**: actualizar el corpus legal con un trabajo que descargue el BOE y los boletines
  autonómicos y vuelva a fechar las versiones, y usar la tasa de rechazo del auditor como alarma.
- **Ampliar**: el resto de comunidades autónomas, datos reales de anuncios y del Catastro, y la
  revisión de un asesor fiscal.

**Limitaciones:**

- **El banco es pequeño.** Con 24 tareas, el ruido entre pasadas es de unas 4 tareas. Hace falta
  un banco mayor y escrito por alguien que no haya visto el agente.
- **El auditor comprueba la procedencia, no la lógica.** Deja pasar una cifra con fuente usada
  donde no toca: un ejecutor 1,7B dio por buenos pisos que la herramienta había descartado. Y
  rechaza la aritmética correcta. El siguiente paso sería recalcular las sumas y los productos de
  cifras con fuente en lugar de rechazarlos.
- **El motor y el catálogo de palancas se mantienen a mano.** Cubren la normativa estatal y unas pocas
  comunidades, y `irpf_rental` sigue siendo el punto débil del 1,7B (2/50).

**Conclusión.** La fiabilidad viene del diseño y no del tamaño del modelo: con cualquier cerebro,
el motor y el auditor garantizan que cada cifra aprobada sale de una herramienta. El tamaño decide
cuántas tareas se terminan: 21-22 de 24 con el 27B y entre 6 y 9 con el 1,7B entrenado, también si
el 27B le planifica. Por tarea resuelta, el 27B cuesta solo 1,7 veces más.
