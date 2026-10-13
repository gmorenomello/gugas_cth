import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.fake import FakeProvider
from tests import pdfs


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(FakeProvider(version="0.40.2"), data_dir=tmp_path / "data"))


@pytest.fixture
def make(tmp_path):
    def make(name, pages, **kwargs):
        return name, pdfs.write_pdf(tmp_path / name, pages, **kwargs).read_bytes()

    return make


def upload_events(client, *files, **fields):
    """Starting a session streams one JSON object per line; the last one is how it ended."""
    response = client.post(
        "/api/sessions",
        files=[("files", (name, data, "application/pdf")) for name, data in files],
        data=fields,
    )
    return [json.loads(line) for line in response.text.splitlines()]


def upload(client, *files, **fields):
    return upload_events(client, *files, **fields)[-1]


TWO_PAGES = [
    pdfs.paragraphs(["Alpha one.", "Alpha two."], ["Alpha three."]),
    pdfs.paragraphs(["Beta."]),
]


def test_uploading_pdfs_starts_a_session_named_after_the_first_document(client, make):
    started = upload(client, make("Biology notes.pdf", TWO_PAGES), make("extra.pdf", TWO_PAGES))
    session = started["session"]
    assert session["name"] == "Biology notes"
    assert [(d["name"], d["page_count"]) for d in session["documents"]] == [
        ("Biology notes.pdf", 2),
        ("extra.pdf", 2),
    ]
    assert started["refused"] == []


def test_a_session_and_the_session_list_can_be_read_back(client, make):
    created = upload(client, make("a.pdf", TWO_PAGES))["session"]
    assert client.get(f"/api/sessions/{created['id']}").json()["documents"] == created["documents"]
    assert [s["name"] for s in client.get("/api/sessions").json()] == ["a"]


def test_lines_of_a_page_come_back_with_their_numbers_and_boxes(client, make):
    document = upload(client, make("a.pdf", TWO_PAGES))["session"]["documents"][0]
    lines = client.get(f"/api/documents/{document['id']}/lines", params={"page": 1}).json()
    assert [(line["paragraph"], line["line"], line["text"]) for line in lines] == [
        (1, 1, "Alpha one."),
        (1, 2, "Alpha two."),
        (2, 3, "Alpha three."),
    ]
    assert set(lines[0]["box"]) == {"left", "top", "width", "height"}
    page_two = client.get(f"/api/documents/{document['id']}/lines", params={"page": 2}).json()
    assert [line["text"] for line in page_two] == ["Beta."]


def test_the_original_file_is_served_for_the_viewer(client, make):
    name, data = make("a.pdf", TWO_PAGES)
    document = upload(client, (name, data))["session"]["documents"][0]
    response = client.get(f"/api/documents/{document['id']}/file")
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == data


def test_an_unusable_pdf_is_refused_with_its_reason_and_the_others_are_kept(client, make):
    started = upload(
        client,
        make("good.pdf", TWO_PAGES),
        make("scan.pdf", [pdfs.picture_only]),
        make("locked.pdf", TWO_PAGES, password="pw"),
        ("broken.pdf", b"not a pdf"),
    )
    assert [d["name"] for d in started["session"]["documents"]] == ["good.pdf"]
    assert started["refused"] == [
        {"name": "scan.pdf", "reason": "scanned"},
        {"name": "locked.pdf", "reason": "password"},
        {"name": "broken.pdf", "reason": "damaged"},
    ]


def test_no_session_is_created_when_every_file_is_refused(client, make):
    started = upload(client, make("scan.pdf", [pdfs.picture_only]))
    assert started == {"session": None, "refused": [{"name": "scan.pdf", "reason": "scanned"}]}
    assert client.get("/api/sessions").json() == []


def test_pages_that_cannot_be_cited_are_listed_on_the_document(client, make):
    pages = [TWO_PAGES[0], pdfs.picture_only]
    document = upload(client, make("mixed.pdf", pages))["session"]["documents"][0]
    assert document["uncitable_pages"] == [2]


def test_sessions_survive_a_restart(tmp_path, make):
    def start():
        return TestClient(create_app(FakeProvider(version="0.40.2"), data_dir=tmp_path / "data"))

    upload(start(), make("a.pdf", TWO_PAGES))
    assert [s["name"] for s in start().get("/api/sessions").json()] == ["a"]


