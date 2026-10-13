from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.fake import FakeProvider


def connection(provider, tmp_path):
    return TestClient(create_app(provider, data_dir=tmp_path)).get("/api/connection").json()


def test_reachable_and_supported(tmp_path):
    assert connection(FakeProvider(version="0.40.2"), tmp_path) == {
        "reachable": True,
        "version": "0.40.2",
        "supported": True,
        "minimum_version": "0.40.2",
        "model": "gemma4:latest",
        "model_installed": False,
    }


def test_too_old_is_reported_with_both_versions(tmp_path):
    body = connection(FakeProvider(version="0.12.7"), tmp_path)
    assert body["reachable"] is True
    assert body["supported"] is False
    assert (body["version"], body["minimum_version"]) == ("0.12.7", "0.40.2")


def test_unreachable(tmp_path):
    assert connection(FakeProvider(version=None), tmp_path) == {
        "reachable": False,
        "version": None,
        "supported": False,
        "minimum_version": "0.40.2",
        "model": "gemma4:latest",
        "model_installed": False,
    }


def test_health(tmp_path):
    assert TestClient(create_app(FakeProvider(version="0.40.2"), data_dir=tmp_path)).get(
        "/api/health"
    ).json() == {"status": "ok"}
