"""Turn a PDF's text layer into numbered lines with positions.

This runs once per document. Its output is the single source for what the model reads,
what a citation points at and what the viewer highlights.
"""

from dataclasses import dataclass
from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTTextBoxHorizontal, LTTextLine
from pdfminer.pdfdocument import PDFPasswordIncorrect


class UnreadablePdf(Exception):
    """reason is one of: scanned, password, damaged."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Box:
    """Position as fractions of the page as shown on screen, measured from its top-left corner."""

    left: float
    top: float
    width: float
    height: float


@dataclass(frozen=True)
class Line:
    page: int
    paragraph: int  # every text block counts, numbered from the top of each page
    line: int  # numbered down the page, not within the paragraph
    text: str
    box: Box


@dataclass(frozen=True)
class Extraction:
    page_count: int
    lines: list[Line]
    uncitable_pages: list[int]


def extract(path: Path) -> Extraction:
    try:
        # detect_vertical keeps sideways text (margin watermarks) in vertical boxes, which we
        # skip; without it each of its characters becomes a one-character line.
        pages = list(extract_pages(str(path), laparams=LAParams(detect_vertical=True)))
    except PDFPasswordIncorrect as error:
        raise UnreadablePdf("password") from error
    except Exception as error:  # pdfminer raises many unrelated types on broken files
        raise UnreadablePdf("damaged") from error

    lines: list[Line] = []
    uncitable: list[int] = []
    for page_number, page in enumerate(pages, 1):
        before = len(lines)
        line_number = 0
        boxes = [item for item in page if isinstance(item, LTTextBoxHorizontal)]
        for paragraph, box in enumerate(boxes, 1):
            for text, (x0, y0, x1, y1) in _visual_lines(box):
                line_number += 1
                position = Box(
                    left=x0 / page.width,
                    top=1 - y1 / page.height,
                    width=(x1 - x0) / page.width,
                    height=(y1 - y0) / page.height,
                )
                lines.append(Line(page_number, paragraph, line_number, text, position))
        if len(lines) == before:
            uncitable.append(page_number)

    if not lines:
        raise UnreadablePdf("damaged" if not pages else "scanned")
    return Extraction(page_count=len(pages), lines=lines, uncitable_pages=uncitable)


def _visual_lines(box: LTTextBoxHorizontal) -> list[tuple[str, tuple[float, float, float, float]]]:
    """The box's lines as a reader sees them, top to bottom.

    pdfminer starts a new line at a wide gap between words, so one printed line of justified
    text can arrive as two pieces side by side. Pieces that share a baseline are joined.
    """
    pieces = [
        (item.get_text().strip(), item.bbox)
        for item in box
        if isinstance(item, LTTextLine) and item.get_text().strip()
    ]
    rows: list[list[tuple[str, tuple[float, float, float, float]]]] = []
    for piece in sorted(pieces, key=lambda p: -p[1][3]):
        _, (_, y0, _, y1) = piece
        if rows:
            _, (_, row_y0, _, row_y1) = rows[-1][0]
            overlap = min(y1, row_y1) - max(y0, row_y0)
            if overlap > 0.5 * min(y1 - y0, row_y1 - row_y0):
                rows[-1].append(piece)
                continue
        rows.append([piece])
    joined = []
    for row in rows:
        row.sort(key=lambda p: p[1][0])
        boxes = [bbox for _, bbox in row]
        joined.append(
            (
                " ".join(text for text, _ in row),
                (
                    min(b[0] for b in boxes),
                    min(b[1] for b in boxes),
                    max(b[2] for b in boxes),
                    max(b[3] for b in boxes),
                ),
            )
        )
    return joined
