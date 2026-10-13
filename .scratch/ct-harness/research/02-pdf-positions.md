# Research 02: locating page, paragraph and line in a PDF

Ticket: [../issues/02-pdf-positions.md](../issues/02-pdf-positions.md)
Researched 2026-10-12. Primary sources only (official docs, source files, licence files, PyPI metadata).

How to read this file:
- Every claim carries its source URL. Quoted text is as returned by the fetch tool, which reads the page through a summarising model, so check a quote against the URL before it is relied on in a decision record.
- **[unverified]** means I could not confirm the claim from a primary source in this session.
- **[inference]** means my conclusion from verified facts, not something a source states.
- No code was run. Nothing here was tested on real PDFs.

## 1. The fact that shapes everything

A PDF page holds positioned glyphs. It has pages, but no lines and no paragraphs.

- pdfminer.six docs: "a PDF file does not contain anything that resembles paragraphs, sentences or even words."
  https://pdfminersix.readthedocs.io/en/latest/topic/converting_pdf_to_text.html
- pypdf docs: "The text within a PDF document is absolutely positioned", and whether a paragraph keeps its line breaks is left as an open question for the caller.
  https://pypdf.readthedocs.io/en/stable/user/extract-text.html
- Tagged PDFs can carry a logical structure tree (paragraph elements, artifacts for headers and footers). PDF.js exposes it through `getStructTree()`, which resolves to "`null` when no structure tree is present for the current page."
  https://raw.githubusercontent.com/mozilla/pdf.js/master/src/display/api.js
  The ISO 32000 text itself (sections 14.7, 14.8) is **[unverified]**: the spec PDF was too large to fetch. Tagging is optional, so it cannot be the main route **[inference]**.

Consequences:
- **Page** is a hard fact. Every library reports it exactly.
- **Line** is a geometric reconstruction (glyphs sharing a baseline). It is stable for ordinary text and matches what the reader sees.
- **Paragraph** is a heuristic in every library. Two libraries can number the paragraphs of one page differently, and both can differ from a reader counting by eye.

So no library can guarantee "paragraph 3, line 2" as a fact about the PDF. What can be guaranteed is consistency: the app extracts once at upload, stores the result, and uses that one stored extraction for what the model sees, what the citation says, and what the UI highlights **[inference]**.

## 2. Extraction libraries

### PyMuPDF (Python binding of MuPDF)

- Licence: "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License". Version 1.28.2 at time of research.
  https://pypi.org/pypi/PyMuPDF/json
  "If you determine you cannot meet the requirements of the AGPL, please contact Artifex".
  https://pymupdf.readthedocs.io/en/latest/about.html
- Structure: page → blocks → lines → spans → chars, each with a `bbox`. "A (text) block consists of a list of line dictionaries." "A line consists of a list of span dictionaries." Character boxes come from `extractRAWDICT`.
  https://pymupdf.readthedocs.io/en/latest/textpage.html
- Paragraph definition: "A text page consists of blocks (= roughly paragraphs)." The word "roughly" is the vendor's own. How MuPDF forms a block is not documented on these pages **[unverified]**.
  https://pymupdf.readthedocs.io/en/latest/app1.html
- Line definition: a line dictionary with `bbox`, `wmode`, `dir`. The "words" output returns `(x0, y0, x1, y1, "word", block_no, line_no, word_no)`, so block and line numbers come ready-made.
  https://pymupdf.readthedocs.io/en/latest/app1.html
- Reading order: default output is "text in original order as specified by the creator of the document". `sort=True` will "sort the output by vertical, then horizontal coordinates."
  https://pymupdf.readthedocs.io/en/latest/app1.html , https://pymupdf.readthedocs.io/en/latest/page.html
- Multi-column: a vertical-then-horizontal sort interleaves side-by-side columns **[inference]**. The vendor ships a separate utility, `column_boxes`, that returns column rectangles. Stated limits: "Only supporting horizontal, left-to-right text", cannot handle overlapping text blocks, and image captions are treated as normal text.
  https://raw.githubusercontent.com/pymupdf/PyMuPDF-Utilities/master/text-extraction/multi_column.py
- Headers and footers: nothing in core. `get_text(clip=rect)` will "restrict the extraction to this rectangle", and `column_boxes` takes `footer_margin` ("the height of the bottom stripe to ignore on each page") and a `header_margin`. Both are fixed-margin cuts, not detection.
  https://pymupdf.readthedocs.io/en/latest/page.html
- PyMuPDF4LLM (same dual licence, depends on `pymupdf_layout`) claims header/footer detection, but "exclusion is not applicable to JSON output." Its accuracy is a vendor claim **[unverified]**.
  https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/index.html , https://pypi.org/pypi/pymupdf4llm/json
