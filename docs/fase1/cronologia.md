# Fase 1 · Cronología: qué se hizo, qué se decidió y por qué

La fase 1 contada en orden, del 29 de septiembre al 23 de noviembre de 2026. Cada paso dice qué
se hizo, qué salió y qué decisión se tomó a partir de ahí. Las cifras completas están en
[resultados.md](resultados.md) y el detalle de cada experimento, en
[`EXPERIMENTS.md`](../../EXPERIMENTS.md) (una entrada por fecha).

## De un vistazo

| Fecha | Hito | pass@1 test (2.048) |
|---|---|---|
| 29/09 | Motor de reglas, generador del dataset, verificador; pipeline probado en CPU y smoke test en la DGX | — |
| 06/10 | Línea base; el alumno será Qwen3-1.7B; destilación con hoja de reglas | base 10,3 % |
| 08/10 | Pasada extra de destilación para las familias difíciles: 698 trazas | — |
| 15/10 | SFT 1 | 37,7 % |
| 18/10 | GRPO 1 (tras una primera ejecución con la recompensa del dominio rota) | 38,3 % |
| 27/10 | Ablación de la recompensa del dominio y análisis de cinco fallos | — |
| 17/11 | Ronda 2: destilación con información privilegiada y reescritura; SFT 2 | — |
| 18/11 | Se pasa a 2.048 tokens; pistas; SFT 3; GRPO 2; evaluación fuera de distribución | SFT 3 40,3 % · **GRPO 2 47,3 %** |
| 22-23/11 | Servir el GRPO 2 por la API fuera de la DGX | — |

---

## 1. Septiembre: el dataset y el pipeline

### 29/09 · Un dataset que se verifica solo

**Qué se hizo.** Escribimos el motor de reglas (`rlm/realestate_rules.py`), con la normativa
española de compra y alquiler (ITP y valor de referencia, IVA de obra nueva, Ley de Vivienda,
LAU, IRPF), y un generador (`rlm/realestate_problems.py`) que sortea los datos, calcula la
respuesta con el motor y redacta el enunciado en español. Seis familias en train y test, y dos
composiciones de reglas solo para el test fuera de distribución. 2.400 / 300 / 150 problemas.

**Decisiones y por qué.**
- **El generador es a la vez el verificador**: la respuesta la calcula el motor, así que no puede
  estar mal y nadie anota a mano. Es el método que propone `docs/datasets.md`.
- **El enunciado da los datos y el modelo pone las reglas.** El tipo de ITP de la comunidad o el
  índice SERPAVI cambian y van en el enunciado; qué base, qué tope o qué reducción se aplican es
  el conocimiento que queremos que aprenda.
- **Los datos se sortean cerca de los umbrales** donde cambia la regla (valor de referencia por
  encima y por debajo del precio, propietarios de 4-6 y 9-12 viviendas, inquilinos de unos 35
  años): ahí es donde un modelo que no sabe la regla falla.
- **Cada problema guarda sus valores intermedios** (`checkpoints`), pensando en una tercera
  recompensa que premie el desglose.
- **Verificador propio (`EuroVerifier`)**: el genérico leía `208.850,00` como 208,85. El nuestro
  entiende formato español e inglés, exige una sola cifra (dar un rango no puntúa) y admite una
  tolerancia de céntimos.
- La primera comprobación de fugas daba falsos positivos ("2", "5"): ahora busca la cifra con su
  unidad, como la escribiría el enunciado. La reducción del IRPF del 90 % salía poco (6,5 %) y
  subimos su probabilidad.

### 29/09 · Pipeline en CPU, smoke test y sonda

**Qué se hizo.** Todo el pipeline (destilación, SFT, GRPO con las tres recompensas, evaluación)
con un modelo de 135M en CPU; después el smoke test del profesor en la DGX (GRPO sobre GSM8K
con Qwen3-0.6B) y una sonda de 32 problemas del dominio con Qwen3-0.6B base.

**Qué salió.** Todo corre. En el smoke test la recompensa de formato sube a la vez que baja la
fracción de respuestas cortadas: el formato se pierde porque se acaban los tokens antes de
`</think>`. La sonda: 0 aciertos, casi la mitad cortadas.

