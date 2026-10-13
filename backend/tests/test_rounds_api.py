import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.base import ModelMissing, ProviderUnreachable, UnusableReply
from app.providers.fake import FakeProvider
from tests import pdfs

NOTES = [
    pdfs.paragraphs(["Cats sleep a lot.", "A cat sleeps sixteen hours."], ["Dogs sleep less."])
]
GOOD = {"answer": "Sixteen hours.", "lines": [2]}
SUPPORTED = {"supported": True}


@pytest.fixture
def app(tmp_path):
    """Returns start(replies) -> (client, session, provider)."""

    def start(replies, reading_length=8192, files=(("notes.pdf", NOTES),)):
        provider = FakeProvider(version="0.40.2", replies=replies)
        client = TestClient(
            create_app(
                provider, data_dir=tmp_path / "data", model="m", reading_length=reading_length
            )
        )
        uploads = [
            (
                "files",
                (name, pdfs.write_pdf(tmp_path / name, pages).read_bytes(), "application/pdf"),
            )
            for name, pages in files
        ]
        return client, client.post("/api/sessions", files=uploads).json(), provider

    return start


def ask(client, session, question="How long do cats sleep?", request_id="r1"):
    response = client.post(
        f"/api/sessions/{session['id']}/questions",
        json={"question": question, "request_id": request_id},
    )
    return [json.loads(line) for line in response.text.splitlines()]


def rounds(client, session):
    return client.get(f"/api/sessions/{session['id']}/rounds").json()


def test_asking_reports_progress_then_the_round_with_its_citation(app):
    client, session, _ = app([GOOD, SUPPORTED])
    *progress, last = ask(client, session)
    assert progress == [{"status": "finding"}, {"status": "checking"}]
    document = session["documents"][0]
    assert last["round"] == {
        "id": 1,
        "question": "How long do cats sleep?",
        "answer": "Sixteen hours.",
        "outcome": None,
        "citation": [
            {
                "document_id": document["id"],
                "document_name": "notes.pdf",
                "page": 1,
                "paragraph": 1,
                "line_from": 2,
                "line_to": 2,
                "text": "A cat sleeps sixteen hours.",
            }
        ],
    }
    assert rounds(client, session) == [last["round"]]


def test_cited_lines_are_grouped_into_passages_by_paragraph(app):
    client, session, _ = app([{"answer": "Both.", "lines": [1, 2, 3]}, SUPPORTED])
    citation = ask(client, session)[-1]["round"]["citation"]
    assert [(p["paragraph"], p["line_from"], p["line_to"]) for p in citation] == [
        (1, 1, 2),
        (2, 3, 3),
    ]
    assert citation[0]["text"] == "Cats sleep a lot. A cat sleeps sixteen hours."


def test_lines_are_numbered_across_all_the_documents_of_a_session(app):
    files = (("a.pdf", NOTES), ("b.pdf", [pdfs.paragraphs(["Fish do not blink."])]))
    client, session, provider = app([{"answer": "No.", "lines": [4]}, SUPPORTED], files=files)
    passage = ask(client, session, "Do fish blink?")[-1]["round"]["citation"][0]
    assert (passage["document_name"], passage["page"], passage["line_from"]) == ("b.pdf", 1, 1)
    assert "[4] Fish do not blink." in provider.calls[0]["messages"][-1]["content"]


def test_a_question_the_documents_do_not_cover_is_recorded_with_that_outcome(app):
    client, session, _ = app([{"answer": "NOT COVERED", "lines": []}])
    last = ask(client, session, "Who won the cup?")[-1]["round"]
    assert (last["outcome"], last["citation"], last["answer"]) == ("not covered", [], None)
    assert rounds(client, session)[0]["outcome"] == "not covered"


def test_an_answer_that_cannot_be_supported_is_recorded_as_unreliable(app):
    no = {"supported": False}
    client, session, _ = app([GOOD, no, GOOD, no])
    last = ask(client, session)[-1]["round"]
    assert (last["outcome"], last["answer"], last["citation"]) == ("unreliable", None, [])


@pytest.mark.parametrize(
    ("failure", "event"),
    [
        (ProviderUnreachable("down"), {"error": "unreachable"}),
        (ModelMissing("m"), {"error": "model_missing", "model": "m"}),
        (UnusableReply("x"), {"error": "unusable_reply"}),
    ],
)
def test_a_failed_call_is_reported_and_creates_no_round(app, failure, event):
    client, session, _ = app([failure, failure])
    assert ask(client, session)[-1] == event
    assert rounds(client, session) == []


def test_documents_too_long_for_the_reading_length_are_reported_with_both_numbers(app):
    client, session, provider = app([GOOD], reading_length=1010)
    last = ask(client, session)[-1]
    assert last["error"] == "too_long"
    assert last["reading_length"] == 1010 and last["needed"] > 1010
    assert provider.calls == [] and rounds(client, session) == []


def test_the_session_says_whether_its_documents_fit_the_reading_length(app):
    client, session, _ = app([])
    session = client.get(f"/api/sessions/{session['id']}").json()
    assert session["reading_length"] == 8192
    assert session["fits"] is True
    assert 1000 < session["tokens_needed"] < 1100


def test_a_question_cancelled_while_the_model_works_creates_no_round(app):
    def cancel_mid_call():
        client.post("/api/questions/r1/cancel")
        return GOOD

    client, session, _ = app([cancel_mid_call, SUPPORTED])
    assert ask(client, session, request_id="r1")[-1] == {"cancelled": True}
    assert rounds(client, session) == []


def test_an_empty_question_is_rejected(app):
    client, session, _ = app([])
    response = client.post(
        f"/api/sessions/{session['id']}/questions", json={"question": "  ", "request_id": "r"}
    )
    assert response.status_code == 422
