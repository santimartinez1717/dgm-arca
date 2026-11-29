# Umbral · un analista de inversión en vivienda que no se inventa una cifra

**Proyecto final de Modelos Generativos Profundos** (Máster en IA, ICAI, 2026-2027) · Bernardo
Ordás, Enrique Rodríguez y Santiago Martínez Díe.

**Web:** <https://santimartinez1717.github.io/dgm-arca/> · **Informe del proyecto final (3 págs.):** [PDF](docs/final/informe.pdf) ([fuente](docs/final/informe.md))
· **Informe técnico de ARCA (10 págs.):** [PDF](docs/final/informe_tecnico.pdf) ([fuente](docs/final/informe_tecnico.md))
· **Resultados:** [`reports/final/resultados.md`](reports/final/resultados.md) · **Cuaderno:** [`EXPERIMENTS.md`](EXPERIMENTS.md)

Umbral responde a quien compra un piso para alquilarlo en España: *¿me sale a cuenta, y qué
puedo hacer legalmente para que me salga mejor?* Le pegas una lista de pisos y te dice:

- la rentabilidad neta con la renta que **la ley** te deja cobrar, no con la que pide el anuncio;
- el ITP de tu comunidad y el IRPF del alquiler, con la norma vigente en la fecha del contrato;
- si te conviertes en gran tenedor;
- qué **palancas legales** tienes, cada una con su cifra y su cita del BOE: la fecha de firma
  frente al RDL 29/2026, una rebaja de la renta, rehabilitar antes de alquilar, cuánto ofrecer;
- qué parece un atajo y es fraude, para advertirte.

![Demo: el visor de trazas resolviendo una tarea del IRPF](docs/fase4/demo.gif)

*El visor de trazas (`agent/ui.py`) con el cerebro `rlm`. Un contrato de 2023 conserva la
reducción del 60 % del IRPF: el agente guarda el piso, el motor calcula la cuota (696,42 €) y el
auditor aprueba la respuesta porque cada cifra sale de una herramienta.*

## La idea

**El modelo decide qué mirar; el motor pone todos los números; el auditor no deja pasar ninguno
inventado.**

![Arquitectura](docs/final/arquitectura.png)

Un bucle ReAct (`agent/react_agent.py`) con dos etapas deterministas: la **ingesta** del CSV a
un **expediente** que va siempre anclado al contexto, y un **auditor** (`agent/auditor.py`) que
rechaza cualquier respuesta con un número que no haya salido de una herramienta o con una cita
que no se haya recuperado. El cerebro es intercambiable:

| Cerebro | Qué es |
|---|---|
| `base`, `thinking` | Qwen3-1.7B sin entrenar, sin y con modo de pensamiento |
| `rlm` | Qwen3-1.7B + LoRA: SFT por destilación + GRPO con el motor como recompensa (fase 1), y SFT con trazas del propio agente |
| `big`, `big_thinking` | **Qwen3.8-27B-FP8** del servicio central del curso, sin entrenar (`EndpointBrain`) |

Y la arquitectura tiene tres variantes, medidas sobre el mismo banco:

- **Agente único** JSON (el principal).
- **CodeAct** (`agent/code_agent.py`): el `CodeAgent` de smolagents, con las mismas tools.
- **Multiagente ligero** (`agent/multi_agent.py`): el 27B planifica, los ejecutores ReAct
  resuelven las subtareas sobre un expediente compartido, el 27B sintetiza y el auditor verifica.

<details>
<summary>La arquitectura en detalle (mermaid, a partir de <code>docs/fase4/arquitectura.md</code>)</summary>

