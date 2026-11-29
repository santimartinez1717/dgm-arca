# Presentación · guion y speech (20 minutos)

Tres bloques de 6-7 minutos. Cada diapositiva indica quién habla, qué se ve y qué se dice. El
texto es para decirlo en voz alta: no hay que leerlo, pero sí ensayarlo con cronómetro. Las
cifras salen de `reports/final/resultados.md`.

| Bloque | Quién | Minutos | Diapositivas |
|---|---|---|---|
| 1 · Problema y visión | Santi | 0:00-6:30 | 1-5 |
| 2 · Diseño del agente | Bernardo | 6:30-13:00 | 6-10 |
| 3 · Resultados y cierre | Kike | 13:00-20:00 | 11-16 |

---

## Bloque 1 · Santi: el problema y la idea (6:30)

### 1 · Portada (0:20)
**Se ve:** «Umbral: un analista de inversión en vivienda que no se inventa una cifra». Los tres
nombres y la URL de la web.

> Buenos días. Somos Bernardo, Kike y Santi, y os vamos a presentar Umbral: un agente que analiza
> pisos para alquilar en España y que tiene una regla que no se salta nunca: no se inventa
> ninguna cifra.

### 2 · El usuario y su problema (1:40)
**Se ve:** el pequeño inversor; una hoja de cálculo con «rentabilidad bruta 6 %» tachada y «4 %
legal» al lado.

> El usuario es el pequeño inversor: tiene entre uno y diez pisos, o quiere comprar el primero
> para alquilarlo. En España son la inmensa mayoría de los caseros. Hoy hace una hoja de cálculo
> con una «rentabilidad bruta», renta por doce entre precio, y la parte fiscal la deja para el
> gestor en la declaración de la renta.
>
> Ese número engaña, y por tres motivos que cuestan dinero de verdad. Primero, el **tope legal de
> la renta**: en zona tensionada, el nuevo contrato está limitado, y el 6 % que salía con la
> renta de mercado puede ser un 4 % con la renta que la ley te deja cobrar. Segundo, el **umbral
> de gran tenedor**: comprar el quinto piso en según qué zona cambia las reglas de todos tus
> contratos nuevos. Y tercero, **los impuestos**: el ITP se paga sobre el valor de referencia si
> es mayor que el precio, solo se amortiza la construcción, y la reducción del IRPF va del 40 al
> 90 % según el contrato. Además, la ley acaba de cambiar: el RDL 29/2026 cambia la escala para
> los contratos firmados desde el 1 de diciembre.

### 3 · Por qué un agente (1:20)
**Se ve:** la pregunta «Te paso 15 pisos en un CSV: quédate con los que den más de un 4,5 %
neto cumpliendo la ley» y, debajo, los pasos que hacen falta.

> ¿Por qué un agente y no una calculadora? Porque el trabajo real no es calcular un piso: es
> **filtrar muchos**. Hay que completar lo que falta, saber qué norma aplica en la fecha del
> contrato, calcular, buscar qué palancas legales mejoran la operación, como firmar antes del 1
> de diciembre o rehabilitar antes de alquilar, justificarlas con el BOE y explicar por qué se
> descarta cada piso. El número de pasos depende de lo que se va encontrando. Eso es un bucle
> ReAct, no una cadena fija.

### 4 · La idea de diseño en una frase (1:30)
**Se ve:** «El modelo decide qué mirar. El motor pone los números. El auditor no deja pasar
ninguno inventado.»

> Todo el proyecto gira alrededor de una decisión. Un modelo de lenguaje es bueno decidiendo qué
> hacer, y malo haciendo cuentas y recordando leyes. Así que separamos: **las reglas** viven en
> un motor determinista, que es la única fuente de verdad de la fiscalidad; **la ley** vive en un
> buscador sobre el BOE y la AEAT, con la versión vigente en cada fecha; y **el modelo** solo
> decide qué herramienta usar. Al final, un **auditor** comprueba que cada número de la respuesta
> haya salido de una herramienta. Si no, la respuesta vuelve al modelo.

