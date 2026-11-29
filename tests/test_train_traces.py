"""Loading the agent's SFT examples (agent/train_traces.py, issue 18)."""

import json

from agent.train_traces import load_examples


class CharTokenizer:
    """One token per character: enough to test the length filter."""

    eos_token = "<|im_end|>"

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": list(text)}


def write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_load_examples_filters_leaks_and_length(tmp_path):
    path = tmp_path / "sft.jsonl"
    write(
        path,
        [
            {"id": "a", "category": "yield", "prompt": "p" * 10, "completion": "ok<|im_end|>"},
            {"id": "b", "category": "yield", "prompt": "p" * 90, "completion": "too long"},
            {"id": "c", "category": "cost", "prompt": "p", "completion": "the key says 3,673"},
        ],
    )
    kept, stats = load_examples(path, CharTokenizer(), max_length=50)
    assert kept == [{"prompt": "p" * 10, "completion": "ok"}]  # EOS left to TRL
    assert stats["dropped_leak"] == 1 and stats["dropped_too_long"] == 1
    assert stats["examples"] == 3 and stats["runs"] == 3
