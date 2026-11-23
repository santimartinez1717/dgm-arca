"""Fine-tune Qwen3-Embedding on our domain with the contrastive loss from class.

1. **Pairs.** For chunks of the ``/rag`` index, Qwen3-1.7B writes the question an investor
   would ask that the chunk answers, in plain words (the same gap our gold set has: "piso
   usado" vs "segundas entregas"). Chunks relevant to any gold question are **excluded**, and
   so is every other chunk of the same document section, so the model cannot learn the exam.
2. **Training.** MultipleNegativesRankingLoss: in each batch, a question must score its own
   chunk above the other chunks of the batch (in-batch negatives, InfoNCE). The question is
   embedded with the query instruction, as at retrieval time.
3. **Evaluation** is ``rag.evaluate``-style on the 51 gold questions with the new model
   (``--eval``), against the original one.

    uv run python -m rag.finetune_embed --pairs 1500          # GPU: pairs + training
    uv run python -m rag.finetune_embed --eval                # GPU: hit@k / MRR before & after
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

PAIRS_PATH = Path("reports/fase3/phase3_finetune_pairs.jsonl")
MODEL_DIR = Path("rag/weights/qwen3_embedding_umbral")
QUESTION_PROMPT = (
    "Este es un fragmento de un documento oficial español sobre vivienda, alquiler o "
    "impuestos:\n\n{chunk}\n\nEscribe una sola pregunta que haría alguien que compra una vivienda "
    "para alquilarla y que este fragmento responde. Usa palabras corrientes, no las del texto "
    "legal, y no menciones el número de artículo. Solo la pregunta."
)


def excluded_chunks(chunks, gold_resolved: list[dict]) -> set[str]:
    """Chunks relevant to a gold question, plus their neighbours (±2) in the same document:
    a section is split in several chunks and they share vocabulary."""
    by_doc: dict[str, list] = {}
    for c in chunks:
        by_doc.setdefault(c.doc_id, []).append(c)
    index = {c.id: c for c in chunks}
    out = set()
    for g in gold_resolved:
        for cid in g["relevant_chunk_ids"]:
            c = index[cid]
            out |= {n.id for n in by_doc[c.doc_id] if abs(n.index - c.index) <= 2}
    return out


def candidate_chunks(chunks, excluded: set[str], n: int, seed: int = 0, min_chars: int = 200):
    pool = [c for c in chunks if c.id not in excluded and len(c.text) >= min_chars]
    random.Random(seed).shuffle(pool)
    return pool[:n]


def make_pairs(n: int, batch_size: int) -> None:
    from rag.evaluate import load_gold
    from rag.generate import RagConfig, RagPipeline, SharedGenerator, strip_thinking
    from rag.gold import resolve
    from rag.ingest import load_corpus

    t0 = time.time()
    config = RagConfig(temporal=False)
    pipeline = RagPipeline(config)
    pipeline.load(generator=False)
    gold = resolve(load_gold("rag/gold/gold.jsonl"), load_corpus(), pipeline.chunks)
    excluded = excluded_chunks(pipeline.chunks, gold)
    chosen = candidate_chunks(pipeline.chunks, excluded, n)
    print(f"{len(pipeline.chunks)} chunks, {len(excluded)} excluded (gold ±2), {len(chosen)} used")
    generator = SharedGenerator(config.generator_model, enable_thinking=False).load()
    PAIRS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PAIRS_PATH.open("w", encoding="utf-8") as f:
        for start in range(0, len(chosen), batch_size):
            batch = chosen[start : start + batch_size]
            prompts = [QUESTION_PROMPT.format(chunk=c.text[:1500]) for c in batch]
            out = generator.generate(prompts, max_new_tokens=80)
            for c, samples in zip(batch, out, strict=True):
                question = strip_thinking(samples[0][0]).split("\n")[0].strip()
                if question.endswith("?") and len(question) > 15:
                    pair = {"question": question, "chunk_id": c.id, "chunk": c.text}
                    f.write(json.dumps(pair, ensure_ascii=False) + "\n")
            print(
                f"pairs {start + len(batch)}/{len(chosen)} ({time.time() - t0:.0f} s)", flush=True
            )


def train(epochs: int, batch_size: int, lr: float, max_per_doc: int = 0) -> None:
    from datasets import Dataset
    from sentence_transformers import (
        SentenceTransformer,
        SentenceTransformerTrainer,
        SentenceTransformerTrainingArguments,
    )
    from sentence_transformers.losses import MultipleNegativesRankingLoss

    from rag.embed import DEFAULT_MODEL, DEFAULT_QUERY_INSTRUCTION

    pairs = [json.loads(line) for line in PAIRS_PATH.read_text(encoding="utf-8").splitlines()]
    if max_per_doc:
        # random chunks mirror the corpus (93 % BOE, 47 % LIRPF + RIRPF: the distractors), not
        # the questions; a cap per document keeps the long tax laws from dominating
        per_doc: dict[str, int] = {}
        kept = []
        for p in pairs:
            doc = p["chunk_id"].rsplit("-", 1)[0]
            per_doc[doc] = per_doc.get(doc, 0) + 1
            if per_doc[doc] <= max_per_doc:
                kept.append(p)
        print(f"{len(kept)} of {len(pairs)} pairs with at most {max_per_doc} per document")
        pairs = kept
    data = Dataset.from_dict(
        {"anchor": [p["question"] for p in pairs], "positive": [p["chunk"] for p in pairs]}
    )
    model = SentenceTransformer(DEFAULT_MODEL)
    model.max_seq_length = 384  # with batch 16, ~12-15 GB: the GPU may be shared
    args = SentenceTransformerTrainingArguments(
        output_dir=str(MODEL_DIR) + "_ckpt",
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        learning_rate=lr,
        warmup_ratio=0.1,
        bf16=True,
        logging_steps=10,
        save_strategy="no",
        batch_sampler="no_duplicates",
        # the question is embedded with the query instruction, as at retrieval time
        prompts={"anchor": f"Instruct: {DEFAULT_QUERY_INSTRUCTION}\nQuery: "},
    )
    trainer = SentenceTransformerTrainer(
        model=model,
        args=args,
        train_dataset=data,
        loss=MultipleNegativesRankingLoss(model),
    )
    trainer.train()
    model_dir = MODEL_DIR.with_name(MODEL_DIR.name + (f"_max{max_per_doc}" if max_per_doc else ""))
    model.save(str(model_dir))
    print(f"saved {model_dir} ({len(pairs)} pairs)")


def evaluate(out: Path, model_dir: Path = MODEL_DIR) -> None:
    from rag.chunking import SentenceCache, semantic_chunks
    from rag.embed import DEFAULT_MODEL, Embedder
    from rag.evaluate import load_gold, rank_lists, score_rankings
    from rag.generate import RagConfig
    from rag.gold import resolve
    from rag.ingest import load_corpus
    from rag.retriever import BM25Retriever, DenseRetriever, fuse

    c = RagConfig()
    documents = load_corpus()
    base = Embedder(DEFAULT_MODEL)
    # the chunking stays the one of /rag (decided with the original model's sentences)
    chunks = semantic_chunks(
        documents, SentenceCache(documents, base, c.max_chunk_chars, c.index_dir),
        c.semantic_threshold, c.max_chunk_chars,
    )  # fmt: skip
    gold = resolve(load_gold("rag/gold/gold.jsonl"), documents, chunks)
    questions = [g["question"] for g in gold]
    bm25 = BM25Retriever(chunks)
    bm25_pools = [bm25.search(q, 20) for q in questions]
    report = {}
    for name, embedder in (("original", base), ("ajustado", Embedder(str(model_dir)))):
        dense = DenseRetriever(chunks, embedder, c.index_dir)
        dense_pools = dense.search_many(questions, 20)
        hybrid = [
            fuse(b, d, c.weight_bm25, 20) for b, d in zip(bm25_pools, dense_pools, strict=True)
        ]
        report[name] = {
            "dense": score_rankings(rank_lists(dense_pools), gold),
            "hybrid": score_rankings(rank_lists(hybrid), gold),
        }
        for kind, m in report[name].items():
            print(
                f"{name:<9} {kind:<6} hit@1 {m['hit@1']:.3f} hit@5 {m['hit@5']:.3f} "
                f"hit@10 {m['hit@10']:.3f} mrr {m['mrr']:.3f}",
                flush=True,
            )
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"report: {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--pairs", type=int, default=0, help="generate this many pairs first")
    parser.add_argument("--no-train", action="store_true")
    parser.add_argument("--eval", action="store_true", help="only evaluate the saved model")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--max-per-doc", type=int, default=0, help="cap of pairs per document")
    args = parser.parse_args()
    if args.eval:
        suffix = f"_max{args.max_per_doc}" if args.max_per_doc else ""
        evaluate(
            Path(f"reports/fase3/phase3_finetune_eval{suffix}.json"),
            MODEL_DIR.with_name(MODEL_DIR.name + suffix),
        )
        return
    if args.pairs:
        make_pairs(args.pairs, batch_size=8)
    if not args.no_train:
        train(args.epochs, args.batch_size, args.lr, args.max_per_doc)


if __name__ == "__main__":
    main()
