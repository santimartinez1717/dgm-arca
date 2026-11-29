"""Option 2: a memory of solved problems for the phase-1 model, retrieved like any RAG corpus.

The phase-1 failures GRPO could not fix are knowledge gaps that repeat in every problem of a
family: the 3 % depreciation in ``irpf_rental``, the mortgage payment in ``cash_on_cash``, VAT
on new builds (docs/fase1/analisis_fallos_fase1.md). Instead of documents, the corpus here is
the teacher's verified solutions (``rlm/data/sft_traces*.jsonl``): for a new problem, the most
similar solved one is put in the prompt as a worked example.
"""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_TRACES = Path("/home/202201278/clusters/dgx/dgm-arca/rlm/data")
CASE_INSTRUCTION = (
    "Given a buy-to-let investment problem, retrieve a solved problem that needs the same "
    "calculation"
)
CASE_PROMPT = """Ejemplo resuelto de un problema parecido:

Problema: {case_question}

Solución:
{case_solution}

Ahora resuelve este problema de la misma forma.

{question}"""


def load_cases(directory: Path = DEFAULT_TRACES) -> list[dict]:
    """Verified, complete traces that do not cite the teacher's rule sheet, one per question.

    The privileged traces are taken in their rewritten form (``*.rewritten.jsonl``): the raw
    ones quote the answer key.
    """
    cases: dict[str, dict] = {}
    for path in sorted(directory.glob("sft_traces*.jsonl")):
        if "_priv_" in path.name and not path.name.endswith(".rewritten.jsonl"):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            ok = str(row.get("verified")) == "True" and str(row.get("truncated")) == "False"
            if ok and str(row.get("mentions_rules", "False")) == "False":
                cases.setdefault(row["question"], row)
    return list(cases.values())


def build_case_prompt(question: str, case: dict) -> str:
    return CASE_PROMPT.format(
        case_question=case["question"], case_solution=case["trace"].strip(), question=question
    )
