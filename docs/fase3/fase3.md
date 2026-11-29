# Fase 3 · Conocimiento: lo que hicimos y por qué

Endpoint: `POST /rag`. Código en [`rag/`](../../rag/), tests en
[`tests/test_rag_retrieval.py`](../../tests/test_rag_retrieval.py),
[`tests/test_gold.py`](../../tests/test_gold.py), [`tests/test_temporal.py`](../../tests/test_temporal.py),
[`tests/test_audit_rules.py`](../../tests/test_audit_rules.py) y
[`tests/test_download_corpus.py`](../../tests/test_download_corpus.py). El detalle de cada paso,
con fechas, está en [EXPERIMENTS.md](../../EXPERIMENTS.md).

## 1. Qué aporta esta fase que no hacen las otras dos

La fase 1 congela el conocimiento en los pesos y la fase 2 lo escribe en el código de las
herramientas. Las dos fallan igual cuando la ley cambia, y en este dominio la ley cambia
continuamente. Mientras hacíamos esta fase, el Congreso derogó el RDL 26/2026 a la semana de
publicarse y el RDL 29/2026 reescribió la reducción del IRPF por alquiler. Además, la regla
que se aplica depende de **cuándo** se firmó el contrato.

Por eso la fase tiene dos partes:

1. **El RAG que pide el enunciado**, sobre 58 documentos oficiales. Responde la «cola larga»
   que ninguna herramienta cubre: alquiler de temporada, por habitaciones, seguro de impago,
   plusvalía, IBI de pisos vacíos, pisos turísticos en la comunidad… Responde con citas.
2. **El derecho aplicable en una fecha** (sección 8). Indexamos cada versión de cada artículo
   del BOE con las fechas en que estuvo en vigor, y al responder solo se ven las versiones
   vigentes en la fecha de la pregunta. Con esas mismas versiones, una auditoría comprueba si
   el motor de reglas de las fases 1 y 2 sigue de acuerdo con la ley vigente.

## 2. Corpus

58 documentos y 2,8 millones de caracteres, descargados con un script
([`rag/download_corpus.py`](../../rag/download_corpus.py)). Fuentes, licencias y decisiones en
[`rag/CORPUS.md`](../../rag/CORPUS.md).

| Fuente | Docs | Cómo |
|---|---|---|
| Leyes consolidadas del BOE (LAU, Ley 12/2023, RDL 29/2026, LIRPF y reglamento, ITP, Catastro, crédito inmobiliario, propiedad horizontal, IBI y plusvalía, IVA) | 11 | API de datos abiertos; un `### Artículo N` por artículo |
| Tributos cedidos de Madrid, Cataluña, Andalucía y Valencia (solo el ITP y, en Madrid, las deducciones por alquilar), Impuesto sobre Sociedades (art. 29) y LEC (subastas, arts. 643-675) | 6 | Igual, recortadas a esos artículos |
| Resoluciones del BOE: sistema de índices de referencia (SERPAVI) y zonas tensionadas | 11 | `diario_boe/xml.php` |
| Manual práctico de Renta 2025 de la AEAT (alquileres e imputación de rentas) | 28 | HTML de la sede, solo el contenido |
| Metodología del IRAV (INE) y folleto hipotecario del Banco de España | 2 | PDF |

Tres decisiones que importan:

- **Versión fijada.** Cada artículo se toma en la versión vigente el 22/11/2026 (`--as-of`), no
  en la última publicada. Así dos descargas dan el mismo corpus y el conjunto dorado no se queda
  apuntando a un texto que ya no existe.
- **Nada derogado.** El script se niega a descargar una ley con `estatus_derogacion = S`. No
  toma por vigente una versión sin fecha: el art. 6 bis del reglamento del IRPF tiene una.
- **Distractores a propósito.** La LIRPF y su reglamento van enteros, aunque la mayor parte no
  trate de alquileres. El 91 % de los fragmentos son del BOE.

