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


def upload(client, *files):
    return client.post(
        "/api/sessions", files=[("files", (name, data, "application/pdf")) for name, data in files]
    )


TWO_PAGES = [
    pdfs.paragraphs(["Alpha one.", "Alpha two."], ["Alpha three."]),
    pdfs.paragraphs(["Beta."]),
]


def test_uploading_pdfs_starts_a_session_named_after_the_first_document(client, make):
    response = upload(client, make("Biology notes.pdf", TWO_PAGES), make("extra.pdf", TWO_PAGES))
    assert response.status_code == 201
    session = response.json()
    assert session["name"] == "Biology notes"
    assert [(d["name"], d["page_count"]) for d in session["documents"]] == [
        ("Biology notes.pdf", 2),
        ("extra.pdf", 2),
    ]
    assert session["refused"] == []


def test_a_session_and_the_session_list_can_be_read_back(client, make):
    created = upload(client, make("a.pdf", TWO_PAGES)).json()
    assert client.get(f"/api/sessions/{created['id']}").json()["documents"] == created["documents"]
    assert [s["name"] for s in client.get("/api/sessions").json()] == ["a"]


def test_lines_of_a_page_come_back_with_their_numbers_and_boxes(client, make):
    document = upload(client, make("a.pdf", TWO_PAGES)).json()["documents"][0]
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
    document = upload(client, (name, data)).json()["documents"][0]
    response = client.get(f"/api/documents/{document['id']}/file")
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == data


def test_an_unusable_pdf_is_refused_with_its_reason_and_the_others_are_kept(client, make):
    response = upload(
        client,
        make("good.pdf", TWO_PAGES),
        make("scan.pdf", [pdfs.picture_only]),
        make("locked.pdf", TWO_PAGES, password="pw"),
        ("broken.pdf", b"not a pdf"),
    )
    session = response.json()
    assert [d["name"] for d in session["documents"]] == ["good.pdf"]
    assert session["refused"] == [
        {"name": "scan.pdf", "reason": "scanned"},
        {"name": "locked.pdf", "reason": "password"},
        {"name": "broken.pdf", "reason": "damaged"},
    ]


def test_no_session_is_created_when_every_file_is_refused(client, make):
    response = upload(client, make("scan.pdf", [pdfs.picture_only]))
    assert response.status_code == 422
    assert response.json()["refused"] == [{"name": "scan.pdf", "reason": "scanned"}]
    assert client.get("/api/sessions").json() == []


def test_pages_that_cannot_be_cited_are_listed_on_the_document(client, make):
    pages = [TWO_PAGES[0], pdfs.picture_only]
    document = upload(client, make("mixed.pdf", pages)).json()["documents"][0]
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
