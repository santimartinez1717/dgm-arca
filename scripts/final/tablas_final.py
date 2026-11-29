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


def repeats_section() -> list[str]:
    """Each pass of each system, and all passes pooled with their Wilson interval."""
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
        cells = " · ".join(f"{a}/{b}" for a, b in passes)
        out.append(
            f"| {label} | {cells} | {k}/{n} ({100 * k / n:.0f} %) | "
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
        "VRAM: pico de `torch.cuda.max_memory_reserved()` del proceso del agente (cerebro, "
        "embeddings del RAG y contexto) en las dos tareas de cribado, las de contexto más largo "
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


def plot(entries: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    full = [e for e in entries if e["config"] == "full" and e["mean_tokens"]]
    colors = {"único": "#2f6fb3", "CodeAct": "#b8860b", "multi": "#2e8b57"}
    fig, ax = plt.subplots(figsize=(7.5, 4.5), dpi=150)
    for e in full:
        low, high = wilson(e["correct"], e["n"])
        y = 100 * e["success_rate"]
        ax.errorbar(
            e["mean_tokens"] / 1000,
            y,
            yerr=[[y - 100 * low], [100 * high - y]],
            fmt="o",
            color=colors[e["agent"]],
            ecolor="#bbbbbb",
            capsize=3,
        )
        ax.annotate(
            f"{e['brain']}" + ("" if e["agent"] == "único" else f" ({e['agent']})"),
            (e["mean_tokens"] / 1000, y),
            textcoords="offset points",
            xytext=(6, 4),
            fontsize=7,
        )
    ax.set_xlabel("Tokens medios por tarea (miles)")
    ax.set_ylabel("Éxito en el banco (%), IC 95 %")
    ax.set_title("Umbral · éxito frente a coste en 24 tareas", fontsize=10)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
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
EXAMPLE = ("lever-01", PARTS / "eval_big_full.json", "big")


def write_site(entries: list[dict]) -> None:
    """What the landing page reads: the figures, the plot and one real trace."""
    import shutil

    SITE.mkdir(exist_ok=True)
    slim = [{k: v for k, v in e.items() if k not in ("ids",)} for e in entries]
    (SITE / "resultados.json").write_text(json.dumps(slim, ensure_ascii=False, indent=1))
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
