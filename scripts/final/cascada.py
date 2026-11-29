"""Simulated cascade, from runs already made: the 1.7B answers first and the task goes to the
27B only when the auditor did not approve the 1.7B's answer. Pairs pass i of the 1.7B with pass i
of the 27B (config full). Also: how many auditor-approved answers pass the check.

    uv run python scripts/final/cascada.py     # prints Markdown; also reports/final/cascada.md

Cost per task as in tablas_final.py (s/task × 3.5 €/h × MIG share: 1/7 for the 1.7B, 1/2 for the
27B); the cascade pays the 1.7B always and the 27B only on the escalated tasks.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
F4 = ROOT / "reports/fase4"
P = ROOT / "reports/final/partes"
EUR_H = 3.5
SMALL = {
    "1,7B base": [
        (F4 / "phase4_eval.json", "base"),
        (P / "eval_base_full_r2.json", "base"),
        (P / "eval_base_full_r3.json", "base"),
    ],
    "1,7B SFT con trazas (#18)": [
        (F4 / "circulo_despues.json", "rlm"),
        (P / "eval_rlm18_full_r2.json", "rlm"),
        (P / "eval_rlm18_full_r3.json", "rlm"),
    ],
}
BIG = [
    (P / "eval_big_full.json", "big"),
    (P / "eval_big_full_r2.json", "big"),
    (P / "eval_big_full_r3.json", "big"),
]


def rows(path: Path, brain: str) -> dict[str, dict]:
    for run in json.loads(path.read_text())["runs"].values():
        if run["brain"] == brain and run["config"] == "full":
            return {r["id"]: r for r in run["rows"]}
    return {}


def cents(seconds: float, share: float) -> float:
    return seconds / 3600 * EUR_H * share * 100


def main() -> None:
    out = [
        "# Cascada simulada: el 1,7B primero, el 27B si el auditor no aprueba",
        "",
        "| Pequeño | Éxito solo pequeño | Cascada | Escaladas | Solo 27B "
        "| c€ pequeño | c€ cascada | c€ 27B |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, smalls in SMALL.items():
        k = n = esc = ok_s = ok_b = 0
        c_cas = c_s = c_b = 0.0
        for (ps, bs), (pb, bb) in zip(smalls, BIG, strict=True):
            small, big = rows(ps, bs), rows(pb, bb)
            for i, s in small.items():
                b = big[i]
                cs, cb = cents(s["seconds"], 1 / 7), cents(b["seconds"], 1 / 2)
                up = not s["succeeded"]
                k += b["correct"] if up else s["correct"]
                n += 1
                esc += up
                ok_s += s["correct"]
                ok_b += b["correct"]
                c_cas += cs + (cb if up else 0)
                c_s += cs
                c_b += cb
        out.append(
            f"| {name} | {ok_s}/{n} | {k}/{n} ({100 * k / n:.0f} %) | {esc}/{n} | "
            f"{ok_b}/{n} | {c_s / n:.2f} | {c_cas / n:.2f} | {c_b / n:.2f} |"
        )
    out += [
        "",
        "## ¿Aprobada por el auditor = correcta?",
        "",
        "| Cerebro | Aprobadas | Pasan el check |",
        "|---|---|---|",
    ]
    for name, runs in {**SMALL, "Qwen3.8-27B": BIG}.items():
        a = c = 0
        for path, brain in runs:
            for r in rows(path, brain).values():
                if r["succeeded"]:
                    a += 1
                    c += r["correct"]
        out.append(f"| {name} | {a} | {c} ({100 * c / a:.0f} %) |")
    text = "\n".join(out) + "\n"
    (ROOT / "reports/final/cascada.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
