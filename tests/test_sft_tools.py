"""Tool-use SFT data: one correct solution per problem, the loss never on a tool result."""

from __future__ import annotations

import json

from tool_use.build_sft_data import build, reasoning_content, turn_examples

TOOLS = [{"type": "function", "function": {"name": "acquisition_cost", "parameters": {}}}]

CONVERSATION = [
    {"role": "system", "content": "sys"},
    {"role": "user", "content": "q"},
    {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "type": "function",
                "function": {"name": "acquisition_cost", "arguments": {"price": 1}},
            }
        ],
    },
    {"role": "tool", "name": "acquisition_cost", "content": '{"total": 2}'},
    {"role": "assistant", "content": "<answer>2</answer>"},
]


def test_one_example_per_assistant_turn_and_none_ends_in_a_tool_result():
    examples = turn_examples(CONVERSATION, TOOLS, "acquisition_cost", "tools")
    assert len(examples) == 2
    assert all(e["completion"][0]["role"] == "assistant" for e in examples)
    assert [m["role"] for m in examples[1]["prompt"]] == ["system", "user", "assistant", "tool"]
    # Arguments as a JSON string, so Arrow does not merge argument schemas of different tools.
    call = examples[0]["completion"][0]["tool_calls"][0]["function"]
    assert call["arguments"] == '{"price": 1}'
    assert json.loads(examples[0]["tools"]) == TOOLS
    assert examples[0]["chat_template_kwargs"] == {"enable_thinking": False}


def test_reasoning_content_drops_the_think_tags():
    assert reasoning_content("<think>\nIVA 10 %\n</think>\n<answer>5</answer>") == (
        "IVA 10 %\n\n<answer>5</answer>"
    )


def test_build_prefers_tools_then_reasoning_then_nothing():
    tool_rows = [
        {"question": "a", "family": "f", "correct": True, "messages": CONVERSATION},
        {"question": "b", "family": "f", "correct": False, "messages": CONVERSATION},
        {"question": "c", "family": "f", "correct": False, "messages": CONVERSATION},
    ]
    reasoning_rows = [
        {"question": "a", "is_correct": True, "raw": "<think>x</think><answer>1</answer>"},
        {"question": "b", "is_correct": True, "raw": "<think>y</think><answer>2</answer>"},
        {"question": "c", "is_correct": False, "raw": "<think>z</think><answer>3</answer>"},
    ]
    examples, picked = build(tool_rows, reasoning_rows, TOOLS)
    assert picked == {("f", "tools"): 1, ("f", "reasoning"): 1, ("f", "none"): 1}
    reasoning = [e for e in examples if e["source"] == "reasoning"]
    assert len(reasoning) == 1 and reasoning[0]["completion"][0]["content"] == "y<answer>2</answer>"
