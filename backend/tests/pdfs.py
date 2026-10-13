"""Small PDFs with known content, generated for tests."""

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

WIDTH, HEIGHT = letter


def write_pdf(path, pages, password=None):
    """pages: one function per page, each drawing on the canvas it is given."""
    canvas = Canvas(str(path), pagesize=letter, encrypt=password)
    for draw in pages:
        draw(canvas)
        canvas.showPage()
    canvas.save()
    return path


def paragraphs(*paragraphs, x=72, top=720, leading=14, gap=20):
    """Each paragraph is a list of lines. Paragraphs are separated by a visible gap."""

    def draw(canvas):
        y = top
        for lines in paragraphs:
            for text in lines:
                canvas.drawString(x, y, text)
                y -= leading
            y -= gap

    return draw


def two_columns(left, right):
    def draw(canvas):
        paragraphs(left, x=72)(canvas)
        paragraphs(right, x=330)(canvas)

    return draw


def with_margin_watermark(draw_body, text="arXiv:0000.00000v1 [cs.CL] 1 Jan 2020"):
    def draw(canvas):
        canvas.saveState()
        canvas.translate(30, 200)
        canvas.rotate(90)
        canvas.drawString(0, 0, text)
        canvas.restoreState()
        draw_body(canvas)

    return draw


def picture_only(canvas):
    canvas.rect(100, 300, 300, 300, fill=1)


def rotated_landscape(text):
    """A page stored sideways (/Rotate 90) whose text reads horizontally on screen."""

    def draw(canvas):
        canvas.setPageRotation(90)
        canvas.saveState()
        canvas.translate(200, 100)
        canvas.rotate(90)
        canvas.drawString(0, 0, text)
        canvas.restoreState()

    return draw
