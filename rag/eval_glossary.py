"""The lay-to-legal glossary (rag/glossary.py) against plain retrieval, on three question sets.

* ``original``: the 51 questions written with the corpus of phase 3. The glossary was written
  knowing their failures, so the gain here is optimistic.
* ``nuevas``: the questions added later by another teammate (not looked at when writing the
  glossary): the honest test.
* ``fecha``: the 17 dated questions, retrieved by date (rag/temporal.py), with and without it.

Same index and hybrid as ``/rag`` (semantic p90, λ = 0.2).

    uv run python -m rag.eval_glossary
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ORIGINAL_GOLD_REV = "3d0add2"  # last commit of the 51-question gold set


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default="reports/fase3/phase3_glossary.json")
    args = parser.parse_args()

    import subprocess

    from rag.download_corpus import AS_OF
    from rag.evaluate import first_rank, load_gold, score_rankings
    from rag.generate import RagConfig, RagPipeline
    from rag.glossary import expand_query
    from rag.gold import resolve
    from rag.ingest import load_corpus
    from rag.temporal import question_date, resolve_temporal

    pipeline = RagPipeline(RagConfig(temporal=True))
    pipeline.load(generator=False)
    gold = resolve(load_gold("rag/gold/gold.jsonl"), load_corpus(), pipeline.chunks)
    old = subprocess.run(
        ["git", "show", f"{ORIGINAL_GOLD_REV}:rag/gold/gold.jsonl"],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    original_ids = {json.loads(line)["id"] for line in old.splitlines() if line.strip()}
    sets = {
        "original": [g for g in gold if g["id"] in original_ids],
        "nuevas": [g for g in gold if g["id"] not in original_ids],
    }
    hybrid = pipeline.retrievers["hybrid"]
    report: dict = {}
    for name, questions in sets.items():
        plain = [[h.chunk.id for h in hybrid.search(g["question"], 20)] for g in questions]
        expanded = [
            [h.chunk.id for h in hybrid.search(expand_query(g["question"]), 20)] for g in questions
        ]
        report[name] = {
            "n": len(questions),
            "sin_glosario": score_rankings(plain, questions),
            "con_glosario": score_rankings(expanded, questions),
            "per_question": {
                g["id"]: {
                    "sin": first_rank(p, set(g["relevant_chunk_ids"])),
                    "con": first_rank(e, set(g["relevant_chunk_ids"])),
                    "expandida": expand_query(g["question"]) != g["question"],
                }
                for g, p, e in zip(questions, plain, expanded, strict=True)
            },
        }

    dated = resolve_temporal(
        load_gold("rag/gold/temporal.jsonl"), pipeline.temporal.versions, AS_OF
    )
    temporal = pipeline.temporal
    rows = {"sin_glosario": [], "con_glosario": []}
    for g in dated:
        on = question_date(g["question"]) or AS_OF
        rows["sin_glosario"].append(
            [h.chunk.id for h in temporal.search(g["question"], 20, "hybrid", on=on)]
        )
        rows["con_glosario"].append(
            [h.chunk.id for h in temporal.search(expand_query(g["question"]), 20, "hybrid", on=on)]
        )
    report["fecha"] = {"n": len(dated)} | {k: score_rankings(v, dated) for k, v in rows.items()}

    for name in ("original", "nuevas", "fecha"):
        for variant in ("sin_glosario", "con_glosario"):
            m = report[name][variant]
            print(
                f"{name:<9} {variant:<13} n={report[name]['n']:<3} hit@1 {m['hit@1']:.3f} "
                f"hit@5 {m['hit@5']:.3f} hit@10 {m['hit@10']:.3f} mrr {m['mrr']:.3f}",
                flush=True,
            )
    out = Path(args.out)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"report: {out}")


if __name__ == "__main__":
    main()
