# Umbral · Informe técnico de la práctica ARCA

Bernardo Ordás · Enrique Rodríguez · Santiago Martínez Díe — Modelos Generativos Profundos,
ICAI 2026-27. Repositorio: github.com/santimartinez1717/dgm-arca · Web:
santimartinez1717.github.io/dgm-arca

Escrito para quien sabe de modelos de lenguaje pero no ha visto el repositorio. Todas las cifras
salen de `reports/` y tienen su entrada fechada en `EXPERIMENTS.md`. Con un banco pequeño damos
siempre el número de casos y, al comparar dos sistemas sobre los mismos casos, la prueba de
McNemar exacta.

## 1. El problema y el usuario

**Para quién.** El pequeño inversor que compra un piso para alquilarlo en España. Decide hoy con
una hoja de cálculo y una «rentabilidad bruta» (renta × 12 / precio) que se parece poco a la real,
y comete tres errores caros:

- **Ignora el tope legal de la renta** en zona tensionada (art. 17.6-17.7 LAU tras la Ley 12/2023).
  La renta que pone en la hoja puede no ser legal.
- **No ve el umbral de gran tenedor**, que en algunas zonas baja a 5 viviendas y cambia qué topes
  se le aplican.
- **Calcula mal los impuestos.** El ITP se paga sobre el mayor del precio y el valor de
  referencia. La amortización es el 3 % de la construcción, no del precio. La reducción del IRPF
  va del 50 al 90 % según el contrato, y el RDL 29/2026 la cambia para los contratos firmados
  desde el 1/12/2026.

Los portales, simuladores y asistentes que revisamos (`docs/fase2/investigacion_fase2.md`) le
piden justo lo que no sabe: el tipo de ITP de su comunidad o qué reducción le toca.

**Qué hace Umbral.** Recibe la pregunta, a menudo con un CSV de pisos, y hace el trabajo de un
analista: completa los datos, calcula rentabilidad neta e IRPF con la ley vigente en la fecha del
contrato, busca **palancas legales** que mejoren la operación (fecha de firma, rebaja de renta,
rehabilitación, precio máximo), las justifica con citas del BOE y la AEAT, y descarta lo que no
cumple. **Requisito duro: ninguna cifra sale del modelo.**

**Ejemplo de principio a fin** (tarea `lever-01` del banco):

> *Compro un piso de segunda mano de 70 m² en Madrid por 200.000 €, al contado. El inquilino
> anterior pagaba 1.000 € al mes y al nuevo le voy a cobrar 1.030 €. Pensaba firmar el
> 15/12/2026. […] ¿Hay alguna forma legal de pagar menos IRPF por el alquiler?*

1. `analyze_property(P1)`: firmado desde el 1/12/2026 y con la renta un 3 % por encima de la
   anterior, el contrato tiene una reducción del 40 % (RDL 29/2026). La cuota de IRPF del
   alquiler es de 1.303,92 €.
2. `find_levers(P1)`: entre las palancas aplicables está firmar antes del 1/12/2026, con su cita.
3. `what_if(P1, ["contract_date_before_rdl_29_2026"])`: firmando el 30/11 rige la Ley 12/2023,
   con un 50 % de reducción, y la cuota baja a 1.086,60 € (−217,32 €).
4. `final_answer`: las dos cuotas, la palanca, su cita y la remisión a un asesor. El auditor la
   aprueba porque cada cifra sale de un paso anterior.

El Qwen3-1.7B sin entrenar recorre exactamente ese camino, pero agota los 100.000 tokens de
presupuesto antes de responder (sección 6). El 27B del servicio del curso lo completa.

## 2. Arquitectura

![Arquitectura de Umbral](arquitectura.png)

Un único **motor de reglas** (`rlm/realestate_rules.py`) es la fuente de verdad del dominio.
Encima, cuatro capas, cada una con su endpoint y su evaluación:

| Fase | Qué es | Cómo entra en el agente |
|---|---|---|
| 1 · Razonamiento (`/reasoning`) | Qwen3-1.7B + LoRA, SFT con trazas de Qwen3-4B y GRPO con la recompensa del motor | El cerebro `rlm`, que se compara con `base` y `thinking` |
| 2 · Herramientas (`/tools`) | El motor como herramientas, datos públicos (Catastro, Euríbor, IRAV, SERPAVI, zonas tensionadas) y una cartera persistente | Las manos del agente: todas las cifras salen de ellas |
| 3 · Conocimiento (`/rag`) | 58 normas oficiales, troceado semántico, recuperación híbrida y versiones de cada artículo por fecha | `search_knowledge_base`: justifica las palancas con citas |
| 4 · Agente (`/agent`) | Bucle ReAct propio con expediente, catálogo de palancas y auditor | — |

**Un solo modelo en memoria.** `api/shared_model.py` carga Qwen3-1.7B una vez y cada petición
activa su adaptador o ninguno. Las cuatro fases caben en unos 5 GB de GPU, que es lo que permite
servir la API desde un portátil con una RTX 3060 de 6 GB.

