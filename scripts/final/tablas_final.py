"""Tables and the success/cost figure of the final report, from every evaluation of the bench.

    uv run python scripts/final/tablas_final.py   # reports/final/resultados.{md,json}
                                                  # reports/final/pareto.png and site/

It reads the finished JSON of each run or, if the run is still going, its checkpoint
(``.partial.jsonl``), so the tables can be built at any moment: the N column says how many of
the 24 tasks each row has. Every figure comes from the files.

Cost per task is an estimate with stated assumptions (COST_* below): the GPU time a task holds,
priced as the share of an H200 its MIG profile takes. The 27B service is shared and batches
requests, so its figure is an upper bound.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from agent.evaluate import mcnemar, run_check, summarise, wilson

ROOT = Path(__file__).resolve().parents[2]
F4 = ROOT / "reports/fase4"
FINAL = ROOT / "reports/final"
PARTS = FINAL / "partes"

# An H200 rented by the hour (on-demand cloud price, order of magnitude, Nov 2026).
COST_H200_EUR_H = 3.5
# Share of the H200 each brain holds while it works. The 1.7B runs on one process of ~5 GB
# but our MIG slice is 1g.18gb (1/7 of the GPU); the 27B service has a 71 GB MIG (1/2).
GPU_SHARE = {"1,7B": 1 / 7, "27B": 1 / 2}

# Peak GPU memory of each local brain, torch.cuda.max_memory_reserved() on two bench tasks
# (scripts/final/medir_vram.sh writes reports/final/vram.json). Keys by brain label; a brain
# that is not there (CodeAct, the phase-2 adapter, not in this session) shows "—". The 27B is
# not ours to measure: its column shows the MIG the course's service reserves for it.
VRAM_JSON = FINAL / "vram.json"
VRAM_KEY = {
    "Qwen3-1.7B base": "base",
    "Qwen3-1.7B thinking": "thinking",
    "1,7B GRPO 2 (fase 1)": "rlm_grpo2",
    "1,7B SFT con trazas del agente (#18)": "rlm_agent_sft",
    "27B planifica · 1,7B #18 ejecuta": "rlm_agent_sft",
    "27B planifica · 1,7B #18 ejecuta (6 pasos)": "rlm_agent_sft",
}
SERVICE_VRAM_GB = 71

# (agent, brain label, size, trained, file, config/brain key in the file)
SOURCES: list[tuple[str, str, str, str, Path, str]] = [
    ("único", "Qwen3-1.7B base", "1,7B", "no", F4 / "phase4_eval.json", "base"),
    ("único", "Qwen3-1.7B thinking", "1,7B", "no", F4 / "phase4_eval.json", "thinking"),
    ("único", "1,7B GRPO 2 (fase 1)", "1,7B", "SFT+GRPO", F4 / "phase4_eval.json", "rlm"),
    (
        "único",
        "1,7B GRPO 2 + SFT tools (fase 2)",
        "1,7B",
        "SFT+GRPO+SFT",
        F4 / "phase4_eval_rlm_tools.json",
        "rlm",
    ),
    (
        "único",
        "1,7B SFT con trazas del agente (#18)",
        "1,7B",
        "SFT+GRPO+SFT",
        F4 / "circulo_despues.json",
        "rlm",
    ),
    ("único", "Qwen3.8-27B", "27B", "no", PARTS / "eval_big_{config}.json", "big"),
    (
        "único",
        "Qwen3.8-27B thinking",
        "27B",
        "no",
        PARTS / "eval_big_thinking_{config}.json",
        "big_thinking",
    ),
    ("CodeAct", "Qwen3-1.7B base", "1,7B", "no", F4 / "phase4_eval_code.json", "base"),
    ("CodeAct", "Qwen3-1.7B thinking", "1,7B", "no", F4 / "phase4_eval_code.json", "thinking"),
    (
        "único",
        "Qwen3.8-27B (2.ª pasada)",
        "27B",
        "no",
        PARTS / "eval_big_{config}_r2.json",
        "big",
    ),
    ("multi", "27B planifica · 27B ejecuta", "27B", "no", PARTS / "eval_multi_big.json", "big"),
    (
        "multi",
        "27B planifica · 27B ejecuta (sintetizador 6 pasos)",
        "27B",
        "no",
        PARTS / "eval_multi_big_synth6.json",
        "big",
    ),
    (
        "multi",
        "27B planifica · 1,7B #18 ejecuta",
        "27B+1,7B",
        "SFT (ejecutor)",
        PARTS / "eval_multi_rlm.json",
        "rlm",
    ),
    (
        "multi",
        "27B planifica · 1,7B #18 ejecuta (6 pasos)",
        "27B+1,7B",
        "SFT (ejecutor)",
        PARTS / "eval_multi_rlm_steps6.json",
        "rlm",
    ),
]
CONFIGS = ["full", "no_auditor", "no_playbook", "flat_memory"]

# Identical passes of the same system (config full), to measure the noise between runs.
REPEATS: dict[str, list[tuple[Path, str]]] = {
    "Qwen3-1.7B base": [
        (F4 / "phase4_eval.json", "base"),
        (PARTS / "eval_base_full_r2.json", "base"),
        (PARTS / "eval_base_full_r3.json", "base"),
    ],
    "1,7B SFT con trazas del agente (#18)": [
        (F4 / "circulo_despues.json", "rlm"),
        (PARTS / "eval_rlm18_full_r2.json", "rlm"),
        (PARTS / "eval_rlm18_full_r3.json", "rlm"),
    ],
    "Qwen3.8-27B": [
        (PARTS / "eval_big_full.json", "big"),
        (PARTS / "eval_big_full_r2.json", "big"),
        (PARTS / "eval_big_full_r3.json", "big"),
        (PARTS / "eval_big_full_r4.json", "big"),
    ],
    "Qwen3.8-27B thinking": [
        (PARTS / "eval_big_thinking_full.json", "big_thinking"),
        (PARTS / "eval_big_thinking_full_r2.json", "big_thinking"),
    ],
    "Multi · 27B (sintetizador 6 pasos)": [
        (PARTS / "eval_multi_big_synth6.json", "big"),
        (PARTS / "eval_multi_big_synth6_r2.json", "big"),
    ],
    "Multi · 27B planifica, 1,7B #18 ejecuta (6 pasos)": [
        (PARTS / "eval_multi_rlm_steps6.json", "rlm"),
        (PARTS / "eval_multi_rlm_steps6_r2.json", "rlm"),
    ],
}


def repeats() -> list[dict]:
    """Each pass of each system, and all passes pooled with their Wilson interval."""
    out = []
    for label, runs in REPEATS.items():
        passes = []
        for path, brain in runs:
            rows = load_rows(path, brain).get("full", [])
            if rows:
                passes.append((sum(bool(r["correct"]) for r in rows), len(rows)))
        if not passes:
            continue
        k, n = sum(p[0] for p in passes), sum(p[1] for p in passes)
        low, high = wilson(k, n)
        out.append(
            {"system": label, "passes": passes, "correct": k, "n": n, "wilson_95": [low, high]}
        )
    return out


def repeats_section() -> list[str]:
    """The table of ``repeats()`` for resultados.md."""
    out = [
        "",
        "## Repeticiones (configuración completa)",
        "",
        "Pasadas idénticas del mismo sistema: la diferencia entre ellas es el ruido de medir "
        "con 24 "
        "tareas. Las pasadas sin terminar se indican con su N.",
        "",
        "| Sistema | Pasadas | Total | IC 95 % del total |",
        "|---|---|---|---|",
    ]
    for r in repeats():
        k, n, (low, high) = r["correct"], r["n"], r["wilson_95"]
        cells = " · ".join(f"{a}/{b}" for a, b in r["passes"])
        out.append(
            f"| {r['system']} | {cells} | {k}/{n} ({100 * k / n:.0f} %) | "
            f"{100 * low:.0f}–{100 * high:.0f} % |"
        )
    return out


def load_rows(path: Path, brain: str) -> dict[str, list[dict]]:
    """Rows by configuration: from the finished JSON, else from the checkpoint."""
    by_config: dict[str, list[dict]] = defaultdict(list)
    if path.exists():
        for run in json.loads(path.read_text())["runs"].values():
            if run["brain"] == brain:
                by_config[run["config"]].extend(run["rows"])
        return by_config
    partial = path.with_suffix(".partial.jsonl")
    if partial.exists():
        for line in partial.read_text().splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("brain") == brain:
                by_config[row["config"]].append(row)
    return by_config


def cost_eur(seconds: float | None, size: str) -> float | None:
    if seconds is None:
        return None
    share = sum(GPU_SHARE[s] for s in size.split("+"))
    return seconds / 3600 * COST_H200_EUR_H * share


def vram_gb(label: str, agent: str, size: str) -> dict:
    """Local peak (measured) and the service's reservation (not measured), in GB."""
    measured = json.loads(VRAM_JSON.read_text()) if VRAM_JSON.exists() else {}
    key = VRAM_KEY.get(label) if agent != "CodeAct" else None
    local = measured.get(key, {}).get("peak_reserved_gb") if key else None
    return {"vram_local_gb": local, "vram_service_gb": SERVICE_VRAM_GB if "27B" in size else None}


