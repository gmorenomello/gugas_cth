"""The report prose from a real model. Run: uv run pytest -m live tests/test_live_report.py"""

import os

import pytest

from app.providers.ollama import OllamaProvider
from app.report import reading, write_prose
from tests.records import a_record, a_round, a_try

pytestmark = pytest.mark.live
MODEL = os.environ.get("CT_LIVE_MODEL", "gemma4:latest")
FAILED = a_try("They sleep a lot.", ["missing"], "Your answer is incomplete.")
RECORD = a_record(
    a_round(),
    a_round(),
    a_round("accepted", "wrong", planted=True, tries=[a_try()]),
    a_round("answer shown", "correct", planted=True, tries=[FAILED] * 3),
    a_round("skipped", "wrong"),
    a_round("accepted", "incomplete", tries=[FAILED, a_try()]),
    a_round("not covered", question="What do cats eat?"),
)


@pytest.mark.parametrize("prompt", ["", "Escreva em português, em tom formal."])
def test_a_real_model_writes_one_note_per_reading_item(prompt):
    provider = OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    prose = write_prose(provider, MODEL, 8192, RECORD, prompt)
    print(prose)
    assert len(prose["reading"]) == len(reading(RECORD["rounds"])) == 3
    assert all(note.strip() for note in prose["reading"])
    assert prose["strengths"] and prose["weaknesses"]
    assert "sixteen" not in " ".join(prose["reading"]).lower()  # a note must not give the answer