**El corpus se amplió el 23-24/11** con las seis fuentes autonómicas, de Sociedades y de
subastas que citan las palancas del agente de la fase 4 (EXPERIMENTS.md, issue #13). Con las
leyes autonómicas enteras la recuperación empeoraba: tienen un «tipo de gravamen» por cada
impuesto cedido y diluían el ranking de la ley estatal. Recortadas a los artículos que se citan,
no empeora (sección 5). Las cifras de las secciones 4 a 6 y del reranker son del corpus
ampliado. Las de la generación (sección 7), la fecha (sección 8) y los demás extras se midieron
el 23/11 con los 52 documentos iniciales, y lo indicamos donde aparecen.

## 3. Conjunto dorado

59 preguntas con respuesta y 5 sin ella ([`rag/gold/`](../../rag/gold/), formato y criterios en
su [README](../../rag/gold/README.md)). Las 51 primeras son de la fase 3. Las 8 últimas (`ccaa-*`,
`lis-01` y `lec-*`) se añadieron con el corpus ampliado. Una de las 6 preguntas sin respuesta, el
ITP de la Comunidad de Madrid, pasó a tenerla y ahora es `ccaa-01`. Las escribimos leyendo el corpus, con las palabras de quien
compra para alquilar y no con las de la norma: «¿puedo cobrarle los honorarios de la agencia?»,
no «gastos de gestión inmobiliaria».

**Se anota por artículo y cita literal, no por id de fragmento.** Los ids cambian con cada
troceado. [`rag/gold.py`](../../rag/gold.py) traduce cada cita a los fragmentos que la contienen
para el troceado que se evalúe, de modo que las mismas preguntas comparan todas las
estrategias. Siete preguntas tienen dos o tres sitios igual de válidos: la amortización del
3 % está en la ley, en el reglamento y en el manual de la AEAT.

**Acierto@k** = la respuesta está entre los k primeros: cualquiera de los fragmentos que tienen
la cita, porque una cita corta suele caber entera en dos fragmentos solapados. Damos también el
`recall@k` de clase (fracción de fragmentos relevantes) y el MRR hasta el puesto 10. **No hay que
mezclarlos:** las entradas de la fase 4 en EXPERIMENTS.md dan el `recall@5` («R@5 0,549»). Para la
misma configuración, el acierto@5 es más alto, porque una pregunta con dos fragmentos relevantes
cuenta como acierto con uno solo.

## 4. Troceado

![Distancia entre frases consecutivas de la LAU](../../reports/fase3/phase3_semantic_distances.png)

El troceado semántico corta donde la distancia coseno entre frases consecutivas supera un
umbral. La distancia media en nuestro corpus es 0,63: el 0,25 de la docstring cortaría en casi
cada frase. Probamos el umbral en los percentiles 70, 80, 90 y 95. Las frases de más de 1.500
caracteres (las filas de las tablas de zonas tensionadas) se cortan antes por espacios.

Acierto@5 y MRR de cada retriever con el corpus ampliado y las 59 preguntas
([`reports/fase3/phase3_eval_corpus58.json`](../../reports/fase3/phase3_eval_corpus58.json); la
medición del 23/11 con 52 documentos y 51 preguntas, en
[`phase3_eval.json`](../../reports/fase3/phase3_eval.json), da las mismas conclusiones):

| Troceado | Fragmentos | Media (car.) | BM25 | Denso | Híbrido (λ) | MRR del híbrido en validación cruzada |
|---|---|---|---|---|---|---|
| Recursivo 800/100 | 4.745 | 599 | 23,7 % / 0,132 | 42,4 % / 0,264 | 45,8 % / 0,281 (0,2) | 0,272 ± 0,052 |
| Semántico p70 (0,7634) | 5.816 | 478 | 32,2 % / 0,194 | **59,3 %** / 0,390 | 55,9 % / **0,417** (0,4) | **0,399** ± 0,057 |
| Semántico p80 (0,7906) | 4.390 | 633 | 32,2 % / 0,173 | 52,5 % / 0,385 | 50,8 % / 0,406 (0,1) | 0,390 ± 0,057 |
| **Semántico p90 (0,8218)** | 3.126 | 889 | 33,9 % / 0,182 | 57,6 % / 0,403 | 55,9 % / 0,409 (0,1) | 0,396 ± 0,053 |
| Semántico p95 (0,8452) | 2.580 | 1.078 | 32,2 % / 0,206 | 54,2 % / 0,345 | 54,2 % / 0,355 (0,1) | 0,342 ± 0,050 |

Los umbrales se movieron una milésima con el corpus nuevo. `/rag` usa el p90 del corpus ampliado,
0,8218 (3.126 fragmentos, la fila evaluada). Hasta el 29/11 usaba 0,8215, el p90 del corpus del
23/11, que con el corpus ampliado da 3.141 fragmentos.

- **El troceado importa más que el retriever.** El recursivo corta artículos por la mitad y
  deja fragmentos de un solo número de apartado («7», «II»). El semántico respeta mejor las
  unidades de la ley.
- **Hay un punto óptimo de tamaño.** Con fragmentos de más de 1.000 caracteres (p95) el vector
  diluye el dato concreto y la recuperación baja.

## 5. Retrievers y λ

Los tres retrievers están en [`rag/retriever.py`](../../rag/retriever.py):

- **BM25**, el de la plantilla.
- **Denso**, con Qwen3-Embedding-0.6B. La matriz se guarda en `rag/index/` con un nombre que
  depende del modelo y de cada fragmento: un troceado nuevo tiene su propio fichero y el mismo
  no se embebe dos veces.
- **Híbrido**: `λ·s_bm25 + (1−λ)·s_denso` sobre los 20 primeros de cada uno, con las
  puntuaciones reescaladas a [0, 1].

![MRR según λ para cada troceado](../../reports/fase3/phase3_lambda.png)

**λ se elige con validación cruzada:** se elige con la mitad de las preguntas y se puntúa con
la otra mitad, 200 veces. Elegirlo y medirlo sobre las mismas preguntas inflaría el resultado.

- **El denso gana a BM25 con claridad.** Las preguntas usan las palabras de un inversor y BM25
  no salta de «honorarios de la agencia» a «gastos de gestión inmobiliaria».
- **El híbrido aporta poco y depende del troceado.** Con fragmentos pequeños (p70) mejora al
  denso también en validación cruzada. Con p90 la curva es plana entre λ = 0 y 0,3.
- **Configuración elegida: semántico p90 con λ = 0,2**, en el centro de esa meseta. La meseta
  es más robusta que el pico de p70, y los fragmentos de unos 900 caracteres dan más contexto
  al generador. Con 59 preguntas, la desviación de la validación cruzada (±0,05) es mayor que
  la diferencia entre las configuraciones buenas: no hay un ganador claro y lo decimos. Con el
  corpus ampliado, la validación cruzada vuelve a elegir λ entre 0 y 0,2.

## 6. La instrucción de la consulta

Qwen3-Embedding embebe la consulta con una instrucción. Probamos seis sobre el troceado p90
(corpus ampliado, 59 preguntas):

| Instrucción | Acierto@5 | MRR | MRR respuesta en el BOE | MRR resto | Top-5 del BOE / AEAT |
|---|---|---|---|---|---|
| Ninguna | 59,3 % | 0,419 | 0,450 | 0,347 | 193 / 61 |
| Por defecto (inglés, genérica) | 57,6 % | 0,403 | 0,434 | 0,332 | 182 / 71 |
| Genérica en español | 57,6 % | 0,412 | 0,448 | 0,331 | 190 / 62 |
| De dominio en español | 49,2 % | 0,342 | 0,394 | 0,222 | 218 / 33 |
| De dominio en inglés | 47,5 % | 0,342 | 0,399 | 0,213 | 209 / 30 |
| Equivocada («mismo estilo informal») | 52,5 % | 0,395 | 0,421 | 0,336 | 164 / 86 |

Las genéricas (en inglés, en español o ninguna) quedan empatadas. **Una instrucción de dominio
empeora el MRR un 15-20 %, igual en inglés que en español: no es el idioma, es el contenido.**
Se reproduce con los dos corpus. Pedir «el artículo de ley, la norma o el pasaje oficial» empuja
los resultados hacia el BOE (218 de los 295 fragmentos que salen entre los cinco primeros, frente
a 182). Las preguntas que se responden con la AEAT o los
PDF caen de 0,33 a 0,22 de MRR, y las del BOE también bajan, porque las tapan los distractores
de la LIRPF y su reglamento. La instrucción es una palanca real, también en contra. Nos
quedamos con la instrucción por defecto: «ninguna» saca una pregunta más entre los cinco
primeros, una diferencia que con 59 preguntas es ruido.

## 7. Generación con citas

[`rag/generate.py`](../../rag/generate.py) recupera los 5 primeros fragmentos, construye el prompt
de clase con ellos y genera con Qwen3-1.7B. Tres cambios sobre la plantilla, cada uno por un
fallo que vimos:

- **La plantilla está en español.** Con la inglesa, el modelo contestaba en inglés la mitad de
  las preguntas.
- **Citas numeradas.** Los pasajes van como [1]…[5] y, después de generar, cada [n] se cambia
  por el id real del fragmento. Un modelo de 1,7B copia «[2]» mucho mejor que
  «[d0a26f8298-0079]», y con ids largos citaba «artículo 36» en su lugar. La comprobación de
  que las citas existen sigue siendo la de la plantilla (`extract_citations`). Además,
  [`rag/eval_generation.py`](../../rag/eval_generation.py) cuenta los ids inventados: ninguno en
  ninguna variante.
- **Abstención solo si ningún pasaje trata la pregunta.** Con «si la información no basta,
  dilo», abría respuestas correctas con «no se especifica…».

El «no lo sé» no puede salir de un umbral de similitud. «¿Está Madrid declarada zona
tensionada?» saca 0,75 de similitud con su mejor fragmento, por encima de la media de las
preguntas que sí tienen respuesta (0,66). Lo tiene que decidir el generador, y lo hace: se
abstiene en las 6 preguntas sin respuesta.

Tres generadores sobre las 57 preguntas del 23/11 (corpus de 52 documentos), con la misma
recuperación (semántico p90, híbrido λ = 0,2, cinco primeros). El fragmento relevante está entre
los cinco en 30 de las 51 preguntas respondibles (`reports/fase3/phase3_generation_{base,base_think,rlm_think}.json`):

| | Qwen3-1.7B | Qwen3-1.7B con pensamiento | Modelo de la fase 1 (GRPO 2) con pensamiento |
|---|---|---|---|
| Cita algún fragmento | 76,5 % | **88,2 %** | 74,5 % |
| Cita el relevante, cuando se recuperó | 50,0 % | **70,0 %** | 46,7 % |
| Cifras de la referencia en la respuesta, cuando se recuperó | 39,1 % | **43,5 %** | 30,4 % |
| Se abstiene teniendo el fragmento delante | 6,7 % | **3,3 %** | 6,7 % |
| Se abstiene sin el fragmento (lo correcto) | 33,3 % | 33,3 % | 14,3 % |
| Se abstiene en las 6 sin respuesta | **100 %** | **100 %** | 83,3 % |
| Ids inventados | 0 | 0 | 0 |
| Razonamiento cortado sin cerrar | 0 | 2 | 10 |
| Tiempo para las 57 (MIG) | **9 min** | 35 min | 31 min |

- **Pensar ayuda a leer.** Con pensamiento, el modelo cita el fragmento correcto en 21 de las 30
  preguntas en que lo tiene delante, frente a 15 sin pensamiento. Cuesta cuatro veces más de
  tiempo. `/rag` va **sin pensamiento por defecto**, porque la API se sirve desde un portátil;
  `ARCA_RAG_THINKING=1` lo activa.
- **El modelo de la fase 1 es peor generador de RAG que el base.** GRPO le enseñó a razonar
  largo y en inglés para hacer cuentas. Aquí agota los 1.536 tokens sin cerrar el razonamiento
  en 10 de 57 preguntas, cita menos y acierta menos cifras. Fuera de su tarea, el entrenamiento
  no se transfiere a leer y citar. Es un primer dato para la pregunta de la fase 4 de si ayuda
  haber entrenado el modelo.
- La «coincidencia de cifras» es una aproximación barata: no ve paráfrasis («una mensualidad»
  frente a «un mes») ni penaliza cifras de más. Las respuestas están guardadas para leerlas.

La abstención se mide aparte según se recuperara o no el fragmento con la respuesta. Si no se
recuperó, decir «no lo sé» es lo correcto.

## 8. El derecho aplicable en una fecha

[`rag/temporal.py`](../../rag/temporal.py). El XML consolidado del BOE guarda todas las versiones de
cada artículo. **En una fecha rige la última versión, en el orden del documento, con fecha de
vigencia anterior o igual.** El orden del documento importa por tres casos que aparecen en
nuestro corpus:

- un decreto-ley derogado deja una versión «restaurada» con fecha anterior a otra posterior;
- una reforma ya publicada puede tener fecha futura (art. 85 LIRPF, 2027);
- hay versiones sin fecha.

De cada versión guardamos sus intervalos de vigencia: 2.049 versiones y 8.208 fragmentos.

La fecha se lee de la pregunta («en 2017», «el 10 de enero de 2019», «antes de mayo de 2023»);
si no hay ninguna, se usa la de hoy. Con `ARCA_RAG_TEMPORAL=1`, `/rag` cambia los artículos del
BOE por sus versiones vigentes en esa fecha, deja igual la AEAT, las resoluciones y los PDF,
avisa al modelo de la fecha aplicada y la devuelve en el campo opcional `law_date`.

**17 preguntas con fecha** ([`rag/gold/temporal.jsonl`](../../rag/gold/temporal.jsonl)), casi todas
en pares que solo se distinguen por la fecha:

| Pregunta | Una fecha | Otra fecha |
|---|---|---|
| Plazo mínimo del alquiler | 2017: 3 años | 2021: 5 años |
| Plazo mínimo, en torno al RDL 21/2018 (derogado) | 10/01/2019: 5 años | 01/02/2019: 3 años |
| Prórroga tácita | 2016: un año | 2020: hasta tres años |
| Garantía adicional | 2017: sin límite | 2021: dos mensualidades |
| Honorarios de agencia (persona física) | 2021: se podían cobrar | 2024: a cargo del arrendador |
| Reducción del IRPF | renta 2019: 60 % | renta 2024: 90 % (zona tensionada, rebaja > 5 %) |
| Base del ITP | 2020: valor real | 2023: valor de referencia |
| Imputación de pisos vacíos | renta 2025: 2 % | desde 2027: escala del 1,1 % al 3 % |

Siete son de control: su respuesta no ha cambiado, y el RAG normal también debería acertarlas.

**Recuperación** ([`reports/fase3/phase3_temporal.json`](../../reports/fase3/phase3_temporal.json);
acierto@5 y MRR, híbrido λ = 0,2). Un fragmento es relevante si su versión del artículo contiene
la cita, sea cual sea su número de versión: el apartado que responde suele sobrevivir a reformas
de otros apartados.

| Versiones visibles | Respuesta cambiada (10) | Controles (7) |
|---|---|---|
| Solo las de hoy (RAG normal) | 0 % / 0,000 | 57 % / 0,397 |
| Todas, sin filtro | 30 % / 0,225 | 29 % / 0,213 |
| **Las vigentes en la fecha** | **60 % / 0,389** | **71 % / 0,440** |

**Respuestas**, juzgadas a mano (`reports/fase3/phase3_generation_temporal_*.json`):

| | Cambiadas: correctas | Cambiadas: regla equivocada | Controles: correctas |
|---|---|---|---|
| RAG normal, sin pensamiento | 0 | 5 | 2 |
| RAG por fecha, sin pensamiento | 3 | 4 | 2 |
| RAG normal, con pensamiento | 1 | 5 | 3 |
| **RAG por fecha, con pensamiento** | **5** | **2** | 3 |

- **El RAG normal se equivoca con aplomo.** A un contrato de febrero de 2019 le contesta
  «cinco años», y a una prórroga de 2016, «hasta tres años más».
- **El RAG por fecha con pensamiento acierta:**
  - el plazo de 2017 y el de febrero de 2019 (tres años, tras la derogación del RDL 21/2018);
  - la prórroga tácita de 2016 (un año);
  - la reducción del IRPF de 2019 (60 %) y la de 2024 (90 %).
- **Los controles no empeoran,** y en recuperación mejoran: en una fecha pasada desaparecen
  distractores que hoy existen.
- **Con 10 + 7 preguntas son indicios, no pruebas**, pero el patrón es el que predice el diseño:
  ganan las preguntas cuya respuesta cambió y no pierden las demás.
- **El límite ahora es el generador.** En 3 de los 5 fallos que quedan tiene delante la versión
  correcta y la lee mal: el ITP de 2020, la escala de imputación de 2027 y la garantía de 2017.

### También los documentos que no son leyes

Las leyes tienen versiones, pero el manual de la AEAT, las resoluciones y los PDF no. Hasta el
29/11, a una pregunta sobre 2019 le podía llegar el Manual de Renta 2025, o una zona tensionada
declarada en 2025. Ahora `document_validity` les da vigencia:

| Documento | Vigente |
|---|---|
| Manual de Renta 2025 | Desde el 1/1/2025 |
| Zonas tensionadas | Desde la resolución, durante tres años (art. 18.2.d Ley 12/2023) |
| SERPAVI | Hasta que lo sustituye la siguiente resolución |
| IRAV | Desde diciembre de 2024 |
| Folleto del BdE | Siempre |

Medido con las 17 preguntas con fecha, con pensamiento y juzgado a mano
(`reports/fase3/phase3_generation_temporal_fecha_think_docs_*.json`), **no cambia los aciertos**:
6 de 10 cambiadas y 3 de 7 controles, con el filtro y sin él. El manual de 2025 deja de aparecer
en las preguntas de 2019 y 2024, pero esas ya se acertaban con el artículo vigente. Lo dejamos
activado porque es lo correcto (`ARCA_RAG_DATE_STATIC_DOCS=0` lo apaga), no porque mejore algo
medible.

### Cómo lo usa `/rag`

La fecha se usa **pregunta a pregunta**:
- **Si la pregunta menciona una fecha,** los artículos del BOE salen de las versiones vigentes ese
  día. La respuesta lo indica en `law_date`.
- **Si no menciona ninguna,** se usa el índice normal, el elegido con el conjunto dorado.

Con el corpus del 23/11 y sus 51 preguntas, solo 2 llevan fecha (rdl-01, aeat-03), y el resultado es idéntico al
del RAG sin fechas: acierto@5 del 58,8 % y MRR de 0,428. Si se mandan *todas* las preguntas por
las versiones, empata (60,8 % y 0,419), así que el troceado por artículos tampoco es peor
([`reports/fase3/phase3_temporal_routing.json`](../../reports/fase3/phase3_temporal_routing.json)).
`ARCA_RAG_TEMPORAL=0` lo desactiva.

### Auditoría del motor de reglas

[`rag/audit_rules.py`](../../rag/audit_rules.py) toma cada regla de
[`rlm/realestate_rules.py`](../../rlm/realestate_rules.py), el motor del que salen las respuestas
correctas de la fase 1 y las calculadoras de la fase 2. Para cada una compara el artículo
vigente cuando se escribió el motor (septiembre de 2026) con el de hoy, y comprueba que siga
existiendo el texto exacto en que se apoya:

| Estado | Reglas | Qué pasa |
|---|---|---|
| Rota | Las 4 de `rental_reduction_pct` (90/70/60/50 %) | El RDL 29/2026 reescribió el art. 23.2 LIRPF el 8/10/2026; su texto ya no está vigente |
| Revisar | Amortización del 3 % (ley), gran tenedor, +10 % y tope del índice (art. 17 LAU), IVA del 10 % | El artículo cambió, pero el texto en que se apoya la regla sigue ahí |
| Bien | Amortización (reglamento), base del ITP | Sin cambios |

«Rota» quiere decir que el texto de la regla ya no está vigente, no que el motor se equivoque en
todos los casos. Según la disposición transitoria 38.ª, la escala de 2023 sigue valiendo para
contratos firmados hasta el 1/12/2026 ([`docs/fase2/fase2.md`](../fase2/fase2.md)). La auditoría
avisa; el régimen transitorio lo decide una persona. Es la misma lección que la fase 2 sacó a
mano, convertida en una prueba que se puede repetir cada vez que se descarga el corpus.

## 9. Más allá de los mínimos

| Idea | Estado | Resultado |
|---|---|---|
| **Glosario de palabras del inversor a palabras de la ley** | Hecho, **activo en `/rag`** | MRR 0,398 → 0,426 (51), 0,396 → 0,516 (8 nuevas), 0,395 → 0,550 (17 con fecha); arregla «piso usado» |
| Reranker (Qwen3-Reranker-0.6B) | Hecho, opcional en `/rag` | Corpus ampliado: acierto@5 57,6 % → **62,7 %**, MRR 0,398 → **0,443** (23/11: 58,8 % → 66,7 %) |
| Reescritura de la consulta (HyDE, varias consultas), 23/11 | Hecho, **no compensa** | HyDE: MRR 0,428 → 0,440 (13 mejoran, 11 empeoran); varias consultas: 0,333 |
| Fidelidad con un modelo juez (Qwen3-4B), 23/11 | Hecho; **no sustituye el juicio humano** | Coincide en 29 de 34 respuestas (correcta / no correcta) |
| Ajuste del modelo de embeddings, 23/11 | Hecho, **no se adopta** | 1.500 pares al azar: MRR 0,425 → 0,346; 426 equilibrados: 0,425 → 0,425 (denso) |
| Opción 2: memoria de problemas resueltos para la fase 1 | Hecho, **no sube el pass@1** | 47,3 % con ejemplo y sin él (41 ganan, 41 pierden); en IRPF, la amortización pasa de 41 a 50 de 50 |

**Glosario** ([`rag/glossary.py`](../../rag/glossary.py),
[`reports/fase3/phase3_glossary.json`](../../reports/fase3/phase3_glossary.json)). Ninguna técnica
cerraba el hueco de vocabulario: HyDE no puede escribir «segundas entregas» si el modelo no
conoce el término. El glosario son 22 equivalencias generales del ámbito (inquilino →
arrendatario, honorarios de la agencia → gastos de gestión inmobiliaria, piso usado → segundas
y ulteriores entregas…) que se añaden a la consulta antes de buscar. No cuesta nada.

| Acierto@5 / MRR | Sin glosario | Con glosario |
|---|---|---|
| 51 preguntas de la fase 3 | 58,8 % / 0,398 | 64,7 % / 0,426 |
| 8 preguntas nuevas (no vistas al escribirlo) | 50,0 % / 0,396 | 50,0 % / 0,516 |
| 17 preguntas con fecha | 58,8 % / 0,395 | 76,5 % / 0,550 |

- **Lo que arregla.** iva-02 («piso usado») pasa de no estar entre los 10 primeros al puesto 3,
  igual que irpf-01, aeat-04 e itp-02.
- **Lo que no arregla:** iva-01 ni iva-03.
- **Lo que estropea.** Las entradas genéricas («alquiler», «deducir») se activan en casi todas
  las preguntas y alejan dos del manual de la AEAT (aeat-01 y aeat-02).
- **Por qué está activo** (`ARCA_RAG_GLOSSARY=0` lo apaga): mejora el MRR en los tres grupos y
  no baja el acierto@5 en ninguno.
- **El sesgo.** Lo escribimos conociendo los fallos de las 51 preguntas, y las 17 con fecha usan
  las mismas expresiones. La única prueba independiente son 8 preguntas de otros temas (ITP
  autonómico, subastas). Las cifras de las 51 y de las 17 son optimistas.

**Reranker** ([`rag/rerank.py`](../../rag/rerank.py),
[`reports/fase3/phase3_rerank_corpus58.json`](../../reports/fase3/phase3_rerank_corpus58.json);
23/11: [`phase3_rerank.json`](../../reports/fase3/phase3_rerank.json)).
- **Cómo funciona.** El denso compara dos vectores calculados por separado. El reranker lee
  pregunta y pasaje juntos y puntúa la probabilidad de que «el pasaje responde»: es más preciso
  y mucho más caro, así que solo reordena los 20 primeros del híbrido.
- **Resultado.**
  - Con el corpus ampliado y 59 preguntas: acierto@5 del 57,6 % al 62,7 % y MRR de 0,398 a 0,443.
  - El 23/11, con 51 preguntas: del 58,8 % al 66,7 % y de 0,428 a 0,480. Entraron en los cinco
    primeros lau-11, aeat-04, itp-02, ibi-01, hip-01 y zon-03, y salieron irpf-03 y aeat-01.
- **Techo.** La respuesta está entre los 20 candidatos en el 76,3 % de las preguntas (el 82,4 %
  el 23/11), y más arriba el reranker no puede llegar.
- **Instrucción.** El 23/11 la genérica (0,480) ganaba a una de dominio (0,469). Con el corpus
  ampliado es al revés (0,431 frente a 0,443). Están empatadas: la diferencia es ruido.
- **Coste.** Unos 25 s por pregunta en CPU y alrededor de 1,2 GB más de GPU. Por eso va
  desactivado por defecto (`ARCA_RAG_RERANK=1`).

**Reescritura de la consulta** ([`rag/rewrite.py`](../../rag/rewrite.py),
[`reports/fase3/phase3_rewrite.json`](../../reports/fase3/phase3_rewrite.json)).
- **HyDE** busca con un párrafo hipotético «con estilo de ley» que escribe el modelo. Solo
  tiende el puente de vocabulario si el generador conoce las palabras de la ley. Con el 1,7B
  arregla irpf-01, pero no las preguntas de IVA: escribe sobre IVA en general, sin «segundas
  entregas».
- **Varias consultas** empeora: las reformulaciones se van a otros temas («¿los honorarios en
  relación con el IVA y el IRPF?») y la fusión diluye la pregunta original.

**Ajuste del modelo de embeddings** ([`rag/finetune_embed.py`](../../rag/finetune_embed.py)).
Qwen3-1.7B escribe una pregunta corriente para cada fragmento, y se entrena con la pérdida
contrastiva de clase, sin los fragmentos del conjunto dorado ni sus vecinos.
- **Con 1.500 fragmentos al azar empeora mucho** (MRR del denso, de 0,425 a 0,346). El 47 % de los
  pares salen de la LIRPF y su reglamento (pensiones, acciones…), y el modelo aprende a acercar
  esos distractores a las preguntas de alquiler.
- **Limitando a 30 pares por documento ya no empeora, pero tampoco mejora más allá del ruido.**
  La lección: los pares sintéticos copian la distribución del corpus, no la de las preguntas.

**Juez de fidelidad** ([`rag/judge.py`](../../rag/judge.py),
[`rag/eval_judge.py`](../../rag/eval_judge.py)). Qwen3-4B lee la pregunta, la respuesta de
referencia, los pasajes y la respuesta, y la clasifica en correcta, incorrecta, abstiene o
cortada. Además dice si cada afirmación se apoya en algún pasaje. Antes de usarlo, lo validamos con
34 juicios a mano ([`reports/fase3/phase3_manual_labels.json`](../../reports/fase3/phase3_manual_labels.json)):
- **Coincide en la categoría exacta en el 64,7 %, y en «correcta o no» en 29 de 34 (85 %).**
  Si los 2 juicios ilegibles se cuentan como «no correcta», son 31 de 34.
- **Sus errores van en una dirección:** a las abstenciones y las respuestas cortadas las llama
  «incorrecta», y es algo benévolo (dio por buenas una incorrecta, una abstención y una
  cortada).

Lo usamos como orientación sobre muchas respuestas, no como medida que sustituya la lectura.
Sobre las 57 respuestas de cada generador confirma lo de la sección 7:

| | Correctas | Incorrectas | Fieles a los pasajes |
|---|---|---|---|
| Qwen3-1.7B | 34 | 17 | 60,7 % |
| Qwen3-1.7B con pensamiento | 34 | 15 | 62,3 % |
| Modelo de la fase 1 con pensamiento | 32 | 25 | 56,1 % |

**Opción 2: memoria de problemas resueltos** ([`rag/case_memory.py`](../../rag/case_memory.py),
[`reports/fase3/phase3_case_memory.json`](../../reports/fase3/phase3_case_memory.json)).
- **Qué es.** El corpus son las 370 soluciones verificadas del profesor. Para cada problema del
  test se recupera la más parecida, que es de la misma familia en el 100 % de los casos, y se
  pone delante del modelo de la fase 1 como ejemplo resuelto.
- **Resultado.** El pass@1 queda igual, 47,3 %. El ejemplo cambia el resultado de 82 problemas,
  pero 41 ganan y 41 pierden.
- **Por qué es interesante.** En el IRPF, donde GRPO no aprendió nada, el ejemplo sí corrige el
  procedimiento: el modelo calcula la amortización en 50 de 50 (antes 41), y las respuestas a
  menos de un 1 % de la correcta pasan de 4 a 12. Pero redondea por el camino (3.909,20 € frente
  a 3.912,06 €) y el verificador exige el céntimo.
- **Conclusión.** El RAG puede darle el conocimiento que le falta, pero un 1,7B no hace las
  cuentas con precisión. Es el argumento para la fase 4: recuperar el procedimiento y delegar el
  cálculo en las herramientas de la fase 2.

## 10. Qué falla y por qué

Con el corpus del 23/11, 22 de las 51 preguntas no tenían la respuesta entre los 5 primeros con
la configuración elegida. Los fallos se agrupan en cuatro patrones:

- **Los preámbulos tapan a los artículos.** El preámbulo del RDL 29/2026 explica las reglas en
  lenguaje llano («su duración debe superar treinta y un días»), mucho más parecido a la
  pregunta de un inversor que el artículo de la LAU (lau-09, lau-11, aeat-04, ibi-01/02). A
  veces es una respuesta válida que no anotamos, pero un preámbulo no es la norma.
- **Un fragmento «imán».** El caso práctico del manual de la AEAT, una lista larga de gastos
  (IBI, intereses, seguro, amortización), sale el primero en 7 preguntas de IRPF, IBI e IVA.
- **Tablas partidas.** Al cortar las filas largas, el municipio queda separado de su definición
  de gran tenedor (zon-02, zon-03).
- **Vocabulario sin puente.** Para el IVA, el usuario dice «piso usado» y la ley dice «segundas
  y ulteriores entregas de edificaciones». Ningún retriever lo une, ni HyDE ni el ajuste de
  embeddings. El glosario (sección 9) lo arregla en iva-02, pero no en iva-01 ni en iva-03.

Hay también conflictos reales entre fuentes, marcados en el conjunto dorado: el Manual de Renta
2025 frente a la LIRPF vigente, o el folleto del Banco de España (anterior a 2019, oferta
vinculante de 14 días) frente a la Ley 5/2019 (10 días naturales). Son precisamente los casos que
la sección 8 resuelve con la fecha.

## 11. Cómo reproducirlo y probarlo

```bash
source smoke/dgx_env.sh                                  # en la DGX: caché de modelos del clúster
uv run python -m rag.download_corpus                     # corpus (~2 min) y versiones de artículos
uv run python -m rag.gold -v                             # comprueba las 51 citas del conjunto dorado
uv run python -m rag.evaluate                            # troceado, retrievers, λ e instrucción (GPU)
uv run python -m rag.eval_generation --name base         # generación con citas (GPU)
uv run python -m rag.eval_temporal                       # derecho en una fecha: recuperación (GPU)
uv run python -m rag.audit_rules                         # auditoría del motor de reglas
uv run python -m rag.eval_temporal --normal-gold         # el enrutado por fecha no cambia lo demás
uv run python -m rag.eval_rerank                         # reranker sobre los 20 primeros
uv run python -m rag.eval_glossary                       # glosario: 51 + 8 nuevas + 17 con fecha
uv run python -m rag.eval_judge base base_think          # juez (validado con phase3_manual_labels)
```

**Probar `/rag` contra una API en marcha**, como lo hará el corrector:

```bash
uv run python scripts/fase3/probar_rag.py http://localhost:8000      # o la URL de ngrok
```

Comprueba ocho cosas:
- que `/health` dé la fase 3 lista;
- que funcionen los tres retrievers;
- que todas las citas estén entre los fragmentos devueltos;
- que una pregunta con fecha devuelva `law_date` y la versión correcta del artículo;
- que diga que no lo sabe cuando el corpus no tiene la respuesta;
- que respete `top_k`;
- que un retriever inválido dé 422.

El 23/11 pasó las ocho en la DGX.

Configuración de `/rag` (`RagConfig` en [`rag/generate.py`](../../rag/generate.py), cada campo con
su variable `ARCA_RAG_*`): troceado semántico con umbral 0,8218, λ = 0,2, Qwen3-Embedding-0.6B,
Qwen3-1.7B (la copia compartida de la API) sin pensamiento y 512 tokens, glosario, y fechas leídas de la
pregunta. Las demás opciones:
- `ARCA_RAG_THINKING=1` activa el pensamiento.
- `ARCA_RAG_RERANK=1` activa el reranker.
- `ARCA_RAG_TEMPORAL=0` hace que se use siempre la ley de hoy, y `ARCA_RAG_DATE_STATIC_DOCS=0`
  deja sin fechar el manual, las resoluciones y los PDF.
- `ARCA_RAG_GLOSSARY=0` desactiva el glosario.
- `ARCA_RAG_GENERATOR_ADAPTER` carga el modelo de la fase 1.
- `ARCA_RAG_EMBEDDING_DEVICE=cpu` deja el embedder en CPU, como en la demo de 6 GB
  ([`docs/servir_api.md`](../servir_api.md)).

El generador y el reranker se cargan con la primera pregunta, no en `/health`.
