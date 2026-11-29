"""HyDE and multi-query against the plain hybrid retriever, on the 51 gold questions.

Same index as ``/rag`` (semantic p90, hybrid λ = 0.2). The generated passages and rewritten
questions are saved with the report, so the failures can be read.

    uv run python -m rag.eval_rewrite            # GPU: ~5 min; CPU: much longer
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default="reports/fase3/phase3_rewrite.json")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--embedding-device", default=None)
    args = parser.parse_args()

    from rag.evaluate import first_rank, load_gold, score_rankings
    from rag.generate import RagConfig, RagPipeline, SharedGenerator, strip_thinking
    from rag.gold import resolve
    from rag.ingest import load_corpus
    from rag.rewrite import (
        HYDE_PROMPT,
        MULTI_QUERY_PROMPT,
        REWRITE_SYSTEM_PROMPT,
        hyde_search,
        parse_queries,
        rrf,
    )

    t0 = time.time()
    config = RagConfig(temporal=False, embedding_device=args.embedding_device)
    pipeline = RagPipeline(config)
    pipeline.load(generator=False)
    gold = resolve(load_gold("rag/gold/gold.jsonl"), load_corpus(), pipeline.chunks)
    questions = [g["question"] for g in gold]
    generator = SharedGenerator(
        config.generator_model, enable_thinking=False, system_prompt=REWRITE_SYSTEM_PROMPT
    ).load()

    def generate(prompts: list[str], max_new_tokens: int) -> list[str]:
        texts = []
        for start in range(0, len(prompts), args.batch_size):
            out = generator.generate(
                prompts[start : start + args.batch_size], max_new_tokens=max_new_tokens
            )
            texts += [strip_thinking(samples[0][0]) for samples in out]
            print(f"generated {len(texts)}/{len(prompts)} ({time.time() - t0:.0f} s)", flush=True)
        return texts

    passages = generate([HYDE_PROMPT.format(question=q) for q in questions], 200)
    rewrites = [
        parse_queries(t)
        for t in generate([MULTI_QUERY_PROMPT.format(question=q) for q in questions], 160)
    ]

    hybrid = pipeline.retrievers["hybrid"]
    bm25, dense = pipeline.retrievers["bm25"], pipeline.retrievers["dense"]
    variants = {"hybrid": [], "hyde": [], "multi_query": [], "hyde+multi_query": []}
    for q, passage, extra in zip(questions, passages, rewrites, strict=True):
        base = hybrid.search(q, 20)
        hyde = hyde_search(q, passage, bm25, dense, config.weight_bm25, 20)
        multi = rrf([base] + [hybrid.search(r, 20) for r in extra], 20)
        variants["hybrid"].append([h.chunk.id for h in base])
        variants["hyde"].append([h.chunk.id for h in hyde])
        variants["multi_query"].append([h.chunk.id for h in multi])
        variants["hyde+multi_query"].append([h.chunk.id for h in rrf([multi, hyde], 20)])

    report: dict = {"generator": config.generator_model, "variants": {}}
    for name, rankings in variants.items():
        metrics = score_rankings(rankings, gold)
        report["variants"][name] = metrics
        print(
            f"{name:<17} hit@1 {metrics['hit@1']:.3f} hit@5 {metrics['hit@5']:.3f} "
            f"hit@10 {metrics['hit@10']:.3f} mrr {metrics['mrr']:.3f}",
            flush=True,
        )
    report["per_question"] = [
        {
            "id": g["id"],
            "question": g["question"],
            "hyde_passage": passages[i],
            "rewrites": rewrites[i],
            "first_rank": {
                name: first_rank(r[i], set(g["relevant_chunk_ids"])) for name, r in variants.items()
            },
        }
        for i, g in enumerate(gold)
    ]
    report["elapsed_s"] = round(time.time() - t0, 1)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"report: {out} ({report['elapsed_s']} s)")


if __name__ == "__main__":
    main()
