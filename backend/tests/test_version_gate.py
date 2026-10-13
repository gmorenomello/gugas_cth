import pytest

from app.providers.base import meets_minimum


@pytest.mark.parametrize(
    ("version", "ok"),
    [
        ("0.40.2", True),
        ("0.40.3", True),
        ("1.0.0", True),
        ("0.41.0-rc1", True),
        ("0.40.1", False),
        ("0.12.7", False),
        ("", False),
        ("not a version", False),
    ],
)
def test_minimum_ollama_version(version, ok):
    assert meets_minimum(version) is ok