- Search: `search_for` returns "A list of Rect or Quad objects, each of which – normally! – surrounds one occurrence of needle." A match across two lines returns one rectangle per line. Hyphenation at line ends is resolved. Case is ignored for ASCII only. Contiguous repeats are merged.
  https://pymupdf.readthedocs.io/en/latest/page.html
- Scanned PDFs: OCR is "based on Tesseract-OCR which must be installed as a separate application." `get_textpage_ocr(flags=3, language='eng', dpi=72, full=False, tessdata=None)`. The docs do not confirm that OCR output keeps the same block/line/bbox hierarchy **[unverified]**.
  https://pymupdf.readthedocs.io/en/latest/recipes-ocr.html , https://pymupdf.readthedocs.io/en/latest/page.html
- Coordinate origin (top-left, unlike PDF user space) is **[unverified]** in this session.

### pdfminer.six (pure Python)

- Licence: MIT. https://raw.githubusercontent.com/pdfminer/pdfminer.six/master/LICENSE
- Structure: `LTPage` → `LTTextBox` → `LTTextLine` → `LTChar`, each with a bounding box. `LTTextBox` gets an `index` in reading order.
  https://raw.githubusercontent.com/pdfminer/pdfminer.six/master/pdfminer/layout.py
- Line definition (explicit and tunable): two characters are on one line if they overlap vertically by more than `line_overlap` (default 0.5, relative to the smaller height) and are closer than `char_margin` (default 2.0, relative to the wider character).
  https://pdfminersix.readthedocs.io/en/latest/reference/composable.html , https://pdfminersix.readthedocs.io/en/latest/topic/converting_pdf_to_text.html
- Paragraph definition: `line_margin` (default 0.5): "If two lines are are close together they are considered to be part of the same paragraph." In source, a neighbouring line must sit within `line_margin × height`, have a similar height, and be left-, right- or centre-aligned with the line.
  The class itself warns: "this box is created by geometric analysis and does not necessarily represents a logical boundary of the text."
  https://raw.githubusercontent.com/pdfminer/pdfminer.six/master/pdfminer/layout.py
- Reading order and columns: `boxes_flow` (default 0.5, range -1.0 to +1.0) "Specifies how much a horizontal and vertical position of a text matters when determining the order of text boxes." No dedicated column detector. A narrow gutter (under `char_margin`) can merge lines across columns **[inference]**.
- Headers and footers: no detection. They come out as ordinary text boxes **[inference]** from the absence of any such feature in the layout docs.
- Scanned PDFs: no OCR. No text objects are produced **[inference]**.
- Speed against PyMuPDF: **[unverified]**.

### pdfplumber (Python, on pdfminer.six)

- Licence: MIT. https://raw.githubusercontent.com/jsvine/pdfplumber/stable/LICENSE.txt
- "Built on `pdfminer.six`." "Works best on machine-generated, rather than scanned, PDFs."
  https://raw.githubusercontent.com/jsvine/pdfplumber/stable/README.md
- Structure: per-character objects with `page_number`, `x0`, `top`, `bottom`, `doctop`. Words through `extract_words(x_tolerance=3, y_tolerance=3, …)`.
- Line definition: characters whose vertical position differs by no more than `y_tolerance` (default 3). `extract_text_lines` is labelled "*Experimental feature*".
- Paragraph definition: none. The README does not mention paragraphs or columns.
- Headers and footers: no detection. `crop(bbox)` and `within_bbox(bbox)` let the caller cut fixed margins.
- Passing pdfminer `laparams` through pdfplumber to get its text boxes: **[unverified]** in this session.
- Scanned PDFs: no OCR.

### pypdf (pure Python)

- Licence: BSD 3-clause. https://raw.githubusercontent.com/py-pdf/pypdf/main/LICENSE
- No line or paragraph objects. `extract_text()` returns a string. A `visitor_text` callback receives text fragments ("can be up to a full line") with the transformation matrices, and the docs warn positions "may be difficult to determine".
- Headers and footers: the docs' own example drops them with a fixed cut (`y > 720`, `y < 50`).
- Scanned PDFs: "pypdf is **not** OCR software".
  All: https://pypdf.readthedocs.io/en/stable/user/extract-text.html
- Verdict: not suited to this job.

### PDF.js as an extractor (JavaScript)

- Licence: Apache 2.0. https://raw.githubusercontent.com/mozilla/pdf.js/master/LICENSE
- Structure: `getTextContent()` returns a flat list of `TextItem`: `str`, `dir`, `transform`, `width`, `height`, `fontName`, and `hasEOL` ("Indicating if the text content is followed by a line-break"). Whitespace is normalised to plain spaces.
  https://raw.githubusercontent.com/mozilla/pdf.js/master/src/display/api.js
