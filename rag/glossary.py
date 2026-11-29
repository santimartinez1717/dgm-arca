"""A glossary from the investor's words to the law's, added to the query before retrieving.

Our hardest retrieval failures are vocabulary gaps that no embedding bridges: "piso usado" in the
question, "segundas y ulteriores entregas de edificaciones" in the VAT law. HyDE could not help
(the 1.7B generator does not know those terms either, EXPERIMENTS.md). A glossary is domain
knowledge written once: when a lay expression appears, its legal equivalents are appended to the
query (BM25 and dense see them; the generator still sees the original question).

Honesty note: the entries were written knowing the gold set's failures, so the 51 questions
overstate the gain. It is also measured on questions written by someone else (Bernardo's 8
additions) and on the dated set, and must not make the rest worse.
"""

from __future__ import annotations

import re

# (pattern on the question, legal terms to append). Patterns are case-insensitive and match
# whole words; keep entries general (vocabulary of the field), not answers to gold questions.
GLOSSARY: list[tuple[str, str]] = [
    # buying
    (r"(piso|vivienda|casa)s? (usad[oa]s?|de segunda mano)|segunda mano",
     "segundas y ulteriores entregas de edificaciones transmisiones patrimoniales"),
    (r"(vivienda|piso|casa)s? nuev[oa]s?|obra nueva|al promotor|promotora",
     "primera entrega de edificaciones tipo reducido impuesto sobre el valor añadido"),
    (r"\bitp\b", "impuesto sobre transmisiones patrimoniales"),
    (r"\biva\b", "impuesto sobre el valor añadido"),
    (r"valor de referencia|catastro", "valor de referencia catastral base imponible"),
    # letting
    (r"inquilin[oa]s?", "arrendatario"),
    (r"casero|propietari[oa]s? que alquila|arrendador", "arrendador"),
    (r"\balquil(er|a|ar|o|é|ado|ada)\w*", "arrendamiento de vivienda"),
    (r"honorarios|comisi[oó]n de (la )?(agencia|inmobiliaria)|agencia inmobiliaria",
     "gastos de gestión inmobiliaria y de formalización del contrato"),
    (r"subir (el )?alquiler|subida (del|de la) (alquiler|renta)|actualizar (el )?alquiler",
     "actualización de la renta"),
    (r"echar al inquilino|no renovar|recuperar (el piso|la vivienda)",
     "extinción del contrato prórroga obligatoria necesidad del arrendador"),
    (r"(piso|vivienda|casa)s? vac[ií][oa]s?|sin alquilar|desocupad[oa]",
     "inmuebles desocupados con carácter permanente imputación de rentas inmobiliarias"),
    (r"(piso|apartamento|vivienda)s? tur[ií]stic[oa]s?",
     "viviendas de uso turístico actividad del artículo 5 e) comunidad de propietarios"),
    (r"comunidad de vecinos", "comunidad de propietarios propiedad horizontal"),
    (r"zona tensionada", "zona de mercado residencial tensionado"),
    # taxes and costs
    (r"plusval[ií]a", "impuesto sobre el incremento de valor de los terrenos de naturaleza urbana"),
    (r"\bibi\b", "impuesto sobre bienes inmuebles"),
    (r"desgrav\w+|deduc\w+", "gastos deducibles reducción rendimiento neto"),
    (r"amortiza\w* (del|el) (piso|inmueble|vivienda)|amortizaci[oó]n del (piso|inmueble)",
     "amortización del inmueble 3 por ciento coste de adquisición"),
    # mortgage
    (r"hipoteca", "préstamo hipotecario contrato de crédito inmobiliario"),
    (r"amortizar (parte|anticipadamente)|amortizaci[oó]n anticipada|adelantar pagos",
     "reembolso anticipado compensación"),
    (r"dejar de pagar|impagos?|no pago", "vencimiento anticipado mora cuotas"),
]  # fmt: skip

_COMPILED = [(re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.IGNORECASE), terms) for p, terms in GLOSSARY]


def expand_query(question: str) -> str:
    """The question plus the legal terms of every glossary entry it mentions (each once)."""
    extra: list[str] = []
    for pattern, terms in _COMPILED:
        if pattern.search(question) and terms not in extra:
            extra.append(terms)
    return f"{question} ({'; '.join(extra)})" if extra else question
