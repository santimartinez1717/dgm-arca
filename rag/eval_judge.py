"""Judge saved RAG answers with Qwen3-4B, and check the judge against hand labels first.

For each answer in ``reports/fase3/phase3_generation_<name>.json`` the judge sees the question,
the reference answer, the text of the passages the generator saw and the answer. Output:
``reports/fase3/phase3_judge_<name>.json`` with a verdict per answer, faithfulness, and, where
``reports/fase3/phase3_manual_labels.json`` has labels for that report, the agreement.

    uv run python -m rag.eval_judge temporal_fecha_think temporal_hoy_think   # validate
    uv run python -m rag.eval_judge base base_think rlm_think                   # then use
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

REPORTS = Path("reports/fase3")


def chunk_texts() -> dict[str, str]:
    """Text of every chunk id the reports can cite: normal index and article versions."""
    from rag.generate import RagConfig, RagPipeline

    pipeline = RagPipeline(RagConfig(temporal=True, embedding_device="cpu"))
    pipeline.load(generator=False)
    texts = {c.id: c.text for c in pipeline.chunks}
    texts |= {c.id: c.text for c in pipeline.temporal.versions}
    return texts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("names", nargs="+", help="suffixes of phase3_generation_<name>.json")
    parser.add_argument("--model", default="Qwen/Qwen3-4B")
    parser.add_argument("--batch-size", type=int, default=4)
    args = parser.parse_args()

    from rag.judge import JUDGE_SYSTEM_PROMPT, build_judge_prompt, parse_judgment
    from rlm.generation import Generator

    t0 = time.time()
    texts = chunk_texts()
    manual = json.loads((REPORTS / "phase3_manual_labels.json").read_text())["labels"]
    judge = Generator(args.model, enable_thinking=False, system_prompt=JUDGE_SYSTEM_PROMPT).load()
    print(f"judge {args.model} ready ({time.time() - t0:.0f} s)", flush=True)

    for name in args.names:
        report = json.loads((REPORTS / f"phase3_generation_{name}.json").read_text())
        items = report["items"]
        prompts = [
            build_judge_prompt(
                it["question"],
                None if it.get("unanswerable") else it.get("reference"),
                [texts.get(cid, "") for cid, *_ in it["chunks"]],
                it["answer"],
            )
            for it in items
        ]
        judgments = []
        for start in range(0, len(prompts), args.batch_size):
            out = judge.generate(prompts[start : start + args.batch_size], max_new_tokens=256)
            judgments += [parse_judgment(samples[0][0]) for samples in out]
            print(f"{name}: {len(judgments)}/{len(prompts)} ({time.time() - t0:.0f} s)", flush=True)

        rows = [{"id": it["id"], **j} for it, j in zip(items, judgments, strict=True)]
        verdicts = Counter(r["verdict"] for r in rows)
        faithful = [r["faithful"] for r in rows if r["faithful"] is not None]
        summary = {
            "verdicts": dict(verdicts),
            "faithful_rate": round(sum(faithful) / len(faithful), 3) if faithful else None,
            "unparsed": verdicts.get(None, 0),
        }
        labels = manual.get(name)
        if labels:
            pairs = [(labels[r["id"]], r["verdict"]) for r in rows if r["id"] in labels]
            summary["agreement_with_manual"] = round(sum(a == b for a, b in pairs) / len(pairs), 3)
            summary["confusion_manual_vs_judge"] = dict(Counter(f"{a}->{b}" for a, b in pairs))
        out = REPORTS / f"phase3_judge_{name}.json"
        out.write_text(
            json.dumps(
                {"judge": args.model, "summary": summary, "items": rows},
                ensure_ascii=False,
                indent=1,
            )
        )
        print(name, json.dumps(summary, ensure_ascii=False), flush=True)
    print(f"done ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