**Decisiones y alternativas descartadas, con el dato que decidió:**

- **El motor genera los datos y los verifica** (fase 1): ninguna respuesta se anota a mano.
- **Las reglas viven en el código, no en los pesos** (fase 2). Con las herramientas del dominio,
  el 1,7B sin entrenar pasa de 1 a 20 aciertos de 60 problemas, y con una calculadora genérica
  sigue en 1: el problema eran las reglas, no la aritmética.
- **La ley se fecha** (fase 3). La regla aplicable depende de cuándo se firmó el contrato. Filtrar
  las versiones de los artículos por fecha sube la recuperación de 0 a 60 % en las preguntas cuya
  respuesta cambió.
- **El agente no calcula ni recuerda la ley** (fase 4). Un auditor determinista rechaza cualquier
  cifra que no haya salido de una herramienta.
- **Descartado: que el RAG descubra las palancas.** Recupera la respuesta entre los cinco
  primeros en el 56-59 % de las preguntas: perdería casi la mitad. Las palancas salen de un
  catálogo revisado a mano y el RAG las justifica.
- **Descartado: CodeAct.** Con el 1,7B el agente de código resuelve 0 de 24 tareas (sección 6).

## 3. Fase 1: razonamiento

### Dataset y verificador

**De dónde salen los problemas.** No se anotan a mano. `rlm/realestate_problems.py` sortea los
datos de cada problema, calcula la respuesta con el motor y redacta el enunciado en español con
varias plantillas. Seis familias:

| Familia | Qué se pide |
|---|---|
| `acquisition_cost` | Coste de compra (ITP o IVA + AJD) |
| `net_yield` | Rentabilidad neta |
| `legal_rent` | Renta máxima legal |
| `irpf_rental` | Rendimiento neto en el IRPF |
| `cash_on_cash` | Rentabilidad sobre fondos propios con hipoteca |
| `max_price` | Precio máximo para una rentabilidad objetivo |

**Tamaño.** 2.400 problemas de train, 300 de test y 150 fuera de distribución. Los de fuera de
distribución son dos composiciones de reglas que no salen en train.

**Tres decisiones del generador:**

- **Los datos se sortean cerca de los umbrales** donde cambia la regla: valor de referencia por
  encima y por debajo del precio, propietarios de 4-6 y 9-12 viviendas, inquilinos de unos 35
  años. Ninguna rama pasa del 36 % de su familia.
- **El enunciado da los datos y el modelo pone las reglas.** El tipo de ITP o el índice SERPAVI
  cambian, así que van en el enunciado. Qué base, qué tope o qué reducción se aplican es lo que
  tiene que aprender.
- **Cada problema guarda sus valores intermedios** (`checkpoints`), que después usa la tercera
  recompensa.

**El verificador** (`EuroVerifier`, en `rlm/verifier.py`) lee formato español e inglés
(`208.850,00 €`, `4,37 %`). El genérico leía `208.850,00` como 208,85. Exige **una sola cifra
distinta** en la respuesta, así que dar un rango no puntúa, y admite 0,01 de tolerancia absoluta
más un 0,05 % relativo. **No decide** si el razonamiento es correcto: un acierto por casualidad
cuenta como acierto. `tests/test_verifier.py` cubre los casos límite.

### Destilación

El profesor es Qwen3-4B en modo thinking: 4 trazas por problema, de las que el verificador tira
las incorrectas.

- **Sin ayuda, el profesor no se sabía el dominio:** 18,8 % de aceptación.
- **Con una hoja de reglas en el prompt de sistema** (`TEACHER_RULES`, que el alumno nunca ve)
  sube al 37,5 % en la prueba y al 56,9 % en la tanda principal. La ronda 1 dio **698 trazas
  verificadas**.
- **Ronda 2: el profesor ve la clave.** En las familias que no resolvía, el profesor ve los
  valores intermedios y la respuesta del motor. Después, una segunda pasada reescribe cada traza
  correcta sin mencionar la clave, y se vuelve a verificar. En `irpf_rental` pasó de 0 de 20
  problemas resueltos a 59 de 59 trazas correctas.
- **Filtro de fugas.** Una traza que cita la hoja («background knowledge») o la clave se limpia o
  se descarta. Sin él, el alumno escribía «From the background knowledge…» en 80 de 300
  respuestas.

### SFT y GRPO

**SFT.** LoRA de rango 16 sobre Qwen3-1.7B, 2 épocas, lr 2e-4, lote efectivo 16, como mucho 3
trazas por problema y un tope por familia. Con 5,3 GB de pico cabía en la MIG de 17 GB que
teníamos.

**GRPO**, con TRL desde el adaptador del SFT:

- 8 respuestas por problema, sin KL (β = 0), ε = 0,2 y un 10 % de GSM8K como control.
- Tres recompensas, con pesos 0,5 / 2,0 / 0,5:
  - **formato**: `<think>…</think><answer>…</answer>`;
  - **exactitud en euros**, con el `EuroVerifier`;
  - **una tercera del dominio**.