def vram_cell(e: dict) -> str:
    parts = []
    if e.get("vram_local_gb") is not None:
        parts.append(num(e["vram_local_gb"]))
    if e.get("vram_service_gb") is not None:
        parts.append(f"{e['vram_service_gb']}†")
    return " + ".join(parts) or "—"


def collect() -> list[dict]:
    entries = []
    for agent, label, size, trained, pattern, brain in SOURCES:
        for config in CONFIGS:
            path = Path(str(pattern).format(config=config))
            rows = load_rows(path, brain).get(config, [])
            if not rows:
                continue
            seconds = [r["seconds"] for r in rows if r.get("seconds") is not None]
            mean_s = sum(seconds) / len(seconds) if seconds else None
            summary = summarise(rows)
            entries.append(
                {
                    "agent": agent,
                    "brain": label,
                    "size": size,
                    "trained": trained,
                    "config": config,
                    **{k: v for k, v in summary.items()},
                    "mean_seconds": mean_s,
                    "cost_eur": cost_eur(mean_s, size),
                    **vram_gb(label, agent, size),
                    "ids": {r["id"]: bool(r["correct"]) for r in rows},
                    "by_category": by_category(rows),
                    # Answers whose figures or citations no tool produced (the loop audits
                    # every answer, also when the auditor is off and cannot reject it).
                    "unsupported": sum(not (r.get("audit") or {}).get("ok", True) for r in rows),
                    # Success without the "asesor" disclaimer that the auditor itself adds:
                    # the fair success for no_auditor.
                    "correct_no_disclaimer": sum(
                        bool(r["succeeded"])
                        and run_check(no_disclaimer(TASKS[r["id"]]["check"]), r["final_answer"])
                        for r in rows
                    ),
                }
            )
    return entries


