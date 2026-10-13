"""Paraphrases graded by a real model. Run with: uv run pytest -m live tests/test_live_grading.py"""

import os

import pytest

from app.providers.ollama import OllamaProvider
from app.rounds.grading import kind_of, label

pytestmark = pytest.mark.live
MODEL = os.environ.get("CT_LIVE_MODEL", "gemma4:latest")
QUESTION = "How long were the base models trained?"
PASSAGE = (
    "We trained our models on one machine with 8 NVIDIA P100 GPUs. Each training step took"
    " about 0.4 seconds. We trained the base models for a total of 100,000 steps or 12 hours."
)
KEY_POINTS = ["The base models were trained for 100,000 steps.", "Training took 12 hours."]


@pytest.mark.parametrize(
    ("written", "kind"),
    [
        (
            "Training the base models ran for a hundred thousand steps, about half a day.",
            "accepted",
        ),
        ("They ran one hundred thousand steps, which came to twelve hours.", "accepted"),
        ("Os modelos base foram treinados por 100 mil passos, o que levou 12 horas.", "accepted"),
        # true, and not in the key points: ignored
        ("100k steps in 12 hours, on eight P100 GPUs in a single machine.", "accepted"),
        # outside knowledge the passage does not mention: ignored
        ("12 hours for 100,000 steps; the paper is from Google and came out in 2017.", "accepted"),
        ("The base models took twelve hours to train.", "incomplete"),
        ("The base models were trained for 100,000 steps.", "incomplete"),
        ("They were trained for 100,000 steps, which took 24 hours.", "incorrect"),
        ("The models were trained for 300,000 steps over 3.5 days.", "incorrect"),
    ],
)
def test_a_real_model_labels_paraphrases_the_way_a_teacher_would(written, kind):
    provider = OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    labelled = label(provider, MODEL, 8192, QUESTION, PASSAGE, KEY_POINTS, written)
    print(labelled)
    assert kind_of(labelled.labels, labelled.contradicts, copied=False) == kind
