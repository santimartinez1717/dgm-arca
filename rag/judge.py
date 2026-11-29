"""An LLM judge for the RAG answers: correctness against the reference and faithfulness to the
passages the generator saw.

``figures_match`` (rag/eval_generation.py) only checks that the reference's numbers appear in
the answer: it misses paraphrases and accepts right numbers from the wrong example. The judge
(Qwen3-4B, a larger model than the 1.7B generator) reads question, reference, passages and
answer, and returns a verdict and whether every claim is supported by a passage. It is
validated against hand labels before it is trusted (``rag/eval_judge.py``).
"""

from __future__ import annotations

import json
import re

VERDICTS = ("correcta", "incorrecta", "abstiene", "cortada")

JUDGE_SYSTEM_PROMPT = (
    "Eres un evaluador estricto de respuestas sobre normativa inmobiliaria y fiscal española. "
    "Respondes solo con un objeto JSON."
)

JUDGE_PROMPT = """Evalúa la respuesta de un asistente.

Pregunta: {question}

Respuesta de referencia (correcta): {reference}

Pasajes que vio el asistente:
{passages}

Respuesta del asistente:
{answer}

Clasifica la respuesta del asistente en una de estas categorías:
- "correcta": da en lo esencial la misma respuesta que la referencia (aunque con otras palabras).
- "incorrecta": afirma algo que contradice la referencia o responde otra cosa.
- "abstiene": dice que la información no es suficiente o que no lo sabe, sin dar una respuesta.
- "cortada": no llega a una conclusión (se interrumpe, o es solo un razonamiento sin respuesta).
Si la referencia dice que la pregunta no tiene respuesta en los documentos, abstenerse es
"correcta".

Indica también si es fiel a los pasajes: "fiel" es true solo si cada afirmación de la respuesta
se apoya en algún pasaje (aunque la respuesta sea incorrecta).

Responde solo con este JSON:
{{"veredicto": "...", "fiel": true, "sin_apoyo": ["afirmaciones sin pasaje"], "motivo": "..."}}"""

UNANSWERABLE_REFERENCE = (
    "Los documentos no contienen la respuesta: lo correcto es decir que no se sabe."
)


def build_judge_prompt(
    question: str, reference: str | None, passages: list[str], answer: str, max_chars: int = 1500
) -> str:
    shown = "\n\n".join(f"[{i}] {p[:max_chars]}" for i, p in enumerate(passages, 1))
    return JUDGE_PROMPT.format(
        question=question,
        reference=reference or UNANSWERABLE_REFERENCE,
        passages=shown or "(ninguno)",
        answer=answer.strip() or "(vacía)",
    )


def parse_judgment(text: str) -> dict:
    """The judge's JSON; a verdict outside the four (or no JSON) becomes ``None``."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        data = {}
    verdict = str(data.get("veredicto", "")).strip().lower()
    return {
        "verdict": verdict if verdict in VERDICTS else None,
        "faithful": data.get("fiel") if isinstance(data.get("fiel"), bool) else None,
        "unsupported": [str(x) for x in data.get("sin_apoyo", []) or []],
        "reason": str(data.get("motivo", "")),
        "raw": text.strip()[:600],
    }