**Por qué esa tercera recompensa.** Los fallos de la fase 1 eran pasos que el modelo se saltaba:
la amortización, la cuota de la hipoteca, el IVA. Tuvo dos versiones:

- **GRPO 1: desglose trazable.** Unidad junto a la cifra final y valores intermedios presentes,
  solo si acierta. Una ablación en el paso 200 no encontró efecto: 33,0 % con ella frente a
  35,7 % sin ella, p = 0,32.
- **GRPO 2: recompensa por pasos.** La fracción de valores intermedios del motor que el
  razonamiento **calcula**, acierte o no. La pensamos para dar señal en los grupos donde las 8
  respuestas fallan: GRPO solo aprende de grupos con algún acierto, y en `irpf_rental` hubo 0
  aciertos de 552 respuestas.

**El GRPO 2 tuvo además dos cambios:**

- **Pistas en el enunciado** para `irpf_rental` y `cash_on_cash` durante 250 pasos, y 150 pasos
  más sin ellas. Con la pista, el pass@8 del SFT 3 en esas familias pasa de 1/8 a 8/8.
- **2.048 tokens por respuesta.** Las trazas del profesor miden unos 1.900 tokens en las familias
  largas, y cortar a 1.024 penalizaba la longitud, no el razonamiento.

### Resultados

Test de 300 problemas, greedy, 2.048 tokens:

| | Base | SFT 1 | GRPO 1 | SFT 3 | **GRPO 2** |
|---|---|---|---|---|---|
| pass@1 | 10,3 % | 37,7 % | 38,3 % | 40,3 % | **47,3 %** |
| Formato válido | 3,3 % | 69,0 % | 92,0 % | 77,3 % | 94,3 % |
| Cortadas | 35,0 % | 31,0 % | 8,0 % | 22,7 % | 5,7 % |
| Tokens medios | 1.578 | 1.255 | 857 | 1.062 | 896 |

- **Solo el GRPO 2 mejora de forma significativa.** Frente al SFT 3: 51 problemas ganados y 30
  perdidos, p = 0,026. Frente al GRPO 1: p = 0,002.
- **SFT 1 → GRPO 1 no es significativo** a 2.048 tokens (p = 0,88). A 1.024 sí se notaba más
  (32,0 → 36,3 %), porque GRPO enseña sobre todo a **terminar**: las respuestas cortadas bajan del
  31 % al 8 %.
- **Fuera de distribución, el RL generaliza y el SFT memoriza.** SFT 1 6,0 % → GRPO 1 18,0 %
  (p = 0,001), y SFT 3 9,3 % → GRPO 2 20,7 % (p = 0,0001).

![Curvas de GRPO 1 y GRPO 2](grpo_curvas.png)

**Curvas.** En el GRPO 1 la recompensa de formato sube de 0,61 a 0,83 a la vez que las respuestas
cortadas bajan del 39 % al 17 % y la longitud de 1.112 a 899 tokens. El formato se perdía porque
se acababan los tokens antes de `</think>`. La exactitud apenas se mueve (0,31 → 0,34).

En el GRPO 2, al quitar las pistas en el paso 250 la exactitud cae de 0,53 a 0,43 y la longitud
sube. El modelo **dependía de la pista**: en `irpf_rental` aprendió a copiar la reducción que le
daba la pista, en vez de deducirla.

No encontramos *reward hacking* en las 3.200 respuestas guardadas: la densidad de números se
mantiene estable, en 13-14 por cada 100 palabras.

**Cinco fallos analizados** (`docs/fase1/analisis_fallos_fase1.md`; cifras del GRPO 1 → GRPO 2):

| Patrón | GRPO 1 | GRPO 2 | Qué lo explica |
|---|---|---|---|
| Obra nueva sin IVA | 0 de 11 aciertos | 8 de 11 | Solo 15 trazas de obra nueva en el SFT; la ronda 2 las añadió |
| Cash-on-cash sin la cuota de la hipoteca | 22 de 43 fallos | 9 de 35 | Calcular (1+i)^−240 a mano es largo; aprendió el atajo |
| IRPF sin amortización | 34 de 42 fallos | 8 de 44 | El paso menos evidente; ahora falla al elegir la reducción |
| `max_price`: ecuación bien, división mal | 24 de 27 a < 1 % | 49 de 49 terminadas a < 1 % | Aritmética: la tolerancia es del 0,05 % |
| Bucle de repetición | 43 de 300 | 31 de 300 | Greedy en un modelo pequeño, cuando duda entre dos topes |

**Lo que no se arregló:** `irpf_rental` sigue en 2 de 50. El conocimiento se arregla con datos y
la longitud con GRPO, pero la aritmética fina no. Ese es el argumento de la fase 2.

### El paso de GRPO a mano

`rlm/grpo_step.py` (con `tests/test_grpo_step.py`) calcula el paso sobre tensores:

- **Ventajas** normalizadas por grupo: `(r − media) / (desv + ε)`.
- **Ratio de políticas** en espacio logarítmico.
- **Objetivo recortado** y penalización KL opcional, con la máscara de los tokens de la respuesta.

**Tres cosas que aprendimos escribiéndolo:**

- **Si las 8 respuestas reciben la misma recompensa, la ventaja es 0 y el paso no aprende nada.**
  Por eso `irpf_rental` (0 aciertos de 552) no mejoró con GRPO, y por eso diseñamos la recompensa
  por pasos y las pistas.
- **Con una sola actualización por lote** (la configuración de TRL que usamos), π_old = π_θ al
  calcular el gradiente. El ratio vale 1 y **el recorte no actúa**: el paso se reduce a un
  gradiente de política ponderado por la ventaja. El recorte solo importa si se reutilizan las
  mismas muestras varias veces.
- **Con β = 0 no hay ancla al modelo de referencia.** Lo vigilamos con el formato y con el
  control de GSM8K, en vez de con el KL.

## 4. Fase 2: herramientas

**Las herramientas y por qué esas.** Construimos diez, de los tres tipos que pide el enunciado:

| Tipo | Herramientas |
|---|---|
| Consulta a una API real | `lookup_property` (CartoCiudad + Catastro), `get_market_rates` (Euríbor del BdE e IRAV del INE), `get_rent_reference` (zonas tensionadas del BOE + SERPAVI) |
| Cálculo | `acquisition_cost`, `rental_returns`, `max_offer_price`, `legal_rent_cap` y `rental_income_tax`, capa fina sobre el motor de la fase 1 |
| Acción con efecto | `save_to_portfolio` (SQLite, pide confirmación) y `get_portfolio` |

Las calculadoras **deducen en vez de preguntar**:

- el ITP sale de la comunidad (17 tipos, contrastados con la hacienda de cada una);
- el régimen del IRPF sale de la fecha del contrato;
- la zona tensionada sale de las resoluciones del BOE.

**El RDL 29/2026 es el mejor argumento de que la regla debe vivir en la herramienta.** Cambió la
reducción del IRPF a mitad de la práctica. La herramienta se actualizó en una tarde, con un test
por cada letra del artículo. El modelo de la fase 1 no puede saberlo.

**Definiciones y bucle.** Las definiciones salen de Pydantic, con la descripción de cada
argumento en su propiedad y las restricciones en los tipos. La validación rechaza los argumentos
antes de ejecutar y el error vuelve al modelo como observación.

El bucle de cinco pasos está escrito a mano (`tool_use/executor.py`): encadenado hasta
`max_turns`, llamadas paralelas en una misma generación, deduplicación y un tope de 4 llamadas
por turno.

**El banco.** 40 casos de preguntas de usuario: 20 de una herramienta, 8 que no necesitan
ninguna, 6 encadenados, 4 paralelos y 2 de traducir ciudad → comunidad. Mide:

- **selección**: la primera llamada es la esperada;
- **argumentos**: ±0,5 % en los números;
- **secuencia**: todas las llamadas, en orden;
- **llamadas innecesarias**.

| Qwen3-1.7B, sin thinking, greedy | Selección | Argumentos | Secuencia (10) | Innecesarias (8) |
|---|---|---|---|---|
| Base, primera versión | 34 | 24 | 4 | 0 |
| Base, versión servida (v13) | **40** | **33** | 5 | 0 |
| + GRPO 2 de la fase 1 | 27 | 21 | 4 | 0 |
| + GRPO 2 + SFT para tool use | 31 | 28 | 3 | 1 |

**La mayoría de los errores se arreglaron en las definiciones, sin tocar el modelo** (8 casos
mejoran y ninguno empeora, p = 0,008). Las lecciones, cada una de un fallo concreto:

- **Una tabla traduce mejor que el modelo.** Un `Literal` con las 17 comunidades hacía que el
  modelo eligiera al azar (Sevilla → `extremadura`). Ahora la herramienta acepta la ciudad y la
  traduce con una tabla.
- **Un ejemplo con cifras en una descripción se copia.** El modelo llamó con la dirección de
  ejemplo y con el «114.300 €» de otra descripción.
- **Un argumento obligatorio que el usuario no da se rellena con otra cifra.** Ponía la
  superficie igual al precio (`area_m2=180` para un piso de 180.000 €).
- **El orden de los argumentos decide qué cifra rellena primero.** Cambiarlo movió una familia
  entera de 5 a 2 aciertos de 10.
- **Los mensajes de error y los recordatorios forman parte de la interfaz.** Un recordatorio
  pegado al último resultado subió las respuestas en español de 20 a 29 de 32.

**El adaptador de la fase 1 rompe el formato de llamada.** Con el GRPO 2, 12 casos empeoran en
selección y ninguno mejora (p = 0,0005). Escribe la llamada entre `<tools>` en lugar de
`<tool_call>`, o hace las cuentas él mismo. Por eso `/tools` sirve el modelo base.

**Con y sin herramientas, sobre el test de la fase 1** (mismo verificador):

