"""Hand-built session records, in the shape app.export.session_record returns."""

PASSAGE = {
    "document_id": 1,
    "document_name": "notes.pdf",
    "page": 1,
    "paragraph": 1,
    "line_from": 2,
    "line_to": 2,
    "text": "A cat sleeps sixteen hours.",
}


def a_try(text="Cats sleep sixteen hours a day.", labels=("covered",), feedback="Accepted."):
    return {
        "text": text,
        "labels": list(labels),
        "copied": False,
        "feedback": feedback,
        "submitted_at": "2026-10-14T10:02:00+00:00",
    }


def a_round(outcome="confirmed", verdict="correct", planted=False, tries=(), **changes):
    """A correct answer judged correct, unless told otherwise."""
    answered = outcome not in ("not covered", "not found", "unreliable")
    return {
        "id": 1,
        "question": "How long do cats sleep?",
        "correct_answer": "Sixteen hours." if answered else None,
        "served_answer": ("Six hours." if planted else "Sixteen hours.") if answered else None,
        "planted": planted,
        "plant_kind": "error" if planted else None,
        "fact_from": "sixteen" if planted else None,
        "fact_to": "six" if planted else None,
        "citation": [PASSAGE] if answered else [],
        "key_points": ["A cat sleeps sixteen hours."] if answered else [],
        "verdict": verdict if answered else None,
        "tries": list(tries),
        "outcome": outcome,
        "asked_at": "2026-10-14T10:00:00+00:00",
        "answered_at": "2026-10-14T10:00:30+00:00",
        "judged_at": "2026-10-14T10:01:00+00:00" if answered and verdict else None,
        "ended_at": None,
        "answer_retries": 0,
        "support_retries": 0,
        "plant_retries": 0,
        "model": "m",
        "reading_length": 8192,
        "mode": "full text",
        **changes,
    }


def a_record(*rounds):
    return {
        "session": {
            "id": 7,
            "name": "notes",
            "created_at": "2026-10-14 09:59:00",
            "closed_at": "2026-10-14T10:30:00+00:00",
            "share_correct": 60,
            "own_words_threshold": 50,
            "answer_prompt": "Answer in one or two sentences.",
            "app_version": "0.6.0",
            "documents": [{"name": "notes.pdf", "page_count": 1}],
        },
        "rounds": [{**each, "id": number} for number, each in enumerate(rounds, 1)],
    }