**Decisión.** **La longitud máxima es el hiperparámetro crítico.** Mediremos siempre la
fracción de cortadas junto al pass@1, y el arranque en frío debe enseñar trazas compactas.

---

## 2. Octubre: ronda 1 (destilación, SFT 1, GRPO 1)

### 06/10 · Línea base y elección del alumno

**Qué se hizo.** Los 300 problemas de test con Qwen3-0.6B y Qwen3-1.7B base, a 1.024 tokens.

**Qué salió.** 1,7 % y 3,3 %. El 1,7B se corta en el 81 % de los problemas, pero cuando termina
acierta el 17,9 % (el 0,6B, el 3,5 %).

**Decisión.** **Alumno: Qwen3-1.7B.** La regla del plan (descartarlo si pasaba del 60 %) deja
margen de sobra, y lo que lo limita es la longitud, que es justo lo que arreglan el arranque en
frío y GRPO.

### 06/10 · Pruebas de destilación: la hoja de reglas

**Qué se hizo.** Qwen3-4B como profesor sobre 20 problemas, 4 trazas por problema, sin y con una
hoja de reglas en su prompt de sistema (`TEACHER_RULES`).

**Qué salió.** Sin hoja, 18,8 % de aceptación: el profesor no conoce las reglas implícitas
(olvida el IVA de la obra nueva, no resta la cuota de la hipoteca) y falla igual en las cuatro
muestras. Con hoja, 37,5 %, y solo 5 de 80 respuestas equivocadas: el resto se pierde por
longitud o por citar la hoja. Un primer intento murió con el fin de la sesión sin guardar nada, y
con lotes de 4 se quedó sin memoria.

**Decisiones.**
- **El profesor ve la hoja; el alumno, nunca.** Así las trazas son correctas, y el alumno tiene
  que aprender las reglas del razonamiento, no leerlas.
- **Descartar las trazas que citan la hoja** ("following the rules provided"): el alumno no la
  tendrá delante. La instrucción de no citarla, reescrita en inglés y más tajante, porque el
  profesor razona en inglés.
- **Tope de 2.048 tokens** para el profesor (`cash_on_cash` no cabía en 1.536).
- **Guardar cada lote y reanudar con `--resume`**, y lotes de 2 en la MIG de 17 GB.

### 06/10 · Destilación principal

**Qué se hizo.** 400 problemas de train al azar; el fin de la sesión la cortó en el problema 206.

**Qué salió.** 56,9 % de aceptación. Casi perfecta en `acquisition_cost`, `max_price` y
`net_yield`; mala en `legal_rent` (38 %), `irpf_rental` (25 %) y `cash_on_cash` (14 %), cada una
por una causa: `legal_rent` aplicaba un tope que el enunciado excluía, `irpf_rental` citaba la
hoja y se perdía en la amortización, `cash_on_cash` se cortaba calculando la cuota a mano.

**Decisión.** **No completar los 194 problemas restantes**: dos tercios serían de familias que
ya tenían trazas de sobra. En su lugar, una pasada solo con las difíciles y un arreglo para la
causa de cada una.

### 08/10 · Pasada extra para las familias difíciles

**Qué se hizo.** `scripts/fase1/distill_hard.sh`: la hoja explica el caso de `legal_rent` que
fallaba, presenta las reducciones del IRPF como art. 23.2, y `cash_on_cash` sube a 3.072 tokens.

**Qué salió.** `legal_rent` de 38 a 67 % y `cash_on_cash` de 14 a 32 %. `irpf_rental` apenas se
mueve (25 → 32 %): las citas no eran la causa; es larga y numéricamente delicada para el 4B. En
total, **698 trazas verificadas**.

**Decisión.** Pasar al SFT. Nos quedamos con la observación de que las familias que más le
cuestan al profesor son las de más pasos encadenados, que es donde una herramienta de cálculo
(fase 2) aportaría más.

### 15/10 · SFT 1

**Qué se hizo.** LoRA de rango 16 sobre 596 trazas, 2 épocas, lr 2e-4.

