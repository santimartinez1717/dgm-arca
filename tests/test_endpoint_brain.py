"""The 27B brain behind the course's OpenAI-compatible service, with a fake server."""

import json

import httpx
import pytest

from agent import react_agent
from agent.react_agent import EndpointBrain, brains_from_env, parse_completion, to_openai_messages
from tool_use.parser import parse_tool_calls

TOOLS = [{"type": "function", "function": {"name": "analyze_property", "parameters": {}}}]


def test_history_becomes_openai_format():
    messages = [
        {"role": "system", "content": "You are Umbral."},
        {"role": "user", "content": "Analiza P1"},
        {
            "role": "assistant",
            "content": "Thought: miro el piso",
            "tool_calls": [
                {
                    "type": "function",
                    "function": {"name": "analyze_property", "arguments": {"id": "P1"}},
                },
                {
                    "type": "function",
                    "function": {"name": "find_levers", "arguments": {"id": "P1"}},
                },
            ],
        },
        {"role": "tool", "content": "obs 1", "name": "analyze_property"},
        {"role": "tool", "content": "obs 2", "name": "find_levers"},
        {"role": "tool", "content": "huérfana", "name": "x"},
    ]
    out = to_openai_messages(messages)
    assert [m["role"] for m in out] == ["system", "user", "assistant", "tool", "tool", "user"]
    ids = [c["id"] for c in out[2]["tool_calls"]]
    assert [out[3]["tool_call_id"], out[4]["tool_call_id"]] == ids
    assert json.loads(out[2]["tool_calls"][0]["function"]["arguments"]) == {"id": "P1"}
    assert "<tool_response>" in out[5]["content"]


def test_structured_tool_calls_and_reasoning_become_text():
    body = {
        "choices": [
            {
                "message": {
                    "content": "",
                    "reasoning_content": "pienso",
                    "tool_calls": [
                        {"function": {"name": "what_if", "arguments": json.dumps({"id": "P1"})}}
                    ],
                }
            }
        ],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
    }
    text, prompt, completion = parse_completion(body)
    parsed = parse_tool_calls(text)
    assert parsed.tool_calls[0].name == "what_if"
    assert parsed.tool_calls[0].arguments == {"id": "P1"}
    assert parsed.thinking.strip() == "pienso"
    assert (prompt, completion) == (100, 20)


def test_generate_posts_to_the_server(monkeypatch):
    seen = {}

    def fake_post(url, json, headers, timeout):
        seen.update(url=url, body=json, headers=headers)
        content = (
            '<tool_call>\n{"name": "final_answer", "arguments": {"answer": "ok"}}\n</tool_call>'
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 3},
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    brain = EndpointBrain(url="http://localhost:8001/v1/", model="m", api_key="k")
    text, prompt, completion = brain.generate([{"role": "user", "content": "hola"}], TOOLS)
    assert seen["url"] == "http://localhost:8001/v1/chat/completions"
    assert seen["headers"] == {"Authorization": "Bearer k"}
    assert seen["body"]["chat_template_kwargs"] == {"enable_thinking": False}
    assert seen["body"]["tools"] == TOOLS
    assert parse_tool_calls(text).tool_calls[0].name == "final_answer"
    assert (prompt, completion) == (7, 3)
    assert len(brain.latencies) == 1


@pytest.mark.parametrize("url", ["", "http://localhost:8001/v1"])
def test_big_brains_only_with_url(monkeypatch, url):
    monkeypatch.setenv("UMBRAL_BIG_URL", url)
    brains = brains_from_env()
    assert ("big" in brains) == bool(url)
    assert {"base", "rlm", "thinking"} <= set(brains)
    assert react_agent.EndpointBrain  # exported for agent.multi_agent
