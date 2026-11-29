"""The light multi-agent: planner, executors on a shared case file, audited synthesis."""

from __future__ import annotations

import json

from agent.multi_agent import MultiAgent, parse_plan
from tests.test_react_agent import RECORD, ScriptedBrain, answer, call, isolated_db  # noqa: F401


def make_multi(planner_script: list[str], executor_script: list[str]) -> tuple[MultiAgent, ...]:
    planner = ScriptedBrain(planner_script, name="planner")
    executor = ScriptedBrain(executor_script, name="executor")
    agent = MultiAgent(brains={"base": executor, "big": planner}, planner_brain="big")
    return agent, planner, executor


def test_parse_plan_reads_json_and_falls_back():
    assert parse_plan('<think>x</think>["a", "b"]', "t") == ["a", "b"]
    assert parse_plan('Plan:\n```json\n["a"]\n```', "t") == ["a"]
    assert parse_plan("no plan", "t") == ["t"]
    assert parse_plan("[1, 2]", "t") == ["t"]
    assert parse_plan(json.dumps(list("abcde")), "t") == ["a", "b", "c"]


def test_two_executors_share_the_case_file_and_the_synthesis_is_audited():
    agent, planner, executor = make_multi(
        [
            json.dumps(["Registra y analiza P1", "Resume P1"]),
            # synthesiser: the figure comes from the first executor's analysis
            answer("La rentabilidad neta de P1 sale del motor."),
        ],
        [
            RECORD,
            call("analyze_property", property_id="P1"),
            answer("P1 analizado."),
            answer("P1 resumido."),
        ],
    )
    response = agent.run("Piso en Valencia de 180.000 € por 850 €/mes", max_steps=6, brain="base")
    assert response["subtasks"] == ["Registra y analiza P1", "Resume P1"]
    assert response["succeeded"]
    assert [s["action"]["name"] for s in response["steps"]] == [
        "record_property",
        "analyze_property",
        "final_answer",
        "final_answer",
        "final_answer",
    ]
    assert response["n_steps"] == 5
    # planner (1 call) + executor (4) + synthesiser (1), 120 tokens each
    assert response["tokens_used"] == 6 * 120
    # the synthesiser saw the executors' findings and the shared case file
    synth_prompt = planner.seen[-1]
    assert "P1 analizado." in synth_prompt[-1]["content"]
    assert "net_yield_pct" in synth_prompt[0]["content"]
    assert "multi(planner=big, executor=base)" in response["model"]


def test_a_simple_task_goes_to_one_executor_without_synthesis():
    agent, planner, executor = make_multi(
        ['["¿A cuánto está el Euríbor?"]'], [answer("No tengo ese dato.")]
    )
    response = agent.run("¿A cuánto está el Euríbor?", max_steps=4, brain="base")
    assert response["subtasks"] == ["¿A cuánto está el Euríbor?"]
    assert len(planner.seen) == 1 and len(executor.seen) == 1
    assert response["n_steps"] == 1
