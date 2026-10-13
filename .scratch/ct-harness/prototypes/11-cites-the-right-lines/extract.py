# PROTOTYPE - throwaway. Extract lines with page / paragraph / line-down-the-page, two ways.
import sys, json
def pdfminer_lines(path):
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextBoxHorizontal as LTTextBox, LTTextLine, LAParams
    out = []
    for pno, page in enumerate(extract_pages(path, laparams=LAParams(detect_vertical=True)), 1):
        ln = 0
        boxes = [b for b in page if isinstance(b, LTTextBox)]
        for para, box in enumerate(boxes, 1):
            for line in box:
                if isinstance(line, LTTextLine) and line.get_text().strip():
                    ln += 1
                    out.append(dict(page=pno, para=para, line=ln, text=line.get_text().strip(), box=[round(v, 1) for v in line.bbox]))
    return out
def pymupdf_lines(path):
    import pymupdf
    out = []
    for pno, page in enumerate(pymupdf.open(path), 1):
        ln = 0; para = 0
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0: continue
            para += 1
            for l in b["lines"]:
                t = "".join(s["text"] for s in l["spans"]).strip()
                if t:
                    ln += 1
                    out.append(dict(page=pno, para=para, line=ln, text=t, box=[round(v, 1) for v in l["bbox"]]))
    return out
if __name__ == "__main__":
    for name in sys.argv[1:]:
        for lib, fn in (("pdfminer", pdfminer_lines), ("pymupdf", pymupdf_lines)):
            lines = fn(f"pdfs/{name}.pdf")
            json.dump(lines, open(f"out_{name}_{lib}.json", "w"))
            pages = lines[-1]["page"]
            print(name, lib, "pages", pages, "lines", len(lines), "paras", sum(1 for i, l in enumerate(lines) if i == 0 or (l["page"], l["para"]) != (lines[i-1]["page"], lines[i-1]["para"])))
