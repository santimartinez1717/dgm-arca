"""Data for the tool-use SFT: each phase 1 train problem solved by whichever system got it right.

The base model with the domain tools and the GRPO 2 adapter without tools score about the same
on the phase 1 test (51 and 54 of 120) but solve different problems: tools win IRPF, GRPO 2
wins the legal rent and net yield, and one of the two is right in 77 (docs/fase2/fase2.md). The
SFT data keeps, for every train problem, one verified-correct solution:

* the tool conversation of the base model (``phase1_compare --save-messages``), if it was
  right: the adapter learns the ``<tool_call>`` format GRPO 2 lost, and to call for IRPF;
* otherwise GRPO 2's own reasoning (``rlm.evaluate`` report), if it was right, put in the same
  tool-loop prompt: the adapter learns that with the tools on offer it may still reason.

Each conversation is split into one example per assistant turn (prompt = everything before
it, completion = that turn), so the loss never falls on a tool result: training on them would
teach the model to write observations itself. Tool-call arguments are stored as JSON strings
(Qwen3's template prints strings as they are) so that Arrow does not merge the argument
dicts of different tools into one schema full of nulls.

Run::

    uv run python -m tool_use.build_sft_data \\
        --tools reports/fase2/sft_tools/tools_shard*.json \\
        --reasoning reports/fase2/sft_tools/grpo2_traces.json \\
        --out rlm/data/sft_tools.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

THINK_TAGS = re.compile(r"</?think>")


def reasoning_content(raw: str) -> str:
    """GRPO 2's ``<think>…</think><answer>…</answer>`` as visible text ending in the answer.

    The tool loop runs with Qwen3's thinking switched off, so the template puts an empty
    ``<think></think>`` before every assistant turn; the reasoning goes in the content.
    """
    return THINK_TAGS.sub("", raw).strip()


def _jsonable_message(message: dict[str, Any]) -> dict[str, Any]:
    out = {"role": message["role"], "content": message.get("content") or ""}
    if message.get("tool_calls"):
        out["tool_calls"] = [
            {
                "type": "function",
                "function": {
                    "name": c["function"]["name"],
                    "arguments": json.dumps(c["function"]["arguments"], ensure_ascii=False),
                },
            }
            for c in message["tool_calls"]
        ]
    if message.get("name"):
        out["name"] = message["name"]
    return out


def turn_examples(
    messages: list[dict[str, Any]], tools: list[dict], family: str, source: str
) -> list[dict[str, Any]]:
    """One prompt/completion example per assistant turn of a conversation."""
    messages = [_jsonable_message(m) for m in messages]
    return [
        {
            "prompt": messages[:i],
            "completion": [message],
            "tools": json.dumps(tools, ensure_ascii=False),
            "chat_template_kwargs": {"enable_thinking": False},
            "family": family,
            "source": source,
        }
        for i, message in enumerate(messages)
        if message["role"] == "assistant"
    ]


def build(
    tool_rows: list[dict[str, Any]], reasoning_rows: list[dict[str, Any]], tools: list[dict]
) -> tuple[list[dict[str, Any]], Counter]:
    """Pick one correct solution per problem (tools first) and split it into examples."""
    from tool_use.executor import DOMAIN_INSTRUCTIONS
    from tool_use.phase1_compare import ANSWER_INSTRUCTION

    by_question = {r["question"]: r for r in reasoning_rows if r.get("is_correct")}
    examples, picked = [], Counter()
    for row in tool_rows:
        if row.get("correct") and row.get("messages"):
            examples += turn_examples(row["messages"], tools, row["family"], "tools")
            picked[(row["family"], "tools")] += 1
        elif row["question"] in by_question:
            trace = reasoning_content(by_question[row["question"]]["raw"])
            conversation = [
                {"role": "system", "content": DOMAIN_INSTRUCTIONS},
                {"role": "user", "content": row["question"] + ANSWER_INSTRUCTION},
                {"role": "assistant", "content": trace},
            ]
            examples += turn_examples(conversation, tools, row["family"], "reasoning")
            picked[(row["family"], "reasoning")] += 1
        else:
            picked[(row["family"], "none")] += 1
    return examples, picked


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tools", nargs="+", required=True, help="phase1_compare reports")
    parser.add_argument("--reasoning", required=True, help="rlm.evaluate report of GRPO 2")
    parser.add_argument("--out", default="rlm/data/sft_tools.jsonl")
    args = parser.parse_args()

    from tool_use.tools import default_registry

    tool_rows = [r for p in args.tools for r in json.loads(Path(p).read_text())["rows"]]
    report = json.loads(Path(args.reasoning).read_text())
    reasoning_rows = next(iter(report.values()))["rows"]
    examples, picked = build(tool_rows, reasoning_rows, default_registry().definitions())

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for example in examples:
            handle.write(json.dumps(example, ensure_ascii=False) + "\n")
    families = sorted({f for f, _ in picked})
    print(f"{len(tool_rows)} problems -> {len(examples)} examples in {out}")
    print(f"{'family':<18}{'tools':>7}{'reasoning':>11}{'none':>6}")
    for f in families:
        counts = [picked[(f, source)] for source in ("tools", "reasoning", "none")]
        print(f"{f:<18}{counts[0]:>7}{counts[1]:>11}{counts[2]:>6}")


if __name__ == "__main__":
    main()