def test_unknown_ids_are_not_found(client):
    assert client.get("/api/sessions/99").status_code == 404
    assert client.get("/api/documents/99/lines", params={"page": 1}).status_code == 404
    assert client.get("/api/documents/99/file").status_code == 404


def test_progress_is_reported_for_each_document_while_it_is_prepared(client, make):
    events = upload_events(client, make("a.pdf", TWO_PAGES), make("scan.pdf", [pdfs.picture_only]))
    assert events[:-1] == [
        {"document": "a.pdf", "status": "reading"},
        {"document": "a.pdf", "status": "ready"},
        {"document": "scan.pdf", "status": "reading"},
        {"document": "scan.pdf", "status": "refused", "reason": "scanned"},
    ]


def test_the_student_can_name_the_session(client, make):
    assert upload(client, make("a.pdf", TWO_PAGES), name=" Exam prep ")["session"]["name"] == (
        "Exam prep"
    )


def test_the_session_list_shows_documents_rounds_and_whether_it_is_closed(client, make):
    first = upload(client, make("a.pdf", TWO_PAGES), make("b.pdf", TWO_PAGES))["session"]
    upload(client, make("c.pdf", TWO_PAGES))
    client.post(f"/api/sessions/{first['id']}/close")
    newest, oldest = client.get("/api/sessions").json()
    assert (newest["documents"], newest["rounds"], newest["closed"]) == (["c.pdf"], 0, False)
    assert (oldest["documents"], oldest["rounds"], oldest["closed"]) == (
        ["a.pdf", "b.pdf"],
        0,
        True,
    )


def test_closing_is_final_and_shows_on_the_session(client, make):
    session = upload(client, make("a.pdf", TWO_PAGES))["session"]
    assert session["closed"] is False
    assert client.post(f"/api/sessions/{session['id']}/close").json()["closed"] is True
    assert client.get(f"/api/sessions/{session['id']}").json()["closed"] is True
    assert client.post("/api/sessions/99/close").status_code == 404


def test_deleting_a_session_removes_its_record_and_its_documents(client, make, tmp_path):
    session = upload(client, make("a.pdf", TWO_PAGES))["session"]
    kept = upload(client, make("b.pdf", TWO_PAGES))["session"]
    document = session["documents"][0]["id"]
    assert client.delete(f"/api/sessions/{session['id']}").status_code == 204
    assert client.get(f"/api/sessions/{session['id']}").status_code == 404
    assert client.get(f"/api/documents/{document}/file").status_code == 404
    assert client.get(f"/api/documents/{document}/lines", params={"page": 1}).status_code == 404
    assert [s["id"] for s in client.get("/api/sessions").json()] == [kept["id"]]
    assert client.get(f"/api/documents/{kept['documents'][0]['id']}/file").status_code == 200
    assert client.delete("/api/sessions/99").status_code == 404


def test_sessions_made_by_the_previous_version_still_open_after_an_upgrade(tmp_path):
    """The upgrade test: data written before this sprint's migration survives it."""
    from app.storage import MIGRATIONS

    data = tmp_path / "data"
    data.mkdir()
    db = sqlite3.connect(data / "ct_harness.sqlite")
    for migration in MIGRATIONS[:4]:  # the app as sprint 4 left it
        db.executescript(migration)
    db.executescript(
        """
        PRAGMA user_version = 4;
        INSERT INTO session (id, name) VALUES (1, 'old notes');
        INSERT INTO document VALUES (1, 1, 'old.pdf', 1, '[]');
        INSERT INTO line VALUES (1, 1, 1, 1, 'A cat sleeps.', 0, 0, 1, 1);
        INSERT INTO round (session_id, question, correct_answer, served_answer, model,
            reading_length, mode, answer_retries, support_retries, asked_at, answered_at)
            VALUES (1, 'q', 'a', 'a', 'm', 8192, 'full text', 0, 0, 't', 't');
        """
    )
    db.close()
    client = TestClient(create_app(FakeProvider(version="0.40.2"), data_dir=data))
    assert client.get("/api/sessions").json()[0]["name"] == "old notes"
    assert client.get("/api/sessions/1").json()["closed"] is False
    assert [r["question"] for r in client.get("/api/sessions/1/rounds").json()] == ["q"]
    # and it can still be closed, exported and reported on
    client.post("/api/sessions/1/close")
    assert json.loads(client.get("/api/sessions/1/export").text)["rounds"][0]["key_points"] == []
    assert client.get("/api/sessions/1/report").json()["numbers"]["session"]["abandoned"] == 1