### 5 · Cómo llegamos: cuatro capas (1:30)
**Se ve:** cuatro bloques en fila con su cifra: Razonamiento 10 → 47 % · Herramientas 1 → 20 de
60 · RAG Recall@5 0,55 · Agente.

> Lo construimos en cuatro capas y medimos cada una. Primero **entrenamos un modelo pequeño**,
> Qwen3 de 1,7B, para razonar sobre estos problemas: con SFT, a partir de trazas de un profesor,
> y con GRPO, usando el motor como recompensa. Pasó del 10 al 47 % de aciertos. Después le dimos
> **herramientas**: con ellas, el mismo modelo sin entrenar pasa de 1 a 20 aciertos de 60. Luego
> el **conocimiento legal**: un RAG sobre 58 normas, con versiones fechadas. Y por último el
> **agente**, que junta las tres cosas. Bernardo os cuenta cómo está hecho.

---

## Bloque 2 · Bernardo: el agente por dentro (6:30)

### 6 · Arquitectura (1:40)
**Se ve:** `site/arquitectura.svg`.

> Este es el agente. Entra la pregunta del inversor, a menudo con un CSV. La **ingesta** es
> código: lee la tabla y la mete en el **expediente**, que va siempre al principio del contexto y
> nunca se resume. Así, un modelo pequeño no tiene que copiar 15 pisos a mano, que serían 15
> ocasiones de equivocarse. Después, el **bucle ReAct**: piensa, llama a una herramienta y lee
> la observación, con límites de pasos, de tiempo por herramienta, de tokens y de llamadas
> repetidas. Y al final, el **auditor**.
>
> Las herramientas son el motor de reglas, el cribado en lote, las palancas con `what_if`, los
> datos públicos (el índice de alquiler, las zonas tensionadas, el Euríbor) y el buscador legal.

### 7 · El auditor y las palancas (1:20)
**Se ve:** un rechazo real del auditor: «These figures do not come from any tool result:
0,10 puntos», y debajo la respuesta corregida.

> El auditor es lo que hace fiable al sistema. Es determinista: extrae cada número de la
> respuesta y lo busca en las observaciones y en el expediente, y cada cita la busca en los
> pasajes recuperados. Aquí lo veis rechazando una respuesta del 27B que había calculado él
> mismo una diferencia de 0,10 puntos: la respuesta vuelve y el modelo la reescribe con las cifras
> del motor.
>
> Las palancas no las descubre el RAG: salen de un **catálogo de palancas revisado a mano**. ¿Por qué? Porque el RAG
> acierta el pasaje en los cinco primeros el 56 % de las veces. Para justificar vale; para
> descubrir, perderíamos casi la mitad.

### 8 · El cambio para este proyecto: dos alternativas (1:30)
**Se ve:** tres columnas: «1,7B entrenado (local, 5 GB)» · «Qwen3.8-27B sin entrenar (servicio
central)» · «Multiagente: el 27B planifica, ejecutores ReAct, el 27B sintetiza, el auditor
verifica».

> Para el proyecto final nos hicimos dos preguntas. La primera: **¿compensa entrenar un modelo
> pequeño, o basta un modelo grande sin entrenar?** Así que conectamos el Qwen3.8-27B del servicio
> del curso como un cerebro más, con exactamente el mismo bucle, las mismas herramientas y el
> mismo auditor. Solo cambia el cerebro.
>
> La segunda: **¿ayuda repartir el trabajo entre agentes?** Hicimos un multiagente ligero. El 27B
> planifica y divide la tarea en hasta tres subtareas, cada ejecutor ReAct resuelve una sobre el
> mismo expediente, el 27B redacta la respuesta y el auditor la verifica contra todo lo que
> calcularon los ejecutores.

### 9 · Alternativas descartadas (1:00)
**Se ve:** tabla de tres filas: CodeAct 0/24 · calcular con el LLM, 47 % frente al 100 % del
motor · el RAG descubre palancas, 56 % de acierto.

