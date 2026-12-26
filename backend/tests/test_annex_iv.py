import asyncio
from io import BytesIO

import docx
import pytest
from pydantic import ValidationError

from app.agents.workflow import run_compliance_workflow
from app.api import routes
from app.models.schemas import AnnexIVRequest
from app.rag.corpus import load_regulation_chunks
from app.services import annex_iv
from app.services.gap_analysis import KeywordScorer
from app.services.persistence_service import persistence_service

PAYLOAD = AnnexIVRequest(company_name="Muster GmbH", system_name="CV-Filter", intended_purpose="Vorauswahl von Bewerbungen")


@pytest.fixture
def report_for(tmp_path):
    """Builds a report with the real workflow, so these tests break if the report format changes."""
    def build(text):
        path = tmp_path / "d1.txt"
        path.write_text(text, encoding="utf-8")
        documents = [{"document_id": "d1", "filename": path.name, "path": str(path)}]
        report = run_compliance_workflow(company_id="muster", documents=documents, scorer=KeywordScorer())["report"]
        return report.model_dump(mode="json")
    return build


def test_nine_points_and_every_cited_article_exists_in_the_corpus():
    sections = annex_iv.build_sections(PAYLOAD, None)
    assert [s["number"] for s in sections] == list(range(1, 10))
    known = {d.metadata["article"] for d in load_regulation_chunks(regulations=["AI Act"])}
    assert {a for s in sections for a in s["articles"]} <= known


def test_every_point_stays_open():
    assert all(annex_iv.OPEN in s["paragraphs"] for s in annex_iv.build_sections(PAYLOAD, None))


@pytest.mark.parametrize("text,expected", [
    ("Wir nutzen einen Chatbot im Kundendienst.", "keine menschliche Aufsicht"),
    ("Wir verkaufen Schrauben.", "kein KI-System erwähnt"),
    ("Für unsere KI-Systeme gilt menschliche Aufsicht: Ergebnisse werden geprüft und können übersteuert werden.", "passende Textstelle"),
])
def test_oversight_note_follows_the_gap_report(report_for, text, expected):
    assert expected in annex_iv._oversight_note(report_for(text))


def test_no_report_is_said_plainly():
    assert "noch keine Gap-Analyse" in annex_iv._oversight_note(None)


def test_route_uses_this_tenants_report_and_returns_a_readable_word_file(monkeypatch, report_for):
    seen = []

    async def latest(session, tenant_key):
        seen.append(tenant_key)
        return report_for("Wir nutzen einen Chatbot im Kundendienst.")

    monkeypatch.setattr(persistence_service, "latest_report", latest)
    payload = PAYLOAD.model_copy(update={"system_name": "Fil\x00ter"})  # control characters would break the file
    res = asyncio.run(routes.draft_annex_iv(payload, tenant_key="tenant-a", _=None, session=None))
    text = "\n".join(p.text for p in docx.Document(BytesIO(res.body)).paragraphs)
    assert seen == ["tenant-a"] and "System: Filter" in text and "keine menschliche Aufsicht" in text


def test_empty_fields_are_rejected():
    with pytest.raises(ValidationError):
        AnnexIVRequest(company_name="", system_name="x", intended_purpose="y")
