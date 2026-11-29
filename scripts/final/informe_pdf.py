"""docs/final/informe.md -> docs/final/informe.pdf (A4, compact), with markdown-pdf (PyMuPDF).

    uv run --no-project --with markdown-pdf python scripts/final/informe_pdf.py

No pandoc or LaTeX on the DGX and no pango for weasyprint: PyMuPDF needs no system libraries.
Prints the page count: the report must fit in 3 pages.
"""

from pathlib import Path

import pymupdf
from markdown_pdf import MarkdownPdf, Section

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs/final/informe.md"
OUT = ROOT / "docs/final/informe.pdf"

CSS = """
body { font-family: Helvetica, Arial, sans-serif; font-size: 8.6pt; line-height: 1.28;
       color: #111; }
h1 { font-size: 14pt; margin: 0 0 2pt 0; }
h2 { font-size: 10.5pt; margin: 7pt 0 2pt 0; color: #1f3f6b; }
p { margin: 2pt 0 3pt 0; text-align: justify; }
ul, ol { margin: 1pt 0 3pt 0; padding-left: 14pt; }
li { margin: 0 0 1pt 0; }
table { border-collapse: collapse; width: 100%; font-size: 7.4pt; margin: 3pt 0; }
th, td { border: 0.5pt solid #9aa5b1; padding: 1.5pt 3pt; text-align: right; }
th { background: #eef2f6; }
td:nth-child(1), td:nth-child(2), th:nth-child(1), th:nth-child(2) { text-align: left; }
/* a three-column table is text (the decisions), not figures */
td:nth-child(3):last-child, th:nth-child(3):last-child { text-align: left; }
code { font-family: Courier; font-size: 7.8pt; }
img { width: 100%; }
"""


def main() -> None:
    text = SRC.read_text()
    pdf = MarkdownPdf(toc_level=0)
    pdf.meta["title"] = "Umbral · informe técnico"
    pdf.meta["author"] = "Bernardo Ordás, Enrique Rodríguez, Santiago Martínez Díe"
    section = Section(text, root=str(SRC.parent), paper_size="A4", borders=(36, 32, -36, -32))
    pdf.add_section(section, user_css=CSS)
    pdf.save(OUT)
    print(f"{OUT}: {pymupdf.open(OUT).page_count} pages")


if __name__ == "__main__":
    main()