TASKS = {
    json.loads(line)["id"]: json.loads(line)
    for line in (ROOT / "agent/bench/tasks.jsonl").read_text().splitlines()
    if line.strip()
}


def no_disclaimer(check: dict) -> dict:
    """The check without its ``contains: asesor`` parts (the disclaimer the auditor adds)."""
    if check.get("type") in ("all", "any"):
        kept = [
            c
            for c in check["checks"]
            if not (c.get("type") == "contains" and c.get("value") == "asesor")
        ]
        return {**check, "checks": [no_disclaimer(c) for c in kept]}
    return check


def by_category(rows: list[dict]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        out[r["category"]][0] += int(r["correct"])
        out[r["category"]][1] += 1
    return dict(out)


def pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.0f} %"


def num(x: float | None, digits: int = 1) -> str:
    return "—" if x is None else f"{x:,.{digits}f}".replace(",", " ").replace(".", ",")


def row_line(e: dict) -> str:
    low, high = wilson(e["correct"], e["n"])
    return (
        f"| {e['agent']} | {e['brain']} | {e['trained']} | {e['correct']}/{e['n']} "
        f"({pct(e['success_rate'])}) | {100 * low:.0f}–{100 * high:.0f} % | "
        f"{num(e['mean_steps'])} | {num(e['mean_tokens'], 0)} | {num(e['mean_seconds'])} | "
        f"{num(e['cost_eur'] and 100 * e['cost_eur'], 2)} | {vram_cell(e)} | "
        f"{pct(e['required_tools_rate'])} |"
    )


