"""Check POST /rag on a running API, the way the grader will (docs/fase3/fase3.md).

    uv run python scripts/fase3/probar_rag.py                         # http://localhost:8000
    uv run python scripts/fase3/probar_rag.py https://<ngrok>.ngrok-free.dev

Each check prints OK or FALLA; the exit code is the number of failures. The first /rag call
loads the generator, so it can take a few minutes on a cold API.
"""

from __future__ import annotations

import re
import sys
import time

import httpx

ABSTAIN = re.compile(
    r"no (?:es|son) suficientes?|insuficientes?|no (?:tengo|dispongo de|hay|encuentro|se "
    r"(?:menciona|encuentra|proporciona))",
    re.IGNORECASE,
)

FIANZA = "¿Cuánta fianza debo pedir al firmar un alquiler de vivienda?"
PLAZO_2019 = (
    "Firmé un contrato de alquiler de vivienda el 1 de febrero de 2019. ¿Cuál era la duración "
    "mínima con las prórrogas obligatorias?"
)
CASES = [
    # (name, request, checks on the response)
    ("sin fecha, híbrido", {"question": FIANZA},
     {"retriever": "hybrid", "law_date": None, "cites": True}),
    ("sin fecha, bm25", {"question": FIANZA, "retriever": "bm25"}, {"retriever": "bm25"}),
    ("sin fecha, denso", {"question": FIANZA, "retriever": "dense"}, {"retriever": "dense"}),
    ("con fecha (opción 1)", {"question": PLAZO_2019},
     {"law_date": "2019-02-01", "source_contains": "lau.md#a9@2019-01-24",
      "answer_contains": "tres"}),
    ("sin respuesta en el corpus",
     {"question": "¿Qué banco ofrece ahora mismo el menor diferencial sobre el euríbor?"},
     {"abstains": True}),
    ("top_k", {"question": "¿Qué tipo de IVA paga una vivienda nueva?", "top_k": 3},
     {"n_chunks": 3}),
]  # fmt: skip


def check(name: str, body: dict, expect: dict, response: httpx.Response) -> list[str]:
    errors = []
    if response.status_code != 200:
        return [f"HTTP {response.status_code}: {response.text[:200]}"]
    data = response.json()
    ids = {c["id"] for c in data["chunks"]}
    if not set(data["citations"]) <= ids:
        errors.append(f"citas fuera de los fragmentos: {set(data['citations']) - ids}")
    if any(not isinstance(c["score"], float) for c in data["chunks"]):
        errors.append("puntuaciones que no son números")
    if expect.get("retriever") and data["retriever"] != expect["retriever"]:
        errors.append(f"retriever {data['retriever']}")
    if "law_date" in expect and data.get("law_date") != expect["law_date"]:
        errors.append(f"law_date {data.get('law_date')} (esperaba {expect['law_date']})")
    if expect.get("cites") and not data["citations"]:
        errors.append("no cita ningún fragmento")
    if expect.get("source_contains") and not any(
        expect["source_contains"] in c["source"] for c in data["chunks"]
    ):
        errors.append(f"ningún fragmento de {expect['source_contains']}")
    if expect.get("answer_contains") and expect["answer_contains"] not in data["answer"].lower():
        errors.append(f"la respuesta no dice «{expect['answer_contains']}»")
    if expect.get("abstains") and not ABSTAIN.search(data["answer"]):
        errors.append("no dice que no lo sabe")
    if expect.get("n_chunks") and len(data["chunks"]) != expect["n_chunks"]:
        errors.append(f"{len(data['chunks'])} fragmentos")
    return errors


def main() -> int:
    url = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
    failures = 0
    with httpx.Client(timeout=900, headers={"ngrok-skip-browser-warning": "1"}) as client:
        health = client.get(f"{url}/health").json()
        rag = health["phases"]["rag"]
        ok = rag["status"] == "ready"
        failures += not ok
        print(f"{'OK   ' if ok else 'FALLA'} /health: rag {rag['status']} {rag.get('detail', '')}")
        for name, body, expect in CASES:
            start = time.time()
            response = client.post(f"{url}/rag", json=body)
            errors = check(name, body, expect, response)
            failures += bool(errors)
            answer = (
                response.json().get("answer", "")[:110].replace("\n", " ")
                if response.status_code == 200
                else ""
            )
            mark = "OK   " if not errors else "FALLA"
            print(f"{mark} {name} ({time.time() - start:.0f} s) {'; '.join(errors)}")
            if answer:
                print(f"        «{answer}…»")
        bad = client.post(f"{url}/rag", json={"question": "x", "retriever": "magic"})
        ok = bad.status_code == 422
        failures += not ok
        print(f"{'OK   ' if ok else 'FALLA'} retriever inválido → {bad.status_code}")
    print(f"\n{failures} fallos")
    return failures


if __name__ == "__main__":
    sys.exit(main())