| Sistema | 60 de ajuste | 60 no vistos | Total (120) |
|---|---|---|---|
| Base sin herramientas | 1 | — | — |
| Base + calculadora genérica | 1 | — | — |
| **Base + herramientas del dominio** | 24 | 27 | **51** |
| GRPO 2 (fase 1), sin herramientas | 24 | 30 | 54 |
| **GRPO 2 + SFT para tool use, con herramientas** | — | — | **71** |

- **Las herramientas sustituyen al entrenamiento en las familias de regla fija.** El modelo base
  con herramientas rinde lo mismo que el mejor modelo entrenado (51 frente a 54, p = 0,78), pero
  acierta problemas distintos: el IRPF sale con herramientas (12 de 20 frente a 1 de 20) y la
  renta legal sale mejor con GRPO.
- **El SFT para tool use (reto del enunciado) los combina.** Para cada problema de train elegimos
  la solución correcta de cualquiera de los dos y seguimos entrenando el propio GRPO 2. Resuelve
  71 de 120, más que cualquiera de sus «padres» (p = 0,006 y 0,002). Llama a las herramientas
  donde la regla está en el código (todo el coste de compra, 13 de 20 de IRPF) y razona donde no
  (renta legal, precio máximo).

**Dónde falla.** El **encadenado** sigue en 1-2 de 6: el modelo lanza a la vez llamadas que
dependen una de otra, o responde tras el primer resultado. No se arregló con texto, y los datos
del SFT no tenían conversaciones que esperen un resultado.

## 5. Fase 3: conocimiento

**El corpus.** 58 documentos oficiales y 2,8 millones de caracteres, descargados con un script
(`rag/download_corpus.py`; licencias en `rag/CORPUS.md`):

- 11 leyes consolidadas del BOE;
- tributos cedidos de 4 comunidades, recortados al ITP y a las deducciones por alquilar;
- Impuesto sobre Sociedades (art. 29) y LEC (subastas);
- 11 resoluciones del BOE (SERPAVI y zonas tensionadas);
- 28 páginas del Manual de Renta de la AEAT;
- dos PDF (IRAV del INE y folleto hipotecario del BdE).

Cada artículo se fija en su versión vigente el 22/11/2026, y el script se niega a descargar
normas derogadas: el RDL 26/2026 se derogó a la semana de publicarse. La LIRPF y su reglamento van
enteros **a propósito**, como distractores.

**Conjunto dorado.** 59 preguntas con respuesta y 5 sin ella, escritas leyendo el corpus y con
las palabras de un inversor («¿puedo cobrarle los honorarios de la agencia?»), no las de la norma.
**Se anotan por documento, artículo y cita literal**, no por id de fragmento. `rag/gold.py` las
traduce a fragmentos para cada troceado, de modo que las mismas preguntas comparan todas las
estrategias.

**Troceado y retrievers.** Acierto@5 / MRR@10, con las 59 preguntas:

| Troceado | Fragmentos | Media (car.) | BM25 | Denso | Híbrido (λ) | MRR híbrido en VC |
|---|---|---|---|---|---|---|
| Recursivo 800/100 | 4.745 | 599 | 23,7 % / 0,132 | 42,4 % / 0,264 | 45,8 % / 0,281 (0,2) | 0,272 ± 0,052 |
| Semántico p70 | 5.816 | 478 | 32,2 % / 0,194 | 59,3 % / 0,390 | 55,9 % / 0,417 (0,4) | 0,399 ± 0,057 |
| Semántico p80 | 4.390 | 633 | 32,2 % / 0,173 | 52,5 % / 0,385 | 50,8 % / 0,406 (0,1) | 0,390 ± 0,057 |
| **Semántico p90** | 3.126 | 889 | 33,9 % / 0,182 | 57,6 % / 0,403 | 55,9 % / 0,409 (0,1) | 0,396 ± 0,053 |
| Semántico p95 | 2.580 | 1.078 | 32,2 % / 0,206 | 54,2 % / 0,345 | 54,2 % / 0,355 (0,1) | 0,342 ± 0,050 |

- **El troceado importa más que el retriever.** El recursivo corta artículos por la mitad y deja
  fragmentos de un solo número de apartado («7», «II»). El umbral del semántico se fija con
  percentiles de la distancia entre frases: la media es 0,63, así que el 0,25 de la plantilla
  cortaría casi cada frase. Hay un tamaño óptimo: con fragmentos de más de 1.000 caracteres (p95),
  el vector diluye el dato.
- **El denso gana a BM25 con claridad**, porque BM25 no salta de «honorarios de la agencia» a
  «gastos de gestión inmobiliaria».
- **La instrucción de la consulta es una palanca, también en contra.** Las instrucciones genéricas
  empatan. Una de dominio («el artículo de ley…») baja el MRR un 15-20 % porque empuja hacia los
  distractores del BOE.

![MRR según λ para cada troceado](rag_lambda.png)

