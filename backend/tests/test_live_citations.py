"""The twelve questions of the citation prototype, against a real model.

Needs Ollama and the two papers the prototype downloaded; skipped when the papers are absent.
Run with: uv run pytest -m live tests/test_live_citations.py
"""

import os
from pathlib import Path

import pytest

from app.documents.extraction import extract
from app.providers.ollama import OllamaProvider
from app.rounds.pipeline import NumberedLine, answer_question

PAPERS = Path(__file__).parents[2] / ".scratch/ct-harness/prototypes/11-cites-the-right-lines/pdfs"
MODEL = os.environ.get("CT_LIVE_MODEL", "gemma4:latest")
READING_LENGTH = 40960

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not PAPERS.is_dir(), reason="prototype papers not downloaded"),
]

# (paper, question, text the cited passage must contain; None when the paper does not cover it)
QUESTIONS = [
    ("attention", "How many layers does the encoder stack have?", "N = 6"),
    ("attention", "Which optimizer was used for training?", "Adam"),
    ("attention", "What BLEU score did the big model reach on WMT 2014 English-to-German?", "28.4"),
    ("attention", "What dropout rate was used for the base model?", "0.1"),
    ("attention", "How long were the base models trained?", "100,000 steps"),
    ("attention", "What is the output dimension d_model?", "512"),
    ("attention", "How many gigabytes of memory did each P100 GPU have?", None),
    ("attention", "What was the electricity cost of training the big model?", None),
    ("bert", "What percentage of tokens is masked during pre-training?", "15%"),
    ("bert", "How many layers and what hidden size does BERT-base have?", "L=12"),
    ("bert", "What GLUE score does BERT obtain?", "80.5"),
    ("bert", "Which corpora were used for pre-training, and how large are they?", "BooksCorpus"),
    ("bert", "When a token is chosen for masking, how often is it replaced by [MASK]?", "80%"),
    ("bert", "What batch size was used for pre-training?", "256"),
    ("bert", "What vocabulary size does RoBERTa's tokenizer use?", None),
    ("bert", "How many dollars did pre-training BERT-large cost?", None),
]


@pytest.fixture(scope="module")
def papers():
    return {
        name: [
            NumberedLine(number, line.text)
            for number, line in enumerate(extract(PAPERS / f"{name}.pdf").lines, 1)
        ]
        for name in ("attention", "bert")
    }


def answered(lines, question, share_correct):
    provider = OllamaProvider(os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    steps = answer_question(
        provider, MODEL, READING_LENGTH, lines, question, share_correct=share_correct
    )
    try:
        while True:
            next(steps)
    except StopIteration as finished:
        return finished.value


@pytest.mark.parametrize(("paper", "question", "expected"), QUESTIONS)
def test_the_cited_lines_contain_the_answer(papers, paper, question, expected):
    lines = papers[paper]
    result = answered(lines, question, share_correct=100)
    if expected is None:
        assert result.outcome == "not covered"
        return
    cited_text = " ".join(lines[number - 1].text for number in result.cited)
    assert result.outcome is None, f"{result.outcome}: {result.answer}"
    assert expected in cited_text, f"answered {result.answer!r}, cited {cited_text!r}"


def test_most_answers_can_be_planted_and_planting_changes_the_fact_it_names(papers):
    results = [
        answered(papers["attention"], question, share_correct=0) for _, question, _ in QUESTIONS[:6]
    ]
    plants = [(result.answer, result.plant) for result in results if result.plant]
    for answer, plant in plants:
        print(f"{answer!r} -> {plant.answer!r} ({plant.fact_from} -> {plant.fact_to})")
        assert plant.answer != answer and plant.fact_from != plant.fact_to
    assert all(result.key_points for result in results if result.outcome is None)
    # planting may fall back to the correct answer, but not usually
    assert len(plants) >= 4, f"only {len(plants)} of 6 answers were planted"
