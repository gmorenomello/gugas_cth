# How page, paragraph and line are located in a PDF

Type: research
Status: resolved

## Question

Which PDF text-extraction library gives reliable page, paragraph and line positions for text PDFs, and how does each define a 'line' and a 'paragraph'? Cover multi-column layouts, headers/footers, and what happens with scanned PDFs (no text layer). Also: which in-browser PDF viewer can scroll to and highlight a given passage. Compare the realistic options and state what each can and cannot guarantee.

## Answer

Researched 2026-10-12 from primary sources. Full findings: [../research/02-pdf-positions.md](../research/02-pdf-positions.md)

- A PDF defines pages but not lines or paragraphs. Page is exact in every library; a line is a geometric reconstruction; a paragraph is a heuristic everywhere (PyMuPDF: blocks are "roughly paragraphs"; pdfminer.six: boxes do "not necessarily" mark a logical boundary).
- So no library can guarantee "paragraph 3, line 2" as a fact. The app can guarantee consistency: extract once at upload, store each line with page, paragraph number, line number and bounding box, and use that one stored extraction for the model, the citation and the highlight.
- Extractor: PyMuPDF (blocks, lines, chars with boxes, OCR hook) if AGPL is acceptable for the whole shipped app; otherwise pdfminer.six (MIT, documented line and paragraph rules, no OCR). pdfplumber has no paragraphs, pypdf has neither, PDF.js gives only text items with an end-of-line flag.
- Viewer: PDF.js (Apache 2.0). Highlight by drawing the stored boxes over the page, not by its text search, which finds strings rather than positions and can hit a repeated sentence in the wrong place.
- Multi-column order and header/footer detection are heuristic or absent in every candidate. They change paragraph numbers but not the highlight.
- Scanned PDFs yield no text in any extractor, and the Claude API states they are not citable. Refuse them at upload in version one; OCR text cannot meet "always exactly right".
- The Claude API's own PDF citations are page-level only; sending the stored units as custom content blocks returns block indices that map onto the stored positions.
- Open for the owner: what counts as a paragraph (headings, captions, footnotes, headers), whether lines are numbered within the paragraph or down the page, and the AGPL decision. Nothing was tested on real PDFs yet.