> También probamos alternativas que descartamos con datos. **CodeAct**, que el agente escriba
> Python en vez de JSON: la idea funciona (el cribado de 15 pisos cabe en un `for`), pero el
> 1,7B comete unos cuatro errores de Python por tarea y no resuelve ninguna, 0 de 24 frente a 6
> del agente JSON. **Que el modelo calcule:** el mejor modelo entrenado acierta el 47 %, y el
> motor, el 100 %.

### 10 · Un ejemplo real (1:00)
**Se ve:** la traza de `lever-01` (la web, sección Ejemplo).

> Un ejemplo real del banco: un piso en Madrid, contrato el 15 de diciembre, y la pregunta «¿hay
> alguna forma legal de pagar menos IRPF?». El agente analiza el piso, busca palancas, simula
> dos con `what_if` y responde: rehabilitar antes de firmar ahorra 434,64 € al año, y firmar
> antes del 1 de diciembre, 217,32 €. Todas las cifras salen del motor y el auditor las aprueba.
> Kike os cuenta cómo lo medimos.

---

## Bloque 3 · Kike: resultados y conclusiones (7:00)

### 11 · Cómo medimos (1:10)
**Se ve:** las 9 categorías del banco con su número de tareas; las métricas.

> Medimos con un banco de 24 tareas en nueve categorías: cribados, palancas, datos
> inconsistentes, gran tenedor, la ley según la fecha, peticiones ilegales a las que hay que
> advertir sin calcular, preguntas imposibles en las que hay que abstenerse, y una herramienta
> que falla a propósito. **Las respuestas esperadas no las escribimos a mano**: las calcula el
> motor, y la comprobación es automática. Damos el éxito con su intervalo de confianza, McNemar
> para comparar sistemas sobre las mismas tareas, y el coste: tokens, segundos y euros por tarea.

### 12 · Cerebros: ¿entrenar o escalar? (1:40)
**Se ve:** `reports/final/pareto.png`.

> Este es el resultado principal. En el eje horizontal, el coste por tarea en céntimos de euro;
> en el vertical, el éxito. La línea discontinua es la frontera de Pareto. Los modelos de 1,7B se quedan entre el 8 y el 29 %. El mejor es el que entrenamos con
> trazas del propio agente: 7 de 24, un 29 %. El **27B sin entrenar** llega al **88 %, 21 de 24**, con McNemar
> p = 0,001 frente al mejor 1,7B. A cambio, cuesta unas cinco veces más por tarea, pero por tarea
> **resuelta** solo 1,7 veces más: 2,7 céntimos frente a 1,6.
>
> Hay una lección que no esperábamos: **entrenar para el formato equivocado empeora el agente**.
> El GRPO de la fase 1 sube del 10 al 47 % en problemas sueltos, pero dentro del agente baja al
> 8 %, porque aprendió a responder sin herramientas. Entrenado con trazas del agente, sube al 29 %.

### 13 · Ablaciones (1:10)
**Se ve:** la tabla de ablaciones.

> ¿Qué aporta cada pieza? Quitamos el auditor, el catálogo de palancas y el expediente anclado. Con el 27B, quitar el catálogo de palancas lo deja igual (21) y quitar el expediente lo baja a 18. Pero cuidado: repetimos la evaluación completa del 27B cuatro veces sin cambiar nada y salió 21, 18, 21 y 22. Con 24 tareas, el ruido es de unas tres tareas, así que ninguna ablación es significativa, y lo decimos así. La medida que sí es nítida es la del auditor: sin él, el 27B acierta casi lo mismo, pero 21 de sus 24 respuestas llevan alguna cifra que ninguna herramienta calculó, restas y sumas hechas de cabeza. Con el auditor, una.
> Y una cosa que conviene decir claro: el auditor **no está para subir el éxito**. Está para que
> ninguna cifra entregada salga del modelo. Sin auditor, los modelos pequeños entregan cifras
> que ninguna herramienta calculó.
> Y ojo: que el auditor apruebe no significa que la respuesta sea correcta. Del 1,7B pasan el
> check solo el 40 % de las aprobadas; del 27B, el 94 %. Por eso una cascada (el pequeño primero
> y el grande si el auditor rechaza) se queda en el 50 %: el auditor no sirve para enrutar.