**Decisiones de configuración.**
- **Como mucho 3 trazas por problema y 150 por familia**, para que las familias fáciles (con
  muchas más trazas) no dominen el entrenamiento.
- **`--max-length 3328`**: con el valor por defecto (2.048) se habrían recortado antes de
  `</answer>` cerca de la mitad de las trazas de `cash_on_cash`.

**Qué salió.** 32,0 % a 1.024 tokens (×10 sobre la base) y 37,7 % a 2.048. Aprende bien las
familias de trazas cortas; `irpf_rental` y `cash_on_cash` siguen a 0 aunque terminen más
respuestas: repite el error del profesor sin hoja (no resta la cuota).

**Decisión.** GRPO desde este adaptador con 1.536 tokens por respuesta, y las dos familias a 0
quedan para el análisis de fallos.

### 15/10 y 18/10 · GRPO 1

**Qué se hizo.** 400 pasos, un problema y 8 respuestas por paso, lr 5e-6, sin KL, pesos 0,5 /
2,0 / 0,5 para formato / exactitud / dominio, 10 % de problemas de GSM8K como grupo de control.

**Problemas por el camino.**
- **Memoria:** la atención de cuDNN fallaba en el primer paso de entrenamiento. Se desactivó y
  las respuestas se procesan en micro-lotes de 2 (10,6 GB de pico).
- **La recompensa del dominio estaba rota** en la primera ejecución (15/10): exigía la unidad
  dentro de `<answer>` cuando la hoja pedía el número sin ella, y leía "240,700" como 240,7. Se
  quedó en 0,01-0,05 durante 215 pasos hasta que la cortó el fin de la sesión. Se arregló y se
  relanzó el 18/10. Esa ejecución rota se guardó: sirvió como ablación.

**Qué salió.** 36,3 % a 1.024 y 38,3 % a 2.048. La longitud media baja un 20-30 % y las
cortadas a la mitad, sin premiarlo directamente: una respuesta cortada no puntúa.

**Conclusión.** **Con 400 pasos, GRPO no enseña a resolver más problemas, sino a resolver los
que ya sabía con menos tokens.** Por eso mejora a 1.024 y empata a 2.048 (McNemar p = 0,88).
`irpf_rental` y `cash_on_cash` siguen a cero: sin ningún acierto en el grupo de 8, todas las
ventajas valen 0 y GRPO no tiene de qué aprender (0 aciertos en 552 respuestas de irpf).

### 27/10 · Ablación de la recompensa del dominio y análisis de fallos

**Qué se hizo.** Comparar el paso 200 de las dos ejecuciones de GRPO 1, que solo se diferencian
en la recompensa del dominio. Curvas de entrenamiento. Análisis de cinco fallos del modelo.

**Qué salió.**
- Sin la recompensa del dominio sale algo mejor (35,7 % frente a 33,0 %; p = 0,32): **no hay
  evidencia de que ayude**. En los aciertos valía casi siempre 1, así que no distinguía entre
  respuestas correctas; y premiar las cifras intermedias alarga el razonamiento.
- Los cinco fallos: obra nueva sin IVA (0 de 11), cash-on-cash sin la cuota, IRPF sin
  amortización, divisiones mal hechas en `max_price` y bucles de repetición.
- Una fuga: el alumno escribe "From the background knowledge" en 80 de 300 respuestas. La hoja
  empezaba así y 143 trazas lo copiaron; el filtro no buscaba esa frase.

**Conclusiones que guían la ronda 2.**
- **Lo que el SFT no enseña, GRPO no lo arregla**: hace falta que el alumno acierte alguna vez.
  Los fallos de conocimiento (IVA, cuota, amortización) hay que arreglarlos con datos.
- La aritmética (`max_price`) la resolvería una calculadora: caso de uso de la fase 2.
- La tercera recompensa tiene que discriminar más.

---

## 3. Noviembre: ronda 2 (información privilegiada, pistas, GRPO 2)

### 17/11 · Piloto: el profesor ve la solución