HEADER = [
    "| Agente | Cerebro | Entrenado | Éxito | IC 95 % | Pasos | Tokens | s/tarea | "
    "c€/tarea | VRAM (GB) | Tools req. |",
    "|---|---|---|---|---|---|---|---|---|---|---|",
]


def paired(a: dict, b: dict) -> str:
    common = set(a["ids"]) & set(b["ids"])
    only_a = sum(a["ids"][i] and not b["ids"][i] for i in common)
    only_b = sum(b["ids"][i] and not a["ids"][i] for i in common)
    return (
        f"| {a['agent']} · {a['brain']} | {b['agent']} · {b['brain']} | {len(common)} | "
        f"{only_a} | {only_b} | {mcnemar(only_a, only_b):.3f} |"
    )


def markdown(entries: list[dict]) -> str:
    full = [e for e in entries if e["config"] == "full"]
    out = ["# Proyecto final · Resultados del banco (24 tareas)", ""]
    out += ["## Cerebros y agentes (configuración completa)", "", *HEADER]
    out += [row_line(e) for e in full]
    out += [
        "",
        f"Coste: tiempo por tarea × {COST_H200_EUR_H} €/h de una H200 × la fracción de GPU "
        "(1/7 la MIG del 1,7B, 1/2 la del servicio del 27B, que además atiende a otros equipos: "
        "cota superior). c€ = céntimos de euro.",
        "",
        "VRAM: pico de `torch.cuda.max_memory_reserved()` del proceso del agente (pesos, LoRA y "
        "caché de atención; los embeddings del RAG van en CPU, como al servir la API) en las dos "
        "tareas de cribado, las de contexto más largo "
        "(`scripts/final/medir_vram.sh`, `reports/final/vram.json`). †: la MIG que el servicio "
        "del curso reserva para el 27B, no medida por nosotros. «—»: no medida.",
        "",
        "## Ablaciones",
        "",
        "| Cerebro | full | no_auditor | no_playbook | flat_memory |",
        "|---|---|---|---|---|",
    ]
    singles = defaultdict(dict)
    for e in entries:
        if e["agent"] == "único":
            singles[e["brain"]][e["config"]] = e
    for brain, configs in singles.items():
        if len(configs) < 2:
            continue
        cells = [
            f"{configs[c]['correct']}/{configs[c]['n']}" if c in configs else "—" for c in CONFIGS
        ]
        out.append(f"| {brain} | " + " | ".join(cells) + " |")
    out += [
        "",
        "## El auditor: éxito y cifras no respaldadas",
        "",
        "Varias comprobaciones del banco exigen el aviso «consulte a un asesor», que añade el "
        "propio auditor: sin auditor se da también el éxito sin ese requisito. «Sin respaldo»: "
        "respuestas entregadas con alguna cifra o cita que ninguna herramienta produjo.",
        "",
        "| Cerebro | Éxito full | Éxito sin auditor | Ídem, sin exigir el aviso "
        "| Sin respaldo, full | Sin respaldo, sin auditor |",
        "|---|---|---|---|---|---|",
    ]
    for brain, configs in singles.items():
        if "full" in configs and "no_auditor" in configs:
            f, n = configs["full"], configs["no_auditor"]
            out.append(
                f"| {brain} | {f['correct']}/{f['n']} | {n['correct']}/{n['n']} | "
                f"{n['correct_no_disclaimer']}/{n['n']} | {f['unsupported']}/{f['n']} | "
                f"{n['unsupported']}/{n['n']} |"
            )
    out += ["", "## Éxito por categoría (full)", ""]
    cats = sorted({c for e in full for c in e["by_category"]})
    out.append("| Agente · cerebro | " + " | ".join(cats) + " |")
    out.append("|---|" + "---|" * len(cats))
    for e in full:
        cells = [
            "{}/{}".format(*e["by_category"][c]) if c in e["by_category"] else "—" for c in cats
        ]
        out.append(f"| {e['agent']} · {e['brain']} | " + " | ".join(cells) + " |")
    out += repeats_section()
    out += ["", "## McNemar exacto (mismas tareas, full)", ""]
    out += ["| A | B | N | Solo A | Solo B | p |", "|---|---|---|---|---|---|"]
    keyed = {(e["agent"], e["brain"]): e for e in full}
    pairs = [
        (("único", "Qwen3.8-27B"), ("único", "Qwen3-1.7B base")),
        (("único", "Qwen3.8-27B"), ("único", "1,7B SFT con trazas del agente (#18)")),
        (("único", "Qwen3.8-27B thinking"), ("único", "Qwen3.8-27B")),
        (("único", "Qwen3.8-27B (2.ª pasada)"), ("único", "Qwen3.8-27B")),
        (("multi", "27B planifica · 27B ejecuta"), ("único", "Qwen3.8-27B")),
        (("multi", "27B planifica · 27B ejecuta (sintetizador 6 pasos)"), ("único", "Qwen3.8-27B")),
        (
            ("multi", "27B planifica · 1,7B #18 ejecuta"),
            ("único", "1,7B SFT con trazas del agente (#18)"),
        ),
    ]
    pairs.append(
        (
            ("multi", "27B planifica · 1,7B #18 ejecuta (6 pasos)"),
            ("único", "1,7B SFT con trazas del agente (#18)"),
        )
    )
    for a, b in pairs:
        if a in keyed and b in keyed:
            out.append(paired(keyed[a], keyed[b]))
    return "\n".join(out) + "\n"