```mermaid
flowchart LR
    U([Inversor]) -->|tarea + CSV de pisos| API["POST /agent<br/>api/app.py"]

    subgraph F4["Agente (agent/)"]
        direction TB
        ING["0 · Ingesta determinista<br/>agent/ingest.py"] --> EXP[("Expediente<br/>SQLite por session_id<br/>agent/case_file.py")]
        EXP -->|anclado al inicio del contexto| LOOP["1 · Bucle ReAct<br/>pensamiento → tool call → observación<br/>max_steps · timeout · bucles · tokens"]
        LOOP -->|final_answer| AUD{"2 · Auditor determinista<br/>agent/auditor.py<br/>cifras de tools · citas recuperadas · aviso"}
        AUD -->|rechazo ≤ 2| LOOP
    end

    subgraph MA["Variante multiagente (agent/multi_agent.py)"]
        direction TB
        PL["Planificador · 27B<br/>subtareas en JSON"] --> EJ["Ejecutores ReAct<br/>27B o 1,7B · mismo expediente"]
        EJ --> SY["Sintetizador · 27B<br/>solo cifras del expediente"]
    end

    API --> ING
    API -.->|--agent multi| PL
    EJ -.-> LOOP
    SY --> AUD
    AUD -->|aprobada| R([AgentResponse<br/>traza · palancas · escenarios · auditoría])

    subgraph CER["Cerebros intercambiables"]
        B1["base · thinking<br/>Qwen3-1.7B en nuestra MIG"]
        B2["rlm = 1,7B + LoRA<br/>GRPO 2 (fase 1) · SFT con trazas (#18)"]
        B3["big · big_thinking<br/>Qwen3.8-27B-FP8, servicio del curso<br/>EndpointBrain, OpenAI nativo"]
    end
    LOOP <-->|brain| CER
    PL & SY <--> B3

    subgraph TOOLS["Herramientas"]
        T1["analyze_property · screen_properties<br/>motor rlm/realestate_rules.py"]
        T2["find_levers · what_if<br/>catálogo agent/playbook/levers.yaml"]
        T3["get_rent_reference · lookup_property<br/>get_market_rates · cartera<br/>(fase 2, tool_use/)"]
        T4["search_knowledge_base<br/>RAG semántico, ley vigente en la fecha<br/>(fase 3, rag/)"]
    end
    LOOP <--> TOOLS
    T1 & T2 -->|cifras| EXP
    T4 -->|citas K1, K2…| EXP
```

</details>

## Las cuatro capas

| Capa | Carpeta | Qué hay | Resultado |
|---|---|---|---|
| Razonamiento | [`rlm/`](rlm/) | Motor de reglas (`rlm/realestate_rules.py`, la única fuente de verdad), destilación de Qwen3-4B, SFT y GRPO | pass@1: base 10,3 % → SFT 37,7 % → **GRPO 2 47,3 %** |
| Herramientas | [`tool_use/`](tool_use/) | El motor como tools, SERPAVI, zonas tensionadas, Euríbor, Catastro, cartera | 1,7B base: **1 → 20 de 60** con las tools del dominio |
| Conocimiento | [`rag/`](rag/) | 58 normas del BOE y la AEAT, troceado semántico, BM25 + denso, versiones fechadas | Hit@5 56 %; ley en la fecha: 0 % → 60 % |
| Agente | [`agent/`](agent/) | Bucle ReAct, expediente, catálogo de palancas, auditor, banco de 24 tareas, evaluación | ver abajo |

## Resultados del agente

Banco de 24 tareas en 9 categorías, cada una con su comprobación automática. Las cifras
esperadas las calcula el motor, no están escritas a mano. Tabla completa (con ablaciones,
categorías y McNemar) en [`reports/final/resultados.md`](reports/final/resultados.md).

| Sistema | Éxito | IC 95 % | c€/tarea |
|---|---|---|---|
| Qwen3-1.7B base | 6/24 | 12–45 % | 0,26 |
| 1,7B GRPO 2 (fase 1) | 2/24 | 2–26 % | 0,36 |
| 1,7B + SFT con trazas del agente | 7/24 | 15–49 % | 0,46 |
| **Qwen3.8-27B** (sin entrenar) | **21/24** (4 pasadas: 82/96) | 69–96 % | 2,37 |
| Qwen3.8-27B thinking | 22/24 | 74–98 % | 5,09 |
| CodeAct · 1,7B base | 0/24 | 0–14 % | 2,72 |
| Multiagente · 27B (sintetizador con 6 pasos) | 22/24 | 74–98 % | 2,58 |
| Multiagente · el 27B planifica, el 1,7B ejecuta | 12/24 (2 pasadas: 17/48) | 31–69 % | 5,43 |

