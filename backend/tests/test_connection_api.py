from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.fake import FakeProvider


def connection(provider):
    return TestClient(create_app(provider)).get("/api/connection").json()


def test_reachable_and_supported():
    assert connection(FakeProvider(version="0.40.2")) == {
        "reachable": True,
        "version": "0.40.2",
        "supported": True,
        "minimum_version": "0.40.2",
    }


def test_too_old_is_reported_with_both_versions():
    body = connection(FakeProvider(version="0.12.7"))
    assert body["reachable"] is True
    assert body["supported"] is False
    assert (body["version"], body["minimum_version"]) == ("0.12.7", "0.40.2")


def test_unreachable():
    assert connection(FakeProvider(version=None)) == {
        "reachable": False,
        "version": None,
        "supported": False,
        "minimum_version": "0.40.2",
    }


def test_health():
    assert TestClient(create_app(FakeProvider(version="0.40.2"))).get("/api/health").json() == {
        "status": "ok"
    }
