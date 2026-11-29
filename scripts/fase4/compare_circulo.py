"""Bench before and after the SFT on the agent's traces (issue 18): table and McNemar.

Both inputs are ``agent.evaluate`` outputs with brain=rlm and the full configuration, one with
the GRPO 2 adapter and one with ``rlm/weights/agent_sft_lora``. The test is paired on the same
bench tasks, as ``agent.evaluate.compare_brains`` does between brains::

    uv run python scripts/fase4/compare_circulo.py reports/fase4/circulo_antes.json \\
        reports/fase4/circulo_despues.json --out reports/fase4/circulo_comparacion.md
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from agent.evaluate import mcnemar, wilson


def rows_of(path: Path) -> list[dict]:
    """The rows of the single (config, brain) run in an ``agent.evaluate`` output."""
    runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    if len(runs) != 1:
        raise SystemExit(f"{path}: expected one run, found {sorted(runs)}")
    return next(iter(runs.values()))["rows"]


def compare(before: list[dict], after: list[dict]) -> dict:
    """Success per category, the discordant tasks and the exact McNemar p-value."""
    a = {r["id"]: r for r in before}
    b = {r["id"]: r for r in after}
    if set(a) != set(b):
        raise SystemExit(f"different tasks: {sorted(set(a) ^ set(b))}")
    per_category: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for task_id, row in a.items():
        c = per_category[row["category"]]
        c[0] += 1
        c[1] += bool(row["correct"])
        c[2] += bool(b[task_id]["correct"])
    only_before = sorted(t for t in a if a[t]["correct"] and not b[t]["correct"])
    only_after = sorted(t for t in a if b[t]["correct"] and not a[t]["correct"])

    def summary(rows: list[dict]) -> dict:
        n, k = len(rows), sum(bool(r["correct"]) for r in rows)
        return {
            "n": n,
            "correct": k,
            "wilson_95": [round(x, 3) for x in wilson(k, n)],
            "mean_steps": round(sum(r["n_steps"] for r in rows) / n, 2),
            "no_final_answer": sum(not r["succeeded"] for r in rows),
            "audit_rejected": sum(r["audit_rejections"] > 0 for r in rows),
            "substituted": sum(bool(r.get("brain_substituted")) for r in rows),
        }

    return {
        "before": summary(before),
        "after": summary(after),
        "per_category": {k: v for k, v in sorted(per_category.items())},
        "only_before": only_before,
        "only_after": only_after,
        "p": round(mcnemar(len(only_before), len(only_after)), 4),
    }


def markdown(result: dict) -> str:
    bf, af = result["before"], result["after"]

    def pct(s: dict) -> str:
        lo, hi = s["wilson_95"]
        rate = 100 * s["correct"] / s["n"]
        return f"{s['correct']}/{s['n']} ({rate:.1f} %, IC {100 * lo:.0f}–{100 * hi:.0f})"

    lines = [
        "| | Antes (GRPO 2) | Después (SFT trazas) |",
        "|---|---|---|",
        f"| Correctas | {pct(bf)} | {pct(af)} |",
        f"| Pasos medios | {bf['mean_steps']} | {af['mean_steps']} |",
        f"| Sin respuesta final | {bf['no_final_answer']} | {af['no_final_answer']} |",
        f"| Con rechazo del auditor | {bf['audit_rejected']} | {af['audit_rejected']} |",
        "",
        "| Categoría | n | Antes | Después |",
        "|---|---|---|---|",
    ]
    lines += [f"| {c} | {n} | {x} | {y} |" for c, (n, x, y) in result["per_category"].items()]
    lines += [
        "",
        f"Solo antes: {', '.join(result['only_before']) or '—'}. "
        f"Solo después: {', '.join(result['only_after']) or '—'}. "
        f"McNemar exacto: p = {result['p']}.",
    ]
    if bf["substituted"] or af["substituted"]:
        lines.append("")
        lines.append("> **Aviso:** hay filas en que el cerebro no cargó y respondió base.")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--out", type=Path, default=Path("reports/fase4/circulo_comparacion.md"))
    args = parser.parse_args()
    result = compare(rows_of(args.before), rows_of(args.after))
    args.out.write_text(markdown(result), encoding="utf-8")
    args.out.with_suffix(".json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(markdown(result))


if __name__ == "__main__":
    main()
