import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.base import DownloadFailed
from app.providers.fake import FakeProvider
from app.settings import off_machine, same_model, small

GEMMA = {"name": "gemma4:latest", "size": 9_600_000_000, "parameter_size": "8.0B",
         "context_length": 131072}  # fmt: skip
TINY = {"name": "tiny:2b", "size": 2_700_000_000, "parameter_size": "2.0B", "context_length": 8192}


def start(tmp_path, **provider):
    provider = FakeProvider(version="0.40.2", **provider)
    app = create_app(provider, data_dir=tmp_path / "data", model="gemma4", share_correct=60)
    return TestClient(app), provider


@pytest.fixture
def client(tmp_path):
    return start(tmp_path)[0]


def test_settings_start_at_their_defaults(client):
    settings = client.get("/api/settings").json()
    assert (settings["model"], settings["reading_length"]) == ("gemma4", 8192)
    assert (settings["share_correct"], settings["own_words_threshold"]) == (60, 50)
    assert settings["answer_prompt"] == settings["answer_prompt_default"] != ""
    assert "lines" in settings["answer_prompt_fixed"]  # the part the student cannot edit
    assert settings["off_machine"] is False


def test_a_changed_setting_is_kept_across_a_restart(tmp_path):
    client, _ = start(tmp_path)
    changed = client.put("/api/settings", json={"share_correct": 80, "model": "tiny:2b"})
    assert changed.json()["share_correct"] == 80
    again = start(tmp_path)[0].get("/api/settings").json()
    assert (again["share_correct"], again["model"], again["reading_length"]) == (
        80,
        "tiny:2b",
        8192,
    )


@pytest.mark.parametrize(
    "change",
    [
        {"share_correct": 101},
        {"share_correct": 62},  # steps of 5
        {"own_words_threshold": -1},
        {"reading_length": 100},
        {"model": ""},
        {"address": "not an address"},
        {"answer_prompt": "x" * 2001},
    ],
)
def test_a_setting_out_of_range_is_refused(client, change):
    assert client.put("/api/settings", json=change).status_code == 422
    assert client.get("/api/settings").json()["share_correct"] == 60


def test_an_emptied_prompt_means_the_default(client):
    default = client.get("/api/settings").json()["answer_prompt_default"]
    assert client.put("/api/settings", json={"answer_prompt": "Be brief."}).json()[
        "answer_prompt"
    ] == ("Be brief.")
    assert client.put("/api/settings", json={"answer_prompt": "  "}).json()["answer_prompt"] == (
        default
    )


def test_reset_restores_every_default_and_leaves_sessions_alone(client, tmp_path):
    from tests import pdfs

    pdf = pdfs.write_pdf(tmp_path / "a.pdf", [pdfs.paragraphs(["Alpha."])]).read_bytes()
    client.post("/api/sessions", files=[("files", ("a.pdf", pdf, "application/pdf"))])
    client.put("/api/settings", json={"share_correct": 5, "answer_prompt": "Be brief."})
    reset = client.post("/api/settings/reset").json()
    assert reset["share_correct"] == 60
    assert reset["answer_prompt"] == reset["answer_prompt_default"]
    assert len(client.get("/api/sessions").json()) == 1


def test_changing_the_address_reconnects_the_provider(tmp_path):
    client, provider = start(tmp_path)
    changed = client.put(
        "/api/settings", json={"address": "http://lab.example:11434", "api_key": "k"}
    ).json()
    assert provider.configured == ("http://lab.example:11434", "k")
    assert changed["off_machine"] is True  # the screen says the documents are sent there
    start(tmp_path)  # and a restart connects to the stored address
    assert provider.configured == ("http://lab.example:11434", "k")


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("http://localhost:11434", False),
        ("http://127.0.0.1:11434", False),
        ("http://host.docker.internal:11434", False),
        ("https://ollama.com", True),
        ("http://192.168.1.20:11434", True),
    ],
)
def test_an_address_off_this_machine_is_recognised(address, expected):
    assert off_machine(address) is expected


def test_a_model_name_without_a_tag_means_latest():
    assert same_model("gemma4", "gemma4:latest")
    assert not same_model("gemma4:8b", "gemma4:latest")


@pytest.mark.parametrize(
    ("size", "expected"),
    [("8.0B", False), ("2.0B", True), ("753M", True), ("27B", False), (None, False)],
)
def test_a_model_below_eight_billion_parameters_is_small(size, expected):
    assert small(size) is expected


def test_the_model_list_has_what_is_installed_and_what_the_app_suggests(tmp_path):
    client, _ = start(tmp_path, models=[GEMMA, TINY])
    models = client.get("/api/models").json()
    assert [(m["name"], m["small"]) for m in models["installed"]] == [
        ("gemma4:latest", False),
        ("tiny:2b", True),
    ]
    assert models["installed"][0]["context_length"] == 131072
    assert models["shipped"][0]["name"] == "gemma4:latest"
    assert "size" in models["shipped"][0]


def test_the_model_list_is_empty_when_ollama_cannot_be_reached(tmp_path):
    provider = FakeProvider(version=None)
    client = TestClient(create_app(provider, data_dir=tmp_path))
    assert client.get("/api/models").json()["installed"] == []


def test_the_connection_says_whether_the_chosen_model_is_installed(tmp_path):
    client, _ = start(tmp_path, models=[GEMMA])
    assert client.get("/api/connection").json()["model_installed"] is True
    client.put("/api/settings", json={"model": "other"})
    connection = client.get("/api/connection").json()
    assert (connection["model"], connection["model_installed"]) == ("other", False)


def pull(client, name):
    response = client.post("/api/models/pull", json={"name": name})
    return [json.loads(line) for line in response.text.splitlines()]


def test_a_download_reports_its_progress_and_installs_the_model(tmp_path):
    progress = [
        {"status": "pulling manifest"},
        {"status": "pulling 9ec9", "total": 200, "completed": 50},
        {"status": "pulling 9ec9", "total": 200, "completed": 200},
    ]
    client, _ = start(tmp_path, pulls=progress)
    assert pull(client, "tiny:2b") == [
        {"status": "pulling manifest", "percent": None},
        {"status": "pulling 9ec9", "percent": 25},
        {"status": "pulling 9ec9", "percent": 100},
        {"done": True},
    ]
    assert [m["name"] for m in client.get("/api/models").json()["installed"]] == ["tiny:2b"]


def test_a_failed_download_says_so_and_is_logged(tmp_path):
    client, _ = start(tmp_path, pulls=[{"status": "pulling manifest"}, DownloadFailed("no space")])
    assert pull(client, "tiny:2b")[-1] == {"error": "download_failed"}
    assert "no space" in client.get("/api/log").text
    assert client.get("/api/models").json()["installed"] == []