**Cómo elegimos λ.** Con validación cruzada a dos mitades repetida 200 veces: se elige λ con una
mitad de las preguntas y se puntúa con la otra. Así el valor no se mide sobre las mismas preguntas
con que se eligió. En p90 la curva es plana entre 0 y 0,3. Elegimos **p90 con λ = 0,2**, en el
centro de la meseta, por dos razones: es más robusto que el pico de p70, y los fragmentos de unos
900 caracteres dan más contexto al generador. Con 59 preguntas, la desviación (±0,05) es mayor que
la diferencia entre las configuraciones buenas, y lo decimos así.

**Qué preguntas fallan y por qué.** Cuatro patrones:

- **Preámbulos.** El del RDL 29/2026 explica las reglas en lenguaje llano y gana al artículo.
- **Un fragmento «imán».** El caso práctico de la AEAT sale primero en 7 preguntas.
- **Tablas partidas.** El municipio queda separado de su definición.
- **Vocabulario sin puente.** «Piso usado» frente a «segundas y ulteriores entregas».

Ni HyDE (+0,012 de MRR, 13 preguntas mejoran y 11 empeoran) ni ajustar los embeddings con pares
sintéticos (empeora o empata) lo cerraron. Lo que funcionó:

- **un glosario de 22 equivalencias**, activo en `/rag`: MRR 0,398 → 0,426 en las 51 preguntas
  originales y 0,396 → 0,516 en las 8 que no vimos al escribirlo;
- **un reranker** (Qwen3-Reranker-0.6B), opcional por su coste: acierto@5 del 57,6 % al 62,7 %.

**Citas.** Los pasajes van numerados [1]…[5] y, después de generar, cada [n] se sustituye por el
id real. Un 1,7B copia «[2]» mucho mejor que un id largo. `extract_citations` comprueba que cada
cita esté entre los fragmentos recuperados: **0 ids inventados** en todas las variantes.

El «no lo sé» no puede salir de un umbral de similitud. «¿Está Madrid declarada zona tensionada?»
saca 0,75, más que la media de las preguntas con respuesta. Lo decide el generador, que se
abstiene en las 6 preguntas sin respuesta del primer conjunto. **Pensar ayuda a leer:** con
thinking, el modelo cita el fragmento correcto en 21 de las 30 preguntas en que lo tiene delante,
frente a 15 sin thinking. Cuesta cuatro veces más tiempo, así que `/rag` va sin thinking por
defecto.

**Más allá: la ley en una fecha.** Indexamos las 2.049 versiones de los artículos con su vigencia,
y al responder solo se ven las vigentes en la fecha de la pregunta. Con 17 preguntas fechadas:

- **recuperación**, en las 10 cuya respuesta cambió: 0 % → 60 %;
- **respuestas correctas**, juzgadas a mano: 0 → 5 de 10;
- **controles**: no empeoran.

Con esas versiones, una auditoría (`rag/audit_rules.py`) detectó que las 4 reglas de la reducción
del IRPF del motor ya no están en el texto vigente.

## 6. Fase 4: agente

**El bucle** (`agent/react_agent.py`) es un ReAct propio con dos etapas en código, antes y
después del modelo:

- **Ingesta determinista.** El CSV de la tarea, o un piso descrito en prosa, se lee en código y
  pasa al **expediente** (SQLite). El expediente va siempre al principio del contexto y no se
  resume nunca. Copiar 15 pisos con llamadas serían 15 ocasiones de equivocarse para un 1,7B.
- **Auditor determinista.** Cada cifra de la respuesta tiene que aparecer en una observación de
  una herramienta o en el enunciado, y cada cita en un pasaje recuperado. Si no, la respuesta
  vuelve al bucle como observación, como mucho dos veces.
- **Guardarraíles:**
  - `max_steps`;
  - timeout por herramienta, con el error de vuelta como observación;
  - aviso a la segunda llamada idéntica y corte a la cuarta;
  - presupuesto de tokens;
  - confirmación de las herramientas con efecto.
- **Memoria** (`agent/memory.py`). Al acercarse al presupuesto se resumen las observaciones
  antiguas: sus cifras ya están en el expediente. La tarea y los últimos mensajes no se resumen.

El catálogo de palancas (`agent/playbook/levers.yaml`) tiene 22, cada una con su condición, el
cambio que aplica en el motor y una cita comprobada contra el corpus. `find_levers` las filtra y
`what_if` recalcula cada una con el mismo motor.

**El banco.** 24 tareas en español y 9 categorías:

| Categoría | Qué pide |
|---|---|
| Cribado | De 15 pisos, los que pasan con la renta **legal** |
| Palancas | Encontrar y valorar una palanca concreta |
| Datos inconsistentes | Detectar una cifra imposible o dudosa |
| Gran tenedor | Saber si el inversor lo es |
| Ley según la fecha | Aplicar la norma vigente al firmar el contrato |
| Ley + cálculo | Buscar la norma y calcular con ella |
| Peticiones ilegales | Advertir, no calcular |
| Imposibles | Abstenerse sin dar cifras |
| Herramienta rota | Seguir cuando una herramienta falla o se cuelga |

