import pytest

from app.documents.extraction import UnreadablePdf, extract
from tests import pdfs


def texts(extraction, page=1):
    return [line.text for line in extraction.lines if line.page == page]


def test_lines_are_numbered_down_the_page_and_paragraphs_from_the_top(tmp_path):
    path = pdfs.write_pdf(
        tmp_path / "a.pdf",
        [pdfs.paragraphs(["First line.", "Second line."], ["Third line, new paragraph."])],
    )
    lines = extract(path).lines
    assert [(line.paragraph, line.line, line.text) for line in lines] == [
        (1, 1, "First line."),
        (1, 2, "Second line."),
        (2, 3, "Third line, new paragraph."),
    ]


def test_numbering_restarts_on_every_page(tmp_path):
    page = pdfs.paragraphs(["Only line."])
    extraction = extract(pdfs.write_pdf(tmp_path / "a.pdf", [page, page]))
    assert extraction.page_count == 2
    assert [(line.page, line.paragraph, line.line) for line in extraction.lines] == [
        (1, 1, 1),
        (2, 1, 1),
    ]


def test_two_columns_are_read_left_column_first(tmp_path):
    left = ["Left one.", "Left two.", "Left three."]
    right = ["Right one.", "Right two.", "Right three."]
    extraction = extract(pdfs.write_pdf(tmp_path / "a.pdf", [pdfs.two_columns(left, right)]))
    assert texts(extraction) == left + right


def test_a_sideways_margin_watermark_does_not_become_lines(tmp_path):
    body = pdfs.paragraphs(["Body line one.", "Body line two."])
    extraction = extract(pdfs.write_pdf(tmp_path / "a.pdf", [pdfs.with_margin_watermark(body)]))
    assert texts(extraction) == ["Body line one.", "Body line two."]


def test_boxes_are_fractions_of_the_page_measured_from_the_top_left(tmp_path):
    path = pdfs.write_pdf(tmp_path / "a.pdf", [pdfs.paragraphs(["Hello there."], x=72, top=720)])
    box = extract(path).lines[0].box
    assert box.left == pytest.approx(72 / pdfs.WIDTH, abs=0.005)
    # the baseline is 720pt up a 792pt page, so the line sits about 9% down from the top
    assert 0.07 < box.top < 0.10
    assert 0 < box.width < 0.2
    assert 0 < box.height < 0.03


def test_a_page_stored_sideways_gets_boxes_in_the_orientation_it_is_shown(tmp_path):
    path = pdfs.write_pdf(tmp_path / "a.pdf", [pdfs.rotated_landscape("Landscape heading text")])
    (line,) = extract(path).lines
    assert line.text == "Landscape heading text"
    assert line.box.width > line.box.height  # reads horizontally on screen
    assert 0 <= line.box.left <= 1 and 0 <= line.box.top <= 1


def test_pages_without_text_are_reported_as_uncitable(tmp_path):
    text = pdfs.paragraphs(["Readable."])
    extraction = extract(pdfs.write_pdf(tmp_path / "a.pdf", [text, pdfs.picture_only, text]))
    assert extraction.uncitable_pages == [2]


@pytest.mark.parametrize(
    ("make", "reason"),
    [
        (lambda p: pdfs.write_pdf(p, [pdfs.picture_only, pdfs.picture_only]), "scanned"),
        (lambda p: pdfs.write_pdf(p, [pdfs.paragraphs(["Secret."])], password="pw"), "password"),
        (lambda p: p.write_bytes(b"this is not a pdf at all") and p, "damaged"),
    ],
)
def test_unusable_pdfs_are_refused_with_their_reason(tmp_path, make, reason):
    with pytest.raises(UnreadablePdf) as error:
        extract(make(tmp_path / "a.pdf"))
    assert error.value.reason == reason


def test_a_line_with_a_wide_gap_in_it_is_still_one_line(tmp_path):
    # Justified text leaves gaps wide enough that pdfminer reports two lines side by side.
    def draw(canvas):
        canvas.drawString(72, 720, "A paragraph opens here and runs to the margin.")
        canvas.drawString(72, 706, "powerful.")
        gap_start = 72 + canvas.stringWidth("powerful.")
        canvas.drawString(gap_start + 20, 706, "It obtains new results.")
        canvas.drawString(72, 692, "The paragraph then carries on to its end.")

    lines = extract(pdfs.write_pdf(tmp_path / "a.pdf", [draw])).lines
    assert [(line.line, line.text) for line in lines] == [
        (1, "A paragraph opens here and runs to the margin."),
        (2, "powerful. It obtains new results."),
        (3, "The paragraph then carries on to its end."),
    ]
    assert lines[1].box.width > 0.3  # the box spans both pieces