**Lo que aprendimos:**

- **Escalar gana a entrenar.** 21 frente a 7 (McNemar p = 0,001), por unas 5 veces el coste por
  tarea; por tarea *resuelta*, solo 1,7 veces (2,7 frente a 1,6 c€). El agente con el 1,7B ocupa
  6-6,7 GB de VRAM (pico medido), un tercio de nuestra MIG de 18 GB; el 27B necesita la de 71 GB.
- **Entrenar para el formato equivocado empeora el agente.** El GRPO que sube del 10 al 47 % en
  problemas sueltos baja al 8 % dentro del bucle.
- **El auditor no sube el éxito: garantiza la procedencia.** Sin él, 21 de 24 respuestas del 27B
  llevan alguna cifra que ninguna herramienta calculó; con él, 1.
- **Aprobada no es lo mismo que correcta.** Del 1,7B pasan el check el 40 % de las respuestas
  aprobadas; del 27B, el 94 %. Una cascada del 1,7B al 27B se queda en el 50 % (27B solo: 83 %).
- **El multiagente no mejora al 27B solo** (22 frente a 21), y que el 27B planifique no ayuda al 1,7B
  (17/48 en dos pasadas, como el 1,7B solo). Su primer fallo era el presupuesto del sintetizador, no el reparto.

![Éxito frente a coste](reports/final/pareto.png)

Ocho trazas reales comentadas (buenas, malas, la tool rota, el 27B y el multiagente) en
[`docs/final/trazas.md`](docs/final/trazas.md).

## Levantarlo

```bash
cp .env.example .env          # HF_TOKEN; y UMBRAL_BIG_URL/_MODEL/_KEY para el cerebro big
docker compose build
docker compose up api         # http://localhost:8000/docs
```

Sin Docker: `uv sync --extra agent && uv run arca-api`. Visor de trazas:
`uv run python -m agent.ui`. Una llamada:

```bash
curl -s localhost:8000/agent -H 'content-type: application/json' -d '{
  "task": "Piso de segunda mano en Pamplona por 180.000 €. El último inquilino pagaba 950 € y quiero pedir 1.100 €. ¿Cuánto puedo cobrar y qué neto saco?",
  "brain": "base", "max_steps": 8}'
```

Reproducir la evaluación:

```bash
uv run python -m agent.evaluate --brains base rlm thinking --configs full no_auditor no_playbook flat_memory
bash scripts/final/eval_big.sh big          # el 27B, 4 configuraciones en paralelo
bash scripts/final/eval_multi.sh big        # el multiagente
uv run python scripts/final/tablas_final.py # tablas, gráfica y datos de la web
```

Tests: `uv run pytest -q` (en CPU; no necesitan GPU ni el servicio del 27B).

## Estructura

```
rlm/          fase 1: motor de reglas, datos, destilación, SFT, GRPO, evaluación
tool_use/     fase 2: herramientas, parser de tool calls, bucle a mano
rag/          fase 3: corpus, troceado, retrievers, versiones fechadas, generación con citas
agent/        el agente: bucle ReAct, expediente, auditor, palancas, multiagente, banco, evaluación
api/          FastAPI con un modelo compartido: /reasoning, /tools, /rag, /agent
site/         la web del proyecto (GitHub Pages)
docs/final/   informe, guion de la presentación, plan e issues del proyecto final
docs/faseN/   diseño e informes de cada capa
reports/      resultados (JSON, tablas, gráficas, trazas) de cada fase y del proyecto final
scripts/      scripts de lanzamiento por fase
tests/        tests unitarios
```

La plantilla original de la práctica ARCA está en [`docs/README_arca.md`](docs/README_arca.md).

*Análisis orientativo, no asesoramiento fiscal.*