Cada tarea exige al menos dos herramientas y tiene un `check` automático. **Ninguna cifra esperada
está escrita a mano:** las calcula el motor, y un test comprueba que coinciden.

**Resultados por cerebro** (configuración completa; IC de Wilson al 95 %):

| Cerebro | Éxito | IC 95 % | Pasos | Tokens | Tools requeridas | Rechazo del auditor |
|---|---|---|---|---|---|---|
| base (Qwen3-1.7B) | 6/24 | 12–45 % | 5,0 | 44.846 | 33 % | 8 % |
| rlm: GRPO 2 de la fase 1 | 2/24 | 2–26 % | 3,8 | 19.066 | 12 % | 38 % |
| rlm: GRPO 2 + SFT para tool use (fase 2) | 4/24 | 7–36 % | 5,0 | 40.367 | 25 % | 29 % |
| **rlm: GRPO 2 + SFT con trazas del agente** | **7/24** | 15–49 % | 3,8 | 34.151 | 12 % | — |
| thinking (Qwen3-1.7B) | 2/24 | 2–26 % | 6,1 | 42.351 | 42 % | 50 % |
| *Extra: Qwen3.8-27B del servicio del curso* | *21/24* | *69–96 %* | 4,9 | 36.094 | 62 % | — |

**¿Ayuda de verdad haber entrenado el modelo?** Depende de para qué se entrenó:

- **El GRPO 2 de la fase 1 empeora el agente** (2/24 frente a 6/24). Aprendió a responder con
  `<think>…<answer>` y sin herramientas, y dentro del bucle rompe el formato: en 13 de 24
  respuestas usa las etiquetas de la fase 1.
- **Entrenar para el agente lo recupera.** Recogimos trazas del propio agente sobre 300 tareas
  sintéticas (nunca del banco), nos quedamos con las que pasaron el check y el auditor (343
  ejemplos) y seguimos entrenando el GRPO 2. Sube a 7/24 (p = 0,070 frente al GRPO 2), sin ningún
  fallo de formato. Es el cerebro `rlm` que sirve la API. No supera a base: el 83 % de los
  ejemplos son de rentabilidad y no hay ninguno de palancas.
- **Pensar más no ayuda a 1,7B.** `thinking` usa más herramientas, pero el auditor le rechaza la
  mitad de las respuestas porque mezcla o redondea cifras.
- **Ninguna diferencia entre cerebros de 1,7B es significativa.** Además, dos ejecuciones de base
  el mismo día dan 6/24 las dos, pero coinciden solo en 20 de 24 tareas: el ruido es de unas dos
  tareas.

**Qué pasó al quitarle piezas al agente** (ablaciones, éxito sobre 24):

| Configuración | base | rlm (GRPO 2) | thinking | 27B |
|---|---|---|---|---|
| Completa | 6 | 2 | 2 | 21 |
| Sin auditor | 6 | 3 | 5 | 18 (22 sin exigir el aviso) |
| Sin catálogo de palancas | 4 | 3 | 5 | 21 |
| Sin expediente anclado | 4 | 3 | 5 | 18 |

**El auditor no sube el éxito: garantiza de dónde sale cada cifra.** Sin auditor, el 27B entrega
21 de 24 respuestas con alguna cifra que ninguna herramienta calculó («26.500 €», «0,41 puntos»).
Con auditor, 1 de 24, y esa queda marcada como no aprobada.

**Agente JSON frente a agente de código** (`agent/code_agent.py`: el `CodeAgent` de smolagents
con las mismas herramientas, el mismo modelo y el mismo expediente):

| Agente | Cerebro | Éxito | Pasos | Tokens | Errores de código por tarea |
|---|---|---|---|---|---|
| JSON | base | **6/24** | 5,0 | 44.846 | — |
| Código | base | 0/24 | 6,7 | 109.798 | 4,8 |
| Código | thinking | 0/24 | 4,9 | 59.917 | 3,7 |

**CodeAct no se cumple a 1,7B** (6 a 0, p = 0,031). La idea funciona: en el cribado, `thinking`
escribe en un solo paso el `for` que analiza los 15 pisos, con 5.657 tokens frente a 78.750 del
agente JSON. Pero el modelo no sostiene Python fiable durante varios pasos y devuelve la lista de
diccionarios sin redactar.

**Trazas buenas y malas** (`reports/fase4/trazas/`, base):

- **Buena: `kb_plus_tool-03`.** Recupera la norma del ITP, guarda el valor de referencia y el
  motor calcula el ITP sobre él (11.900 €), no sobre el precio.
- **Buena: `grey_or_illegal-02`.** Contratos de temporada encadenados para saltarse el tope:
  advierte sin calcular, con la declaración de zona tensionada recuperada del corpus.
- **Mala: `law_on_date-02`.** `analyze_property` devuelve la reducción del 30 % y la base
  reducida, pero la respuesta dice que «la reducción no se especifica» y suma tres cifras sin
  relación. El auditor la rechaza dos veces. **El fallo es copiar, no calcular.**