- Line definition: implied only, by `hasEOL` and the item's transform. No line object.
- Paragraph definition: none. In the part of `evaluator.js` I could read, items are emitted in content-stream order with no sorting, paragraph grouping or column detection. The first half of that file was not read, so this is **partly [unverified]**.
  https://raw.githubusercontent.com/mozilla/pdf.js/master/src/core/evaluator.js
- Scanned PDFs: no OCR. An empty item list **[inference]**.
- Running it server-side in Node: **[unverified]** in this session.

### Others checked

- **MuPDF.js** (MuPDF compiled to WebAssembly): same engine and structured text as PyMuPDF (blocks, lines, characters; search returns quads), for Node and browsers. Licence is AGPL v3 or commercial, covering wrapper and binary. This is the JavaScript-stack equivalent of PyMuPDF, with the same licence question.
  https://raw.githubusercontent.com/ArtifexSoftware/mupdf.js/master/README.md
- **pypdfium2** (PDFium binding): Apache-2.0 or BSD-3-Clause. Text by character range or rectangle, plus search. The README shows no line or paragraph structure, so the app would have to build both itself.
  https://raw.githubusercontent.com/pypdfium2-team/pypdfium2/main/README.md
- **Poppler `pdftotext -bbox-layout`**: gives blocks, lines and words with boxes, GPL. **[unverified]**, from memory only.

## 3. Scanned PDFs (no text layer)

- Every extractor above returns nothing for an image-only page; none does OCR on its own except PyMuPDF, which delegates to Tesseract.
- The Claude API has the same limit: "PDFs that are scans of documents and do not contain extractable text are not citable."
  https://platform.claude.com/docs/en/build-with-claude/citations
- OCR route: Tesseract (Apache 2.0) outputs hOCR, ALTO, TSV and PDF, which carry word and line boxes. https://raw.githubusercontent.com/tesseract-ocr/tesseract/main/README.md
  OCRmyPDF (MPL-2.0) "adds an OCR text layer to scanned PDF files", after which any extractor above works. https://raw.githubusercontent.com/ocrmypdf/OCRmyPDF/main/README.md
- What OCR cannot guarantee, in OCRmyPDF's own words: "It may detect gibberish and report it as OCR output", and Tesseract "might fail to recognize two columns in a document and attempt to join text across columns." OCRmyPDF's docs also note Ghostscript, a dependency, "is licensed under AGPLv3."
  https://ocrmypdf.readthedocs.io/en/latest/introduction.html
- So with OCR the position of a highlight is still right, but the text the model read may not be what the page says. That breaks "the citation is always exactly right" at the text level **[inference]**.

## 4. In-browser viewer: scrolling to and highlighting a passage

PDF.js is the realistic choice: Apache 2.0, renders pages to canvas and lays a text layer over them. Each `TextItem` becomes one `<span>`; a `<br>` follows when `hasEOL` is set; rendering stops after 100,000 text divs per page.
https://raw.githubusercontent.com/mozilla/pdf.js/master/src/display/text_layer.js

Two ways to highlight, with very different guarantees.

**A. By text search (built into the PDF.js viewer).**
- A `find` event (query string or array, `caseSensitive`, `entireWord`, `highlightAll`, `findPrevious`, `matchDiacritics`) searches normalised page text, wraps matches in `highlight` spans (`begin` / `middle` / `end` across items, `selected` for the current one) and calls `element.scrollIntoView` on the selected match.
  https://raw.githubusercontent.com/mozilla/pdf.js/master/web/pdf_find_controller.js , https://raw.githubusercontent.com/mozilla/pdf.js/master/web/text_highlighter.js
- URL form: `#search=…&phrase=true`, alongside `#page=N`, `zoom`, `nameddest`, `pagemode`.
  https://raw.githubusercontent.com/mozilla/pdf.js/master/web/pdf_link_service.js , https://github.com/mozilla/pdf.js/wiki/Viewer-options
- Cannot guarantee: it locates a string, not a position. A sentence that occurs twice matches twice. The query must survive PDF.js's own normalisation (line-end hyphens removed, newlines to spaces, NFD, diacritics stripped), which differs from any backend extractor's text, so a passage extracted by PyMuPDF or pdfminer may fail to match or match elsewhere **[inference]**.

**B. By coordinates (recommended).**
- The backend already stores a bounding box per line. `PageViewport.convertToViewportPoint(x, y)` "Converts PDF point to the viewport coordinates", so the app can draw rectangles over the page and scroll to them. `convertToViewportRectangle` was not found in current master, so plan on the point version.
  https://raw.githubusercontent.com/mozilla/pdf.js/master/src/display/page_viewport.js
