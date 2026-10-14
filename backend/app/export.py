"""The one record of a session (spec section 10) and its export as a Hugging Face chat file
(spec section 11). The export, the report and the replay all read the same rows."""

import json

from app.rounds.verdict import feedback

NO_ANSWER = {
    "not covered": "Your documents do not answer this question.",
    "not found": "I could not find this in the parts of your documents I searched.",
    "unreliable": "I could not find this reliably in your documents.",
}
# The two buttons that end a paraphrase early, as the line the student would have typed.
WAY_OUT = {"skipped": "Show me the answer.", "disputed": "I think my answer was right."}
PASSAGE_FIELDS = (
    "document_id", "document_name", "page", "paragraph", "line_from", "line_to", "text",
)  # fmt: skip


def session_record(db, session_id: int) -> dict | None:
    """Everything stored about a session. Nothing is withheld: use round_view for a student
    who is still playing."""
    session = db.execute("SELECT * FROM session WHERE id = ?", (session_id,)).fetchone()
    if not session:
        return None
    documents = db.execute(
        "SELECT name, page_count FROM document WHERE session_id = ? ORDER BY id", (session_id,)
    ).fetchall()
    rounds = []
    for row in db.execute("SELECT * FROM round WHERE session_id = ? ORDER BY id", (session_id,)):
        citation = db.execute(
            "SELECT passage.*, document.name AS document_name FROM passage"
            " JOIN document ON document.id = passage.document_id"
            " WHERE round_id = ? ORDER BY position",
            (row["id"],),
        ).fetchall()
        tries = db.execute(
            "SELECT * FROM try WHERE round_id = ? ORDER BY number", (row["id"],)
        ).fetchall()
        rounds.append(
            {
                **{name: row[name] for name in row.keys() if name != "session_id"},
                "planted": bool(row["planted"]),
                "key_points": json.loads(row["key_points"]),
                "citation": [
                    {name: passage[name] for name in PASSAGE_FIELDS} for passage in citation
                ],
                "tries": [
                    {
                        "text": each["text"],
                        "labels": json.loads(each["labels"]),
                        "copied": bool(each["copied"]),
                        "feedback": each["feedback"],
                        "submitted_at": each["submitted_at"],
                    }
                    for each in tries
                ],
            }
        )
    return {
        "session": {
            **{name: session[name] for name in session.keys()},
            "documents": [dict(document) for document in documents],
        },
        "rounds": rounds,
    }


def where(passage: dict) -> str:
    """A passage's position, as it is written for a reader."""
    lines = (
        f"line {passage['line_from']}"
        if passage["line_from"] == passage["line_to"]
        else f"lines {passage['line_from']} to {passage['line_to']}"
    )
    document, page, paragraph = (passage[name] for name in ("document_name", "page", "paragraph"))
    return f"{document}, page {page}, paragraph {paragraph}, {lines}"


def _exchanges(round_: dict) -> list[tuple[str, str]]:
    """What the student said and what the system replied, in order. Always pairs, so the
    messages alternate whatever happened in the round."""
    if round_["served_answer"] is None:
        return [(round_["question"], NO_ANSWER[round_["outcome"]])]
    cited = "\n".join(f'Citation: {where(p)}: "{p["text"]}"' for p in round_["citation"])
    pairs = [(round_["question"], f"{round_['served_answer']}\n\n{cited}")]
    if not round_["verdict"]:
        return pairs
    pairs.append((f"Verdict: {round_['verdict']}", feedback(round_["planted"], round_["verdict"])))
    pairs += [(each["text"], each["feedback"]) for each in round_["tries"]]
    correct = f"Correct answer: {round_['correct_answer']}"
    if round_["outcome"] == "answer shown":
        said, replied = pairs[-1]
        pairs[-1] = (said, f"{replied}\n\n{correct}")
    if round_["outcome"] in WAY_OUT:
        pairs.append((WAY_OUT[round_["outcome"]], correct))
    return pairs


def export(record: dict) -> dict:
    """One conversation in the `messages` convention, with everything else beside it. Planted
    answers are in `messages` as they were served: filter on rounds[].planted before training."""
    messages, rounds = [], []
    for round_ in record["rounds"]:
        first = len(messages)
        for said, replied in _exchanges(round_):
            messages.append({"role": "user", "content": said})
            messages.append({"role": "assistant", "content": replied})
        rounds.append({**round_, "first_message": first, "last_message": len(messages) - 1})
    session = record["session"]
    return {
        "messages": messages,
        "rounds": rounds,
        "session_id": session["id"],
        **{
            name: session[name]
            for name in (
                "name", "created_at", "closed_at", "share_correct", "own_words_threshold",
                "answer_prompt", "app_version", "documents",
            )
        },
    }  # fmt: skip
