#!/usr/bin/env python3
"""Extract full text + producer index from the award PDFs."""
import fitz, re, pathlib, json

PDIR = pathlib.Path(__file__).parent / "pdfs"
OUT = pathlib.Path(__file__).parent / "pdf_text"
OUT.mkdir(exist_ok=True)

files = {
    "AIOA 2023": "aioa2023.pdf",
    "AIOA 2024": "aioa2024.pdf",
    "AIOA 2025": "aioa2025.pdf",
    "AGOA 2024": "agoa2024.pdf",
}

for label, fn in files.items():
    p = PDIR / fn
    if not p.exists():
        print(f"MISSING {fn}"); continue
    doc = fitz.open(p)
    txt = []
    for page in doc:
        txt.append(page.get_text())
    full = "\n".join(txt)
    slug = fn.replace(".pdf", ".txt")
    (OUT / slug).write_text(full)
    print(f"{label}: {doc.page_count} pages, {len(full)} chars -> {slug}")
    doc.close()