**Problema.** En 20 problemas de `irpf_rental` el profesor no había producido ninguna traza
correcta en 4 intentos. Sin trazas, el alumno no aprende la familia y GRPO no tiene señal.

**Qué se hizo.** `--privileged`: al prompt del profesor se añade la **clave** del motor (los
valores intermedios con nombre, en orden aleatorio, la reducción y la respuesta).

**Qué salió.** Con la clave resuelve 19 de los 20 problemas (59 de 59 trazas terminadas son
correctas), pero 53 de esas 59 **citan la clave** ("but the key says 3,673…") y razonan desde
ella. Pedirle que no la mencione no basta.

**Decisión.** **Reescribir las trazas** (`rlm/rewrite_traces.py`): el mismo profesor, sin modo
thinking, reescribe cada traza correcta como si hubiera resuelto el problema solo, y se verifica
otra vez (respuesta, cada valor intermedio calculado, sin citas, en inglés). Así salen 42 trazas
válidas de 19 problemas. No son más repetitivas que las naturales, pero sí mucho más cortas (171
frente a 728 palabras): se mezclan con las naturales, no las sustituyen. Al revisar los rechazos
se corrigieron tres fallos del filtro ("multiplied by … gives", el signo "−", "the key says").

### 17/11 · Ronda 2 de datos y SFT 2

**Qué se hizo.** Clave + reescritura en `irpf_rental` y `legal_rent`, y 141 trazas nuevas de obra
nueva (sin clave: el profesor con hoja ya las resolvía; faltaban porque en la ronda 1 solo hubo
15). SFT 2 desde la base con las mismas opciones que el SFT 1. `cash_on_cash` con clave se dejó
para la sesión siguiente (`scripts/fase1/relevo.sh` paró la cadena para que el SFT 2 cupiera).
Además: el filtro elimina "background knowledge" (`scrub_leaks`) y la tercera recompensa por
defecto pasa a ser la **recompensa por pasos** (`process_reward`: fracción de valores
intermedios del motor que el razonamiento calcula, acierte o no), que da crédito parcial donde
el desglose no discriminaba.

**Qué salió.** Obra nueva pasa de 1/11 a 9/11 (p = 0,002): el alumno ya suma el IVA. El total no
cambia de forma significativa (30,0 % frente a 32,0 % a 1.024). `irpf_rental` ahora termina más,
pero sigue sin restar la amortización. 48 de las 63 trazas reescritas de `legal_rent` estaban
enteras en minúsculas (manía del profesor al reescribir).

**Decisiones.** La reescritura recapitaliza las trazas en minúsculas. Antes de GRPO hay que
comprobar si el alumno acierta alguna vez en las familias difíciles: nace `rlm/sample_check.py`.

### 18/11 · Decisión: 2.048 tokens

**Qué se vio.** Las trazas con las que se entrena miden 1.870 tokens de mediana en
`cash_on_cash` y 1.437 en `irpf_rental`; el 93 % y el 90 % pasan de 1.024. Pero el alumno se
evaluaba a 1.024. En `legal_rent`, cuando la respuesta termina, acierta casi siempre (15 de 23).

**Decisión.** **Error nuestro: subimos el presupuesto del profesor para que terminara y
evaluábamos al alumno con 1.024.** Desde aquí la cifra principal es la de **2.048 tokens**
(evaluación, muestreo y GRPO 2). `legal_rent` era solo longitud; `irpf_rental` y
`cash_on_cash` fallan aunque terminen.

### 18/11 · Muestreo y pistas

**Qué se hizo.** `sample_check` sobre el SFT 2: 8 respuestas por problema a temperatura 1. Y
`cash_on_cash` con clave (51 trazas reescritas de 26 problemas).

**Qué salió.** `legal_rent` y obra nueva aciertan a menudo (pass@8 7/8 y 6/6): GRPO tendrá
señal. `irpf_rental` y `cash_on_cash`: **0 de 64** cada una. Sin aciertos no hay señal.

**Decisiones.**
- **Pistas** (`rlm/hints.py`, idea de Scaf-GRPO y Guide-GRPO): copias de esos problemas con una
  pista al final del enunciado (nivel 1, el método; nivel 2, además el primer valor intermedio),
  conservando los originales.