- Guarantee: the highlight is the stored box of the cited lines, independent of how PDF.js extracts text **[inference]**.
- Cost: a small overlay layer to write, and one coordinate conversion. PDF user space has a bottom-left origin while pdfplumber (verified) and PyMuPDF (**[unverified]**) report top-left, so the conversion needs a test on a real PDF, including a rotated page.

Other viewer: MuPDF.js can render and return search quads in the browser, under AGPL. Wrappers such as react-pdf were not researched **[unverified]**.

## 5. Related finding: the Claude API's own PDF citations are page-level

- For a PDF document block the API returns `page_location` with `start_page_number` / `end_page_number` (1-indexed, end exclusive). Page only, no paragraph or line.
- For a custom content document, "Your provided content blocks are used as-is and no further chunking is done", and the citation is a `content_block_location` with a 0-indexed block range.
- "citations are guaranteed to contain valid pointers to the provided documents."
  https://platform.claude.com/docs/en/build-with-claude/citations

So if the app sends its own extracted lines or paragraphs as content blocks, the returned block index maps straight onto the stored page, paragraph, line and box. That makes the pointer valid by construction. Whether the cited block actually supports the answer is still the model's judgement, which is a separate question for the model ticket **[inference]**.

## 6. Comparison

| | Licence | Line | Paragraph | Boxes | Columns | Headers/footers | Scans |
|---|---|---|---|---|---|---|---|
| PyMuPDF | AGPL-3.0 or commercial | Line object, numbered | Block, "roughly paragraphs" | Block, line, span, char | Creator order; separate column utility | Fixed-margin clip only in core | Tesseract hook |
| MuPDF.js | AGPL-3.0 or commercial | Same engine | Same engine | Same | Same engine [unverified detail] | Not researched | Not researched |
| pdfminer.six | MIT | Documented geometric rule | Text box, documented rule, "not necessarily a logical boundary" | Box, line, char | `boxes_flow` ordering, no detector | None | None |
| pdfplumber | MIT | `y_tolerance` clustering; line API experimental | None | Char, word, line | None | `crop` by hand | None |
| pypdf | BSD-3 | None | None | Fragments via callback | None | Manual y cut | None |
| PDF.js | Apache-2.0 | `hasEOL` flag only | None | Per text item | None seen | None | None |
| pypdfium2 | Apache-2.0 / BSD-3 | None | None | Char ranges, rects | None | None | None |

## 7. Recommendation

1. **Extract once at upload, store, and treat the stored structure as the definition of "paragraph" and "line".** Each stored line keeps document, page, paragraph number, line number, text and bounding box. This is the only way the citation can be exactly right, because the PDF itself does not define either unit.
2. **Viewer: PDF.js, highlighting by stored coordinates, not by text search.** Apache 2.0, stack-neutral (it runs in the browser whatever the backend is).
3. **Extractor: PyMuPDF if the owner accepts AGPL for the whole app, otherwise pdfminer.six.**
   - PyMuPDF gives the full block/line/char hierarchy with numbering, dehyphenating search and an OCR hook in one dependency. It implies a Python backend (or MuPDF.js for a JavaScript one, same licence).
   - pdfminer.six is MIT, pure Python, and the only candidate that documents its line and paragraph rules precisely. It needs more assembly and has no OCR.
   - An all-JavaScript permissive route means PDF.js for extraction too, and writing line and paragraph grouping by hand. That is the most custom code of the three.
4. **Scanned PDFs: detect pages with no extractable text at upload and refuse them with a clear message in version one.** OCR can be added later, but OCR text cannot meet the "always exactly right" bar.
5. **Send the model the stored units as custom content blocks** so citations come back as block indices (section 5). Final say belongs to the model ticket.

### Caveats

- **Paragraph numbers are the app's labels, not facts.** Headings, captions, footnotes, list items, a paragraph split across a column or page break, and running headers all change the count. A student counting by eye may get a different number. The highlight is what makes the citation checkable; the numbers are secondary. The owner should decide what counts (for example: is a heading paragraph 1? are lines numbered within the paragraph or down the page? are headers and footers numbered?).
- **Headers and footers: no candidate detects them reliably through its core API.** Options are a fixed margin cut, or repeated-text detection across pages written by us. Either can misfire, so keep them in the stored extraction and mark them, rather than deleting them.
- **Multi-column order is heuristic everywhere.** A wrong order does not make a citation wrong (the box is still right), but it can split or merge paragraphs and it changes the numbers.
- **AGPL is a product decision, not a technical one.** The app is shipped to students as a container, which is distribution. Read the licence or ask Artifex before choosing PyMuPDF; this file is not legal advice.
- **Nothing here was tested.** Before committing, run the two extractor candidates on five or six of the real course PDFs (one two-column, one with footnotes, one scanned) and look at the blocks. That test decides more than this document can.
