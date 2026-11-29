"""Option 2 measured: the phase-1 model with and without a retrieved worked example.

For each of the 300 test problems, the most similar verified trace of the training data is
retrieved (Qwen3-Embedding, query instruction ``CASE_INSTRUCTION``) and put before the problem.
Same model (GRPO 2), verifier and 2,048 tokens as the phase-1 headline (47.3 %), which is read
from ``--baseline`` instead of being recomputed.

    uv run python -m rag.eval_case_memory --limit 40     # smoke test
    uv run python -m rag.eval_case_memory                # 300 problems, ~2-3 h on the MIG
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", default="rlm/data/test.jsonl")
    parser.add_argument("--model", default="Qwen/Qwen3-1.7B")
    parser.add_argument(
        "--adapter", default="/home/202201278/clusters/dgx/dgm-arca/rlm/weights/grpo2_lora"
    )
    parser.add_argument("--baseline", default="reports/fase1/eval_grpo2_17b_2048.json")
    parser.add_argument("--max-new-tokens", type=int, default=2048)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", default="reports/fase3/phase3_case_memory.json")
    args = parser.parse_args()

    from rag.case_memory import CASE_INSTRUCTION, build_case_prompt, load_cases
    from rag.embed import Embedder
    from rlm.evaluate import evaluate_model, pass_at_1

    t0 = time.time()
    rows = [json.loads(line) for line in Path(args.data).read_text().splitlines() if line.strip()]
    rows = rows[: args.limit] if args.limit else rows
    cases = load_cases()
    leaked = {r["question"] for r in rows} & {c["question"] for c in cases}
    if leaked:
        raise SystemExit(f"{len(leaked)} test problems are in the case memory")
    print(f"{len(rows)} problems, {len(cases)} verified cases", Counter(c["family"] for c in cases))

    embedder = Embedder()
    case_vectors = np.asarray(embedder.embed_passages([c["question"] for c in cases]))
    query_vectors = np.asarray(
        embedder.embed_queries([r["question"] for r in rows], CASE_INSTRUCTION)
    )
    best = (query_vectors @ case_vectors.T).argmax(axis=1)
    del embedder  # free the GPU for the generator
    retrieved = [cases[i] for i in best]
    same_family = float(
        np.mean([c["family"] == r["family"] for c, r in zip(retrieved, rows, strict=True)])
    )
    print(f"retrieved case of the same family: {same_family:.3f} ({time.time() - t0:.0f} s)")

    augmented = [
        r | {"question": build_case_prompt(r["question"], c)}
        for r, c in zip(rows, retrieved, strict=True)
    ]
    results = evaluate_model(
        args.model, args.adapter, augmented, args.max_new_tokens, args.batch_size
    )

    # reports/fase1/eval_*.json: {"<run name>": {"summary": ..., "rows": [...]}}
    baseline = json.loads(Path(args.baseline).read_text())
    baseline_rows = next(iter(baseline.values()))["rows"]
    base_by_q = {b["question"]: b for b in baseline_rows}
    per_family: dict[str, dict] = defaultdict(lambda: {"n": 0, "with_case": 0, "baseline": 0})
    for row, res, case in zip(rows, results, retrieved, strict=True):
        fam = per_family[row["family"]]
        fam["n"] += 1
        fam["with_case"] += int(res["is_correct"])
        base = base_by_q.get(row["question"])
        fam["baseline"] += int(bool(base and base.get("is_correct")))
        res["case_question"] = case["question"]
        res["case_family"] = case["family"]
        res["question"] = row["question"]
        res["baseline_correct"] = bool(base and base.get("is_correct"))
    report = {
        "model": f"{args.model}+{Path(args.adapter).name}",
        "n": len(rows),
        "pass@1_with_case": pass_at_1(results),
        "pass@1_baseline": float(np.mean([r["baseline_correct"] for r in results])),
        "baseline_found": sum(r["question"] in base_by_q for r in rows),
        "retrieved_same_family": same_family,
        "truncated": sum(r["truncated"] for r in results),
        "per_family": dict(per_family),
        "elapsed_s": round(time.time() - t0, 1),
        "results": results,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(
        json.dumps(
            {k: v for k, v in report.items() if k != "results"}, ensure_ascii=False, indent=1
        )
    )


if __name__ == "__main__":
    main()