- **Cambio de orden:** en lugar de seguir con el SFT 2, hacer un **SFT 3 desde la base con todas
  las trazas** (incluidas las de `cash_on_cash`) y tope de 200 por familia, para que entren casi
  todas las reescritas. El GRPO 2 partirá de ahí.

### 18/11 · SFT 3

**Qué salió.** 40,3 % a 2.048, el mejor hasta entonces y primeros aciertos en `cash_on_cash`
(3) e `irpf_rental` (3), aunque frente al SFT 1 y el GRPO 1 no es significativo. Muestreo con
pista de nivel 2: `cash_on_cash` pasa a 8/8 problemas con acierto y 77 % de respuestas correctas
(su único problema es la cuota). `irpf_rental` sigue en 1/8: falla en dos sitios, la reducción
(15 de 28) y la parte del suelo en la amortización (19 de 28).

**Decisiones.**
- La pista de `irpf_rental` pasa a incluir el orden de las reducciones y la que corresponde: con
  ella llega a 8/8 y 23 % de respuestas correctas.
- **Learning rate constante** (`--lr-scheduler constant`): la prueba de 3 pasos mostró que el
  lineal bajaba a 0 al final de cada ejecución, lo que rompe un entrenamiento en dos etapas.
- Configuración del GRPO 2 (`scripts/fase1/grpo2.sh`): desde el SFT 3, 2.048 tokens, recompensa
  por pasos, lr 2e-5 (cuatro veces el del GRPO 1, que en 400 pasos apenas movió la exactitud),
  250 pasos con pistas y 150 sin ellas para comprobar que el modelo ya no las necesita.

### 18/11 · GRPO 2: el mejor modelo

**Qué salió.** **47,3 %** en test a 2.048. Por primera vez la mejora es significativa: frente al
SFT 3 (p = 0,026), al GRPO 1 (p = 0,002) y al SFT 1 (p = 0,001). Durante el entrenamiento la
exactitud cae al quitar las pistas (los problemas se vuelven más difíciles), pero la recompensa
por pasos se recupera de 0,48 a 0,61: no es olvido.

De dónde viene la mejora:
- `legal_rent` de 14 a 30: GRPO acorta las respuestas (cortadas del 23 % al 6 %) y esa familia
  ya se sabía resolver.
- `cash_on_cash` de 3 a 8, gracias a las pistas.
- obra nueva 8 de 11; `acquisition_cost` 46 de 50.
- `irpf_rental` no mejora (3 → 2).

### 18/11 · Por qué sigue fallando irpf, y reward hacking

**Qué se vio.**
- En `irpf_rental`, el GRPO 2 **eligió peor la reducción** que el SFT 3 (5 de 36 frente a 13 de
  28): aplica el 70 % casi por defecto. La pista de nivel 2 le daba la reducción hecha, así que
  GRPO premió copiarla en vez de deducirla; sin pista, adivina.
- `max_price` razona bien (49 de 49 terminadas a menos del 1 %) y falla la división. Lo mismo,
  en parte, `cash_on_cash`.
- Ni rastro de reward hacking: la recompensa por pasos premia que aparezcan cifras del motor, y
  un modelo tramposo llenaría el razonamiento de números. La densidad de números se mantiene
  estable y las respuestas fallidas con la recompensa completa usan menos cifras, no más.
- De los cinco fallos de octubre, los de conocimiento (IVA, cuota, amortización, la cita de la
  hoja) se corrigen en buena parte.

**Conclusión.** **El conocimiento se arregló con datos (trazas con la clave) y la longitud con
GRPO.** Lo que queda es aritmética, que es lo que resuelve la calculadora de la fase 2, y la
regla de la reducción del IRPF. Si se repitiera, la pista debería dar solo la regla (nivel 1),
no el resultado.

### 18/11 · ¿SFT memoriza, RL generaliza?

**Qué se hizo.** Los cuatro modelos sobre las 150 preguntas fuera de distribución (dos
composiciones de reglas que no aparecen en train).

