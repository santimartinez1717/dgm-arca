"""Light multi-agent Umbral: a planner splits the task, ReAct executors solve the parts and a
synthesiser writes the answer, which the deterministic auditor verifies.

    planner (big, no tools) -> subtasks as JSON
    executor i (ReAct loop, the brain under test) -> one subtask, shared case file
    synthesiser (big, ReAct loop) -> final_answer from the executors' findings
    verifier: agent/auditor.py, as in the single agent: every figure must come from a tool

All the runs share one ``session_id``, so the case file holds every figure and passage the
executors produced and the auditor checks the synthesis against all of them. The class is a
``ReActAgent``: ``agent.evaluate`` configures it (auditor, playbook, memory) and runs it on the
same bench, with ``--agent multi``; ``--brains`` picks the executors' brain and
``UMBRAL_PLANNER_BRAIN`` (default ``big``) the planner's and synthesiser's.
"""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from dataclasses import dataclass
from typing import Any

from agent.react_agent import ReActAgent

log = logging.getLogger(__name__)

MAX_SUBTASKS = 3
# Steps of the synthesiser (UMBRAL_SYNTH_STEPS): 3 was too few, see EXPERIMENTS.md 29/11.
SYNTH_STEPS = int(os.environ.get("UMBRAL_SYNTH_STEPS", "3"))

PLAN_PROMPT = (
    "You are the planner of Umbral, a team of agents that analyses Spanish rental property "
    "investments. Split the user's task into at most {n} independent subtasks for executor "
    "agents that have the tools (property analysis, screening, legal levers, what-if, "
    "knowledge base of Spanish law, market data). Each subtask must be self-contained and "
    "short, in Spanish, and name the properties it is about. If the task is simple, or asks "
    "for something impossible or illegal, return a single subtask: the task itself. Do not "
    "compute anything. Answer only with a JSON list of strings."
)
EXECUTOR_TASK = (
    "{task}\n\n---\nEres el subagente {i} de {n}. Tu parte: {sub}\n"
    "Resuelve solo esta parte con las herramientas y termina con final_answer con las cifras "
    "que te devuelvan las herramientas."
)
SYNTH_TASK = (
    "{task}\n\n---\nHallazgos de los subagentes (cada cifra sale de una herramienta):\n"
    "{findings}\n\nRedacta la respuesta final para el usuario, en español, usando solo estas "
    "cifras y las del expediente. Si falta algo imprescindible, puedes llamar a una "
    "herramienta. Termina con final_answer."
)
JSON_LIST = re.compile(r"\[.*\]", re.DOTALL)


def parse_plan(text: str, task: str, limit: int = MAX_SUBTASKS) -> list[str]:
    """The planner's subtasks; the task itself if the plan cannot be read."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    match = JSON_LIST.search(text)
    if match:
        try:
            plan = json.loads(match.group(0))
        except json.JSONDecodeError:
            plan = None
        if isinstance(plan, list):
            subtasks = [s.strip() for s in plan if isinstance(s, str) and s.strip()]
            if subtasks:
                return subtasks[:limit]
    return [task]


@dataclass
class MultiAgent(ReActAgent):
    planner_brain: str = os.environ.get("UMBRAL_PLANNER_BRAIN", "big")
    # Steps per executor; by default the run's budget is split among them.
    executor_steps: int | None = (
        int(os.environ["UMBRAL_EXECUTOR_STEPS"])
        if os.environ.get("UMBRAL_EXECUTOR_STEPS")
        else None
    )

    def plan(self, task: str) -> tuple[list[str], int]:
        """Subtasks and the tokens the planner used."""
        brain = self.brain(self.planner_brain)
        messages = [
            {"role": "system", "content": PLAN_PROMPT.format(n=MAX_SUBTASKS)},
            {"role": "user", "content": task},
        ]
        try:
            text, prompt_tokens, completion_tokens = brain.generate(messages, None)
        except Exception as exc:  # noqa: BLE001 - a failed plan falls back to one executor
            log.warning("planner failed, one executor: %s", exc)
            return [task], 0
        return parse_plan(text, task), prompt_tokens + completion_tokens

    def run(
        self,
        task: str,
        max_steps: int = 10,
        brain: str = "rlm",
        session_id: str | None = None,
        confirm: bool = False,
    ) -> dict[str, Any]:
        session = session_id or uuid.uuid4().hex
        subtasks, plan_tokens = self.plan(task)
        n = len(subtasks)
        if n == 1:
            # Nothing to split: one executor answers, as the single agent would.
            parts = [super().run(task, max_steps, brain, session, confirm)]
            return merge(parts, parts[0], subtasks, plan_tokens, self.planner_brain, brain)
        per_executor = self.executor_steps or max(3, max_steps // n)
        parts = []
        for i, sub in enumerate(subtasks, 1):
            prompt = EXECUTOR_TASK.format(task=task, i=i, n=n, sub=sub)
            parts.append(super().run(prompt, per_executor, brain, session, confirm))
        findings = "\n".join(
            f"{i}. {sub}\n{part.final_answer.strip() or '(sin respuesta)'}"
            for i, (sub, part) in enumerate(zip(subtasks, parts, strict=True), 1)
        )
        synth = super().run(
            SYNTH_TASK.format(task=task, findings=findings),
            SYNTH_STEPS,
            self.planner_brain,
            session,
            confirm,
        )
        parts.append(synth)
        return merge(parts, synth, subtasks, plan_tokens, self.planner_brain, brain)


def merge(
    parts: list[Any], final: Any, subtasks: list[str], plan_tokens: int, planner: str, brain: str
) -> dict[str, Any]:
    """One response for the evaluation: the final run's answer and audit, everyone's steps."""
    out = final.model_dump()
    out["steps"] = [step for part in parts for step in part.model_dump()["steps"]]
    out["n_steps"] = sum(part.n_steps for part in parts)
    out["tokens_used"] = plan_tokens + sum(part.tokens_used for part in parts)
    out["levers"] = [lever for part in parts for lever in part.levers]
    out["scenarios"] = [s for part in parts for s in part.scenarios]
    out["model"] = f"multi(planner={planner}, executor={brain}): {final.model}"
    out["subtasks"] = subtasks
    return out