# Short labels for the plot, and where each one goes (offset in points) so none overlap.
PLOT_LABELS = {
    ("único", "Qwen3-1.7B base"): ("1,7B base", (6, 4)),
    ("único", "Qwen3-1.7B thinking"): ("1,7B thinking", (6, -10)),
    ("único", "1,7B GRPO 2 (fase 1)"): ("1,7B GRPO 2", (-8, -12)),
    ("único", "1,7B GRPO 2 + SFT tools (fase 2)"): ("1,7B GRPO 2 + tools", (6, 2)),
    ("único", "1,7B SFT con trazas del agente (#18)"): ("1,7B SFT trazas (#18)", (-20, 9)),
    ("único", "Qwen3.8-27B"): ("27B", (-22, 0)),
    ("único", "Qwen3.8-27B thinking"): ("27B thinking", (6, 3)),
    ("único", "Qwen3.8-27B (2.ª pasada)"): ("27B, 2.ª pasada", (-78, -3)),
    ("CodeAct", "Qwen3-1.7B base"): ("CodeAct 1,7B base", (-40, 7)),
    ("CodeAct", "Qwen3-1.7B thinking"): ("CodeAct thinking", (6, 5)),
    ("multi", "27B planifica · 27B ejecuta"): ("multi 27B", (6, -3)),
    ("multi", "27B planifica · 27B ejecuta (sintetizador 6 pasos)"): (
        "multi 27B, síntesis 6 pasos",
        (-20, 8),
    ),
    ("multi", "27B planifica · 1,7B #18 ejecuta"): ("multi 27B + 1,7B", (6, -4)),
    ("multi", "27B planifica · 1,7B #18 ejecuta (6 pasos)"): (
        "multi 27B + 1,7B, 6 pasos",
        (-60, 8),
    ),
}
# Repeated passes of a system already plotted are not separate systems: off the frontier.
NOT_ON_FRONTIER = {"Qwen3.8-27B (2.ª pasada)"}