**Qué salió.** Los SFT conservan el 16-23 % de su nota; los GRPO, el 44-47 %. GRPO generaliza
mucho mejor que el SFT del que parte (p = 0,001 y p = 0,0001). Pero sobre todo porque **termina**:
ante un problema nuevo el SFT se enreda y se corta (75 % y 59 %); entre las respuestas
terminadas, GRPO acierta solo algo más (28-30 % frente a 23-24 %). Y lo que añadió la ronda 2
mejora el test pero no la generalización: GRPO 1 y GRPO 2 empatan fuera de distribución.

**Conclusión.** Se reproduce el resultado, con un matiz: aquí RL generaliza **cómo** razonar
(concisión, cerrar la respuesta) más que **qué** reglas aplicar.

Los adaptadores finales se suben a Hugging Face (privados) con `rlm/upload_hub.py`.

---

## 4. Noviembre: servir el modelo (22-23/11)

**Qué se hizo y qué se decidió.**
- La API de la fase 1 genera **en greedy con 2.048 tokens**, como `rlm/evaluate.py`, para que
  `is_correct` de la API coincida con la evaluación.
- **Mac descartado:** en la GPU de Apple, 2,5 tokens/s (más de 10 min por pregunta larga), y la
  segunda petición se colgaba porque el modelo se cargaba en un hilo y generaba en otro. Desde
  entonces, carga y generación van siempre en el mismo hilo. El modelo en 8 bits con MLX quedó
  preparado (`rlm/eval_mlx.py`), pero sin medir.
- **Fusionar el adaptador cambia el texto** (redondeo en bfloat16), así que se sirve sin fusionar,
  igual que se evaluó.
- **Una sola copia del modelo para todas las fases** (`api/shared_model.py`): la fase 1 con el
  adaptador GRPO 2 y la fase 2 sin él, 4,3 GB en total en lugar de 8,4. Es lo que permite servir
  la API en un portátil con 6 GB, con respuestas idénticas carácter a carácter.
- La primera petición de cada longitud iba a 2,8 tokens/s por la atención de cuDNN, el mismo
  problema del GRPO. Desactivada también en la API: la primera respuesta pasa de 142 s a 19 s.
- El repositorio se ordenó por fases: `scripts/fase1/`, `reports/fase1/`, `logs/fase1/`,
  `docs/fase1/`.

---

## 5. Lo que aprendimos

1. **La longitud es el primer hiperparámetro.** Desde el smoke test hasta la decisión de 2.048,
   buena parte de los fallos eran respuestas cortadas. Medir siempre las cortadas junto al
   pass@1, y dar al alumno el mismo presupuesto que tienen las trazas con las que aprende.
2. **El profesor necesita las reglas implícitas.** Sin la hoja aceptaba el 18,8 % de sus trazas
   y fallaba igual en todas las muestras.
3. **GRPO solo aprende de los grupos con algún acierto.** Por eso no arregló nada de lo que el SFT
   no había enseñado, y por eso hicieron falta información privilegiada y pistas.
4. **La información privilegiada funciona si se reescribe.** Con la clave el profesor resuelve lo
   que no resolvía, pero la verbaliza; reescribir y verificar otra vez la elimina.
5. **Las pistas pueden enseñar a copiar.** Dar la reducción hecha en irpf hizo que el modelo la
   copiara en lugar de deducirla.
6. **Una recompensa auxiliar tiene que discriminar.** La de desglose valía casi siempre 1 en los
   aciertos y no aportó nada medible; la de pasos da crédito parcial y no provocó reward hacking.
7. **Comprobar la significación.** Con 300 problemas, diferencias de 2-3 puntos no lo son; solo
   el GRPO 2 mejora de forma significativa.

## 6. Pendiente

- `irpf_rental` (2 de 50): repetir el GRPO con pista de nivel 1 (solo la regla de la reducción).
- `max_price` baja en cada ronda (28 → 22): es aritmética, la resuelve la calculadora de la fase 2.
- Comprobar que el pass@1 servido sin atención de cuDNN sigue en el 47,3 %, y medir el modelo MLX.
