from app.rounds.pipeline import NumberedLine
from app.search import Paragraph, batches, merged, paragraphs


def row(document_id, page, paragraph, text):
    return {"document_id": document_id, "page": page, "paragraph": paragraph, "text": text}


LONG = "A paragraph long enough to be searched on its own, well past a heading."


def test_lines_are_grouped_into_paragraphs_numbered_across_the_session():
    found = paragraphs(
        [row(1, 1, 1, LONG), row(1, 1, 1, LONG), row(1, 1, 2, LONG), row(2, 1, 1, LONG)]
    )
    assert [[line.number for line in p.lines] for p in found] == [[1, 2], [3], [4]]
    assert [p.document_id for p in found] == [1, 1, 2]


def test_a_heading_is_searched_with_the_paragraph_that_follows_it():
    found = paragraphs(
        [
            row(1, 1, 1, "3 Model"),
            row(1, 1, 2, "3.1 Encoder"),
            row(1, 1, 3, LONG),
            row(1, 2, 1, LONG),
        ]
    )
    assert [[line.number for line in p.lines] for p in found] == [[1, 2, 3], [4]]


def test_a_heading_never_joins_another_document_and_a_last_heading_stays():
    found = paragraphs(
        [row(1, 1, 1, LONG), row(1, 1, 2, "Notes"), row(2, 1, 1, LONG), row(2, 1, 2, "End")]
    )
    assert [[line.number for line in p.lines] for p in found] == [[1], [2], [3], [4]]


def test_a_paragraph_ranked_well_by_both_beats_one_ranked_first_by_one():
    assert merged([0, 1, 2], [1, 2, 0])[0] == 1
    assert sorted(merged([2, 0], [1])) == [0, 1, 2]


def para(document_id, number, words):
    return Paragraph(document_id, (NumberedLine(number, " ".join(["word"] * words)),))


# Each costs about (len("[n] ") + 5 * words) / 2.5 tokens: 10 words is about 21 tokens.
SIX = [para(1, n, 10) for n in range(1, 4)] + [para(2, n, 10) for n in range(4, 7)]


def numbers(lines):
    return [line.number for line in lines]


def test_the_best_paragraphs_go_with_their_neighbours_in_document_order():
    first, _ = batches(SIX, [4, 1], budget=130)
    assert numbers(first) == [1, 2, 3, 4, 5, 6]


def test_neighbours_come_from_the_same_document_only():
    first, _ = batches(SIX, [3], budget=1000)
    assert numbers(first) == [4, 5]  # paragraph 3, before it, belongs to the first document


def test_the_budget_is_never_exceeded_and_a_paragraph_goes_alone_if_its_neighbours_do_not_fit():
    big = [para(1, 1, 100), para(1, 2, 10), para(2, 3, 10)]
    first, _ = batches(big, [0, 2, 1], budget=60)
    assert numbers(first) == [2, 3]


def test_the_second_batch_holds_the_next_paragraphs_and_none_from_the_first():
    first, second = batches(SIX, [1, 4, 0, 2, 3, 5], budget=70)
    assert numbers(first) == [1, 2, 3]
    assert numbers(second) == [4, 5, 6]