### 14 · Agente único frente a multiagente (1:10)
**Se ve:** las filas «único» y «multi» de la tabla, con tokens y segundos.

> ¿Y el multiagente? Con el 27B en todos los roles saca 17 de 24, menos que el agente único, y con el doble de tokens. Mirando los fallos, cinco de siete eran del sintetizador: en vez de redactar, volvía a llamar herramientas y se quedaba sin sus tres pasos. Con seis pasos, 22 de 24: lo mismo que el agente único. ¿Y con el modelo pequeño ejecutando? Si el 27B planifica y el 1,7B ejecuta con pasos suficientes, el 1,7B pasó de 7 a 12 de 24 en una pasada… y en la repetición sacó 5. Con las dos, lo mismo que el 1,7B solo: era ruido, y por eso repetimos cada medida. La conclusión: con un modelo grande, estas tareas no necesitan repartirse; con uno pequeño, que el grande planifique tampoco lo arregla: el 1,7B falla al ejecutar. El planificador del 27B a veces divide una tarea que no hacía falta dividir: en el
> cribado lanzó tres subagentes que repitieron el mismo cálculo. Y descubrimos un límite del
> auditor: con el 1,7B de ejecutor, la respuesta afirmó que pasaban pisos que la herramienta
> había descartado. Los números existían en la observación, así que el auditor la dejó pasar.
> **Verifica que cada cifra exista, no que esté bien usada.**

### 15 · Demo de la web (1:00)
**Se ve:** la landing en directo: problema, arquitectura, ejemplo y resultados.

> Todo esto está en la web del proyecto: el problema, la arquitectura, la traza real que os ha
> enseñado Bernardo y la tabla de resultados, que se genera desde los mismos ficheros que el
> informe.

### 16 · Escalabilidad, límites y conclusión (0:50)
**Se ve:** tres columnas (producción · límites · conclusión).

> Para llevarlo a producción: servir el modelo con vLLM, una cola de tareas, el expediente en una
> base de datos y un proceso que actualice el corpus del BOE. Los límites: el banco es pequeño
> (el ruido entre dos ejecuciones es de unas dos tareas), el motor cubre la norma estatal y pocas
> comunidades, y las palancas dependen de un catálogo revisado a mano.
>
> La conclusión: **la fiabilidad no viene del tamaño del modelo, viene del diseño**. El motor y
> el auditor hacen que ninguna cifra sea inventada, con cualquier cerebro. El tamaño decide
> cuántas tareas se terminan bien. Gracias.

---

## Preguntas probables

- **¿Por qué no usar solo el 27B?** Gana en éxito, pero ocupa media H200 frente a 1/7, y depende
  de un servicio compartido. El 1,7B entrenado cabe en 5 GB y se puede desplegar en local. La
  arquitectura vale para los dos: el cerebro es un parámetro.
- **¿24 tareas no son pocas?** Sí: por eso damos intervalos de Wilson y McNemar pareado, y
  decimos qué diferencias no son significativas. El ruido medido entre dos ejecuciones idénticas
  es de unas 2 tareas.
- **¿Qué pasa cuando cambia la ley?** Se cambia la regla en el motor (una sola fuente de verdad)
  y se añade la norma al corpus con su fecha de entrada en vigor. Ya lo hicimos con el
  RDL 29/2026: el agente aplica una escala u otra según la fecha del contrato.
- **¿El auditor no rechaza respuestas buenas?** A veces: el modelo redondea o calcula una resta
  que el motor no devolvió. La respuesta vuelve con el motivo y se reescribe; como mucho, dos
  veces.
- **¿Por qué ReAct con JSON y no CodeAct?** Lo medimos: con 1,7B, 0/24 en código frente a 6/24 en
  JSON. Con el 27B sería otra historia: es trabajo futuro.
