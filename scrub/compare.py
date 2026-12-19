import re, sys, html
from rapidocr_onnxruntime import RapidOCR

name = sys.argv[1]
xml = html.unescape(open(f"data/clean/{name}.xml", encoding="utf-8").read())
tree = [t for t in re.findall(r'(?:text|content-desc)="([^"]*)"', xml) if t.strip()]
result = RapidOCR()(f"data/clean/{name}.png")[0] or []
ocr = [r[1] for r in result]

norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
tree_all = norm(" ".join(tree))
ocr_all = norm(" ".join(ocr))

print("== OCR only (view hierarchy missed) ==")
for t in ocr:
    if norm(t) and norm(t) not in tree_all:
        print("  ", t)

print("== View hierarchy only (OCR missed) ==")
for t in tree:
    if norm(t) and norm(t) not in ocr_all:
        print("  ", t)
        