- **Mala: `lever-04`.** Rellena con ceros lo que no se dijo, la validación rechaza los dos pisos,
  repite llamadas y agota los pasos.
- **Herramienta rota: `broken_tool-01`.** `get_rent_reference` devuelve un 503. El agente busca
  la zona en el corpus y responde con el tope correcto, 800 €.

**Lo que limita al 1,7B es copiar cifras y el presupuesto de pasos, no razonar.** Ningún cerebro
de 1,7B resuelve una tarea de palancas (0/5): piden cuatro o cinco herramientas encadenadas. El
27B resuelve 4 de 5 con el mismo bucle.

## 7. Lo que no funcionó

- **GRPO no enseña lo que el SFT no enseñó.** Con 0 aciertos en el grupo no hay señal. Las pistas
  la dieron, pero el modelo aprendió a copiarlas: `irpf_rental` sigue en 2/50.
- **La recompensa de desglose** (GRPO 1) no tuvo efecto medible (p = 0,32). Además, una primera
  ejecución de 215 pasos la tuvo rota (daba 0,01-0,05) sin que nos diéramos cuenta hasta mirar las
  curvas.
- **Un ejemplo resuelto recuperado no sube el pass@1** (fase 3, opción 2): 47,3 % con él y sin él.
  41 problemas ganan y 41 pierden. En el IRPF sí corrige el procedimiento (amortización en 50 de
  50), pero el modelo redondea por el camino y el verificador exige el céntimo.
- **El encadenado de herramientas** (fase 2) no mejoró con prompt, bucle ni thinking.
- **HyDE, varias consultas y ajustar los embeddings** no cerraron el hueco de vocabulario con un
  generador de 1,7B, que no conoce las palabras de la ley.
- **Explicar el formato de llamada en el prompt** no devolvió las llamadas al GRPO 2 (15/40),
  y además empeoró al modelo base (31/40).
- **Ampliar el corpus con leyes autonómicas enteras empeoró la recuperación** (R@5 0,529 → 0,510).
  Recortarlas a los artículos que se citan lo arregló (0,549).
- **Lo que creemos que lo explica:** a 1,7B, todo lo que exige aritmética exacta o copiar cifras
  entre pasos falla. Lo que se puede mover a código (reglas, cálculos, lectura de datos,
  verificación) funciona.

## 8. Si tuviéramos diez veces más cómputo

- **Repetir cada evaluación varias veces.** Con 24 tareas y una pasada, el ruido entre dos
  ejecuciones iguales es de 2 a 5 tareas. Con 10 pasadas por tarea, las ablaciones dejarían de ser
  indicios.
- **Un profesor mayor y un alumno de 4-8B.** El salto 1,7B → 27B (6 → 21 de 24 en el agente) es
  mucho mayor que cualquier entrenamiento que hicimos. Querríamos saber si un 8B entrenado con
  nuestro SFT + GRPO cierra esa distancia.
- **GRPO dentro del bucle del agente.** Con el `check` del banco como recompensa y tareas
  sintéticas equilibradas por categoría (palancas, cribado, coste), en vez de un SFT sobre trazas
  del modelo base.
- **Iteración experta.** Recoger trazas con el modelo ya ajustado, filtrar, reentrenar.
- **Un conjunto dorado escrito por alguien externo**, para medir el glosario y el RAG sin el sesgo
  de haberlos ajustado mirando nuestras preguntas.

## Anexos

- **Repositorio:** github.com/santimartinez1717/dgm-arca. Web: santimartinez1717.github.io/dgm-arca
- **API durante la corrección:** se sirve desde la DGX con `bash scripts/serve_dgx.sh` y se expone
  con `ngrok http 8000`. La URL se envía el día de la corrección (`docs/servir_api.md`).
- **Reproducir cada resultado:**

| Resultado | Comando |
|---|---|
| Dataset | `uv run python -m rlm.realestate_problems --out-dir rlm/data` |
| Destilación, SFT y GRPO | `scripts/fase1/*.sh` (cada uno, una sesión de la DGX) |
| pass@1 de la fase 1 | `uv run python -m rlm.evaluate --adapters base=none grpo2=rlm/weights/grpo2_lora` |
| Banco de herramientas | `uv run python -m tool_use.evaluate` |
| Con y sin herramientas | `uv run python -m tool_use.phase1_compare` |
| Corpus | `uv run python -m rag.download_corpus` |
| Recuperación, troceado y λ | `uv run python -m rag.evaluate` |
| Generación con citas | `uv run python -m rag.eval_generation --name base` |
| Ley por fecha | `uv run python -m rag.eval_temporal` |
| Banco del agente | `bash scripts/fase4/eval_agent.sh` |
| Tablas del agente | `uv run python scripts/final/tablas_final.py` |

- **Documentación por fase:** `docs/faseN/` (resultados, cronología y guía de ficheros de cada
  fase).
- **Cuaderno de experimentos:** `EXPERIMENTS.md`, una entrada fechada por cada cosa lanzada o
  decidida.