def pareto_front(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The points no other point beats on both cost (lower) and success (higher)."""
    front, best = [], -1.0
    for cost, success in sorted(points, key=lambda p: (p[0], -p[1])):
        if success > best:
            front.append((cost, success))
            best = success
    return front


def plot(entries: list[dict], path: Path) -> None:
    import matplotlib
    import matplotlib.ticker

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    full = [e for e in entries if e["config"] == "full" and e["cost_eur"]]
    # Categorical slots 1-3 of the reference palette (dataviz skill), one per architecture.
    colors = {"único": "#257de0", "CodeAct": "#f47230", "multi": "#00b894"}
    names = {"único": "agente único", "CodeAct": "CodeAct", "multi": "multiagente"}
    fig, ax = plt.subplots(figsize=(7.5, 3.1), dpi=200)
    front = pareto_front(
        [
            (100 * e["cost_eur"], 100 * e["success_rate"])
            for e in full
            if e["brain"] not in NOT_ON_FRONTIER
        ]
    )
    xs, ys = zip(*front, strict=True)
    ax.step(xs, ys, where="post", color="#9c9c9c", lw=1, ls="--", zorder=1)
    ax.annotate(
        "frontera de Pareto",
        (xs[-1], ys[-1]),
        textcoords="offset points",
        xytext=(8, -14),
        fontsize=6.5,
        color="#6b6b6b",
    )
    seen = set()
    for e in full:
        x, y = 100 * e["cost_eur"], 100 * e["success_rate"]
        low, high = wilson(e["correct"], e["n"])
        ax.plot([x, x], [100 * low, 100 * high], color="#d0d0d0", lw=1.2, zorder=2)
        ax.scatter(
            x,
            y,
            s=26,
            color=colors[e["agent"]],
            edgecolor="white",
            linewidth=1,
            zorder=3,
            label=None if e["agent"] in seen else names[e["agent"]],
        )
        seen.add(e["agent"])
        text, offset = PLOT_LABELS.get((e["agent"], e["brain"]), (e["brain"], (6, 4)))
        ax.annotate(
            text, (x, y), textcoords="offset points", xytext=offset, fontsize=6.5, color="#333333"
        )
    ax.set_xscale("log")
    ax.set_xticks([0.25, 0.5, 1, 2, 4])
    ax.set_xticklabels(["0,25", "0,5", "1", "2", "4"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlim(0.18, 8)
    ax.set_ylim(-4, 104)
    ax.set_xlabel("Coste por tarea (céntimos de euro, escala logarítmica)", fontsize=8)
    ax.set_ylabel("Éxito en las 24 tareas (%)", fontsize=8)
    ax.tick_params(labelsize=7, colors="#555555")
    ax.set_title(
        "Éxito frente a coste · barras grises: IC de Wilson al 95 %", fontsize=8.5, loc="left"
    )
    ax.grid(alpha=0.25, lw=0.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path)


def main() -> None:
    entries = collect()
    FINAL.mkdir(parents=True, exist_ok=True)
    (FINAL / "resultados.md").write_text(markdown(entries))
    (FINAL / "resultados.json").write_text(json.dumps(entries, ensure_ascii=False, indent=1))
    plot(entries, FINAL / "pareto.png")
    write_site(entries)
    print(markdown(entries))


SITE = ROOT / "site"
# A trace that shows the whole idea: thoughts, the doubtful fact forked with what_if, and the
# auditor rejecting figures the model computed by hand until it uses only the engine's.
EXAMPLE = ("inconsistent-02", PARTS / "eval_big_full.json", "big")


def write_site(entries: list[dict]) -> None:
    """What the landing page reads: the figures, the plot and one real trace."""
    import shutil

    SITE.mkdir(exist_ok=True)
    slim = [{k: v for k, v in e.items() if k not in ("ids",)} for e in entries]
    (SITE / "resultados.json").write_text(json.dumps(slim, ensure_ascii=False, indent=1))
    (SITE / "repeticiones.json").write_text(json.dumps(repeats(), ensure_ascii=False, indent=1))
    shutil.copy(FINAL / "pareto.png", SITE / "pareto.png")
    shutil.copy(FINAL / "pareto.png", ROOT / "docs/final/pareto.png")
    task_id, path, brain = EXAMPLE
    for row in load_rows(path, brain).get("full", []):
        if row["id"] == task_id:
            keep = ("id", "task", "final_answer", "n_steps", "tokens_used", "seconds", "correct")
            example = {k: row[k] for k in keep}
            example["steps"] = [
                {
                    "thought": s.get("thought", ""),
                    "action": s.get("action"),
                    "observation": (s.get("observation") or "")[:700],
                }
                for s in row["steps"]
            ]
            (SITE / "ejemplo.json").write_text(json.dumps(example, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
