"""Does reranking the top 20 with Qwen3-Reranker move the answer up? On the 51 gold questions.

Pool: the 20 first hits of the retriever used by ``/rag`` (semantic p90, hybrid λ = 0.2).
Compares the pool's own order with the reranker's, and the reranker with its default English
instruction against none. Runs on CPU in a few minutes (one pass per question-passage pair).

    uv run python -m rag.eval_rerank
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--pool", type=int, default=20)
    parser.add_argument("--device", default=None)
    parser.add_argument("--out", default="reports/fase3/phase3_rerank.json")
    args = parser.parse_args()

    from rag.evaluate import first_rank, load_gold, score_rankings
    from rag.generate import RagConfig, RagPipeline
    from rag.gold import resolve
    from rag.ingest import load_corpus
    from rag.rerank import GENERIC_RERANK_INSTRUCTION, Reranker, rerank

    t0 = time.time()
    pipeline = RagPipeline(RagConfig(temporal=False, embedding_device=args.device))
    pipeline.load(generator=False)
    gold = resolve(load_gold("rag/gold/gold.jsonl"), load_corpus(), pipeline.chunks)
    pools = [pipeline.retrievers["hybrid"].search(g["question"], args.pool) for g in gold]
    reranker = Reranker(device=args.device)
    print(f"pools ready, reranker on {reranker.device} ({time.time() - t0:.0f} s)", flush=True)

    variants = {"hybrid": [[h.chunk.id for h in p] for p in pools]}
    for name, instruction in (("rerank", reranker.instruction), ("rerank_generic", None)):
        if instruction is None:
            reranker.instruction = GENERIC_RERANK_INSTRUCTION
        rankings = []
        for i, (g, pool) in enumerate(zip(gold, pools, strict=True)):
            rankings.append([h.chunk.id for h in rerank(g["question"], pool, reranker, len(pool))])
            if (i + 1) % 10 == 0:
                print(f"{name}: {i + 1}/{len(gold)} ({time.time() - t0:.0f} s)", flush=True)
        variants[name] = rankings

    report: dict = {"pool": args.pool, "reranker": reranker.model_id, "variants": {}}
    for name, rankings in variants.items():
        metrics = score_rankings(rankings, gold)
        report["variants"][name] = metrics
        print(
            f"{name:<15} hit@1 {metrics['hit@1']:.3f} hit@5 {metrics['hit@5']:.3f} "
            f"hit@10 {metrics['hit@10']:.3f} mrr {metrics['mrr']:.3f}",
            flush=True,
        )
    report["per_question_first_rank"] = {
        g["id"]: {
            name: first_rank(rankings[i], set(g["relevant_chunk_ids"]))
            for name, rankings in variants.items()
        }
        for i, g in enumerate(gold)
    }
    in_pool = np.mean(
        [
            bool(set(v) & set(g["relevant_chunk_ids"]))
            for v, g in zip(variants["hybrid"], gold, strict=True)
        ]
    )
    report["answer_in_pool"] = float(in_pool)
    report["elapsed_s"] = round(time.time() - t0, 1)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(
        f"answer in the pool of {args.pool}: {in_pool:.3f}; report: {out} ({report['elapsed_s']} s)"
    )


if __name__ == "__main__":
    main()
