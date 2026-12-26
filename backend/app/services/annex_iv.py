"""Draft of the technical documentation in Annex IV of the EU AI Act (Regulation 2024/1689), as a Word file.

A template, not generated text: it lists the nine Annex IV points (paraphrased), fills in what the caller and the
latest gap report actually say, and marks everything else as open. It never states that a point is fulfilled.
"""
from __future__ import annotations

import re
from io import BytesIO

from docx import Document

from app.models.schemas import AnnexIVRequest

OPEN = "[OFFEN: vom Anbieter zu ergänzen]"

# (paraphrased Annex IV point, related AI Act articles in the regulation corpus)
SECTIONS: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("Allgemeine Beschreibung des KI-Systems", (11, 13)),
    ("Bestandteile des Systems und Entwicklungsprozess", (10, 14, 15)),
    ("Überwachung, Funktionsweise und Kontrolle", (13, 14)),
    ("Eignung der Leistungskennzahlen", (15,)),
    ("Risikomanagementsystem", (9,)),
    ("Änderungen während des Lebenszyklus", (11,)),
    ("Angewandte harmonisierte Normen und andere Spezifikationen", (40, 41)),
    ("EU-Konformitätserklärung", (47,)),
    ("System zur Beobachtung nach dem Inverkehrbringen", (72,)),
)


def _xml_safe(text: str) -> str:
    """Word files are XML, which cannot contain control characters."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", text)


def _oversight_note(report: dict | None) -> str:
    """What the latest gap report says about Art. 14, the only AI Act obligation it checks."""
    if report is None:
        return "Menschliche Aufsicht (Art. 14): noch keine Gap-Analyse vorhanden."
    risk = next((r for r in report["risks"] if r["id"] == "aiact-14"), None)
    if risk:
        return f"Menschliche Aufsicht (Art. 14), Gap-Analyse: {risk['title']}. {risk['explanation_de']} {risk['recommendation_de']}"
    if "aiact-14" in report["not_applicable"]:
        return "Menschliche Aufsicht (Art. 14): In den analysierten Dokumenten wurde kein KI-System erwähnt, daher nicht geprüft."
    return "Menschliche Aufsicht (Art. 14): Die Gap-Analyse hat eine passende Textstelle gefunden. Bitte fachlich prüfen."


def build_sections(payload: AnnexIVRequest, report: dict | None) -> list[dict]:
    bodies = {1: [f"System: {payload.system_name}", f"Anbieter: {payload.company_name}",
                  f"Zweckbestimmung: {payload.intended_purpose}"],
              3: [_oversight_note(report)]}
    return [{"number": i, "title": title, "articles": list(articles), "paragraphs": bodies.get(i, []) + [OPEN]}
            for i, (title, articles) in enumerate(SECTIONS, start=1)]


def draft_docx(payload: AnnexIVRequest, report: dict | None) -> bytes:
    doc = Document()
    doc.add_heading("Technische Dokumentation nach Anhang IV KI-Verordnung (Entwurf)", level=0)
    doc.add_paragraph("Automatisch erstellte Vorlage. Keine Rechtsberatung und kein Nachweis der Konformität.")
    for s in build_sections(payload, report):
        doc.add_heading(f"{s['number']}. {s['title']}", level=1)
        doc.add_paragraph("Siehe auch AI Act Art. " + ", ".join(map(str, s["articles"])))
        for p in s["paragraphs"]:
            doc.add_paragraph(_xml_safe(p))
    out = BytesIO()
    doc.save(out)
    return out.getvalue()
