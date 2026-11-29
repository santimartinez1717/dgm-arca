"""Cost per brain and configuration, and the success-vs-cost Pareto front (issue #53).

Reads ``agent.evaluate`` outputs (any number of files, every (config, brain) run in them) and
writes a Markdown table and a PNG. The euro cost is an explicit assumption: wall time per task
times the price of one GPU-hour of the MIG slice we run on (``--gpu-hour-eur`` for the whole
GPU, ``--mig-fraction`` of it). VRAM is not in the evaluation rows: pass the measured peak of
each brain with ``--vram brain=GB`` (``torch.cuda.max_memory_reserved``)::

    uv run python scripts/final/coste_pareto.py reports/fase4/circulo_base.json \\
        reports/fase4/circulo_despues.json --label circulo_despues.json:rlm-sft \\
        --vram base=7.6 --vram rlm-sft=7.6 --out reports/final/coste  # + reports/final/pareto.png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def runs_of(path: Path, label: str | None = None) -> list[dict]:
    """One summary per (config, brain) run: success, tokens, seconds per task."""
    runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    out = []
    for key, run in runs.items():
        rows = run["rows"]
        n = len(rows)
        config, brain = key.split("/", 1)
        out.append(
            {
                "config": config,
                "brain": label or brain,
                "n": n,
                "correct": sum(bool(r["correct"]) for r in rows),
                "tokens": sum(r["tokens_used"] for r in rows) / n,
                "seconds": sum(r["seconds"] for r in rows) / n,
            }
        )
    return out


def add_cost(runs: list[dict], gpu_hour_eur: float, mig_fraction: float, vram: dict) -> None:
    for r in runs:
        r["eur_per_task"] = r["seconds"] / 3600 * gpu_hour_eur * mig_fraction
        r["vram_gb"] = vram.get(r["brain"])


def pareto(runs: list[dict]) -> list[dict]:
    """Runs no other run beats on both success (higher) and cost (lower)."""
    front = []
    for r in runs:
        dominated = any(
            o["correct"] / o["n"] >= r["correct"] / r["n"]
            and o["eur_per_task"] <= r["eur_per_task"]
            and (
                o["correct"] / o["n"] > r["correct"] / r["n"]
                or o["eur_per_task"] < r["eur_per_task"]
            )
            for o in runs
        )
        if not dominated:
            front.append(r)
    return sorted(front, key=lambda r: r["eur_per_task"])


def markdown(runs: list[dict], front: list[dict], gpu_hour_eur: float, mig_fraction: float) -> str:
    lines = [
        f"Suposición: {gpu_hour_eur:g} € por hora de GPU entera × {mig_fraction:.3f} de la MIG, "
        "por el tiempo de reloj de cada tarea.",
        "",
        "| Config. | Cerebro | Éxito | Tokens/tarea | s/tarea | VRAM (GB) | €/tarea | Pareto |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(runs, key=lambda r: (r["config"], r["eur_per_task"])):
        vram = "—" if r["vram_gb"] is None else f"{r['vram_gb']:.1f}"
        lines.append(
            f"| {r['config']} | {r['brain']} | {r['correct']}/{r['n']} | {r['tokens']:,.0f} "
            f"| {r['seconds']:.1f} | {vram} | {r['eur_per_task']:.5f} "
            f"| {'✔' if r in front else ''} |"
        )
    return "\n".join(lines) + "\n"


def plot(runs: list[dict], front: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 4))
    for r in runs:
        x, y = r["eur_per_task"], 100 * r["correct"] / r["n"]
        ax.scatter(x, y, color="#1f77b4" if r in front else "#9aa5b1", zorder=3)
        ax.annotate(
            f"{r['brain']} ({r['config']})",
            (x, y),
            textcoords="offset points",
            xytext=(4, 4),
            fontsize=8,
        )
    ax.plot(
        [r["eur_per_task"] for r in front],
        [100 * r["correct"] / r["n"] for r in front],
        color="#1f77b4",
        linewidth=1,
        zorder=2,
    )
    ax.locator_params(axis="x", nbins=5)
    ax.set_xlabel("€ por tarea (suposición)")
    ax.set_ylabel("Éxito en el banco (%)")
    ax.set_title("Éxito frente a coste")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("evals", nargs="+", type=Path)
    parser.add_argument("--label", action="append", default=[], help="file.json:brain name")
    parser.add_argument("--vram", action="append", default=[], help="brain=GB, measured peak")
    parser.add_argument("--gpu-hour-eur", type=float, default=3.5, help="whole GPU, assumption")
    parser.add_argument("--mig-fraction", type=float, default=1 / 7, help="MIG 1g of 7 slices")
    parser.add_argument("--out", type=Path, default=Path("reports/final/coste"))
    parser.add_argument("--plot", type=Path, default=Path("reports/final/pareto.png"))
    args = parser.parse_args()

    labels = dict(item.split(":", 1) for item in args.label)
    vram = {k: float(v) for k, v in (item.split("=", 1) for item in args.vram)}
    runs = [r for p in args.evals for r in runs_of(p, labels.get(p.name))]
    add_cost(runs, args.gpu_hour_eur, args.mig_fraction, vram)
    front = pareto(runs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = markdown(runs, front, args.gpu_hour_eur, args.mig_fraction)
    args.out.with_suffix(".md").write_text(text, encoding="utf-8")
    args.out.with_suffix(".json").write_text(json.dumps(runs, indent=1), encoding="utf-8")
    plot(runs, front, args.plot)
    print(text)


if __name__ == "__main__":
    main()
