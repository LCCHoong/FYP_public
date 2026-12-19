"""Privacy scrub for FYP captures.

For every data/xml/NAME.xml (+ data/xml/NAME.png if present):
  - replaces personal text in the view hierarchy with [REDACTED]
  - blurs the same on-screen regions in the screenshot (using the XML bounds)
  - writes cleaned copies to data/clean/ (originals are never changed)

Personal strings: put one per line in personal.txt at the repo root (your name,
street, etc.). The script refuses to run if that file is missing or empty.
Phone numbers, Malaysian addresses and emails are also caught by pattern.
Usage: python scrub/scrub.py            (scrubs everything in data/xml/)
       python scrub/scrub.py NAME ...   (scrubs only those captures)
"""
import os, re, sys, glob
import xml.etree.ElementTree as ET
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.join(ROOT, "data", "xml"), os.path.join(ROOT, "data", "clean")
PERSONAL = os.path.join(ROOT, "personal.txt")
STATES = r"Selangor|Kuala Lumpur|Johor|Penang|Pulau Pinang|Perak|Kedah|Kelantan|Terengganu|Pahang|Negeri Sembilan|Melaka|Malacca|Sabah|Sarawak|Perlis|Putrajaya|Labuan"
PATTERNS = [
    re.compile(r"(\(\s*\+?60\s*\)|\+?60)?[\s-]*0?1\d[\s-]*\d{3,4}[\s-]*\d{4}"),            # MY mobile
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),                                                # email
    re.compile(r"\b(Jalan|Jln|Lorong|Lrg|Persiaran|Taman|Tmn|Lebuh|Lebuhraya)\b", re.I),   # street words
    re.compile(r"\b\d{5}\b.*\b(" + STATES + r")\b|\b(" + STATES + r")\b.*\b\d{5}\b", re.I), # postcode + state
]

def load_personal():
    if not os.path.exists(PERSONAL):
        return []
    return [l.strip() for l in open(PERSONAL, encoding="utf-8") if l.strip()]

def is_personal(s, personal):
    if not s.strip():
        return False
    low = s.lower()
    if any(x.lower() in low for x in personal):
        return True
    return any(p.search(s) for p in PATTERNS)

def parse_bounds(b):
    x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", b))
    return x1, y1, x2, y2

def scrub(name, personal):
    xml_in = os.path.join(SRC, name + ".xml")
    png_in = os.path.join(SRC, name + ".png")
    tree = ET.parse(xml_in)
    boxes = []
    for node in tree.iter("node"):
        hit = False
        for attr in ("text", "content-desc", "hint"):
            v = node.get(attr, "")
            if is_personal(v, personal):
                node.set(attr, "[REDACTED]")
                hit = True
        if hit:
            boxes.append(parse_bounds(node.get("bounds", "[0,0][0,0]")))
    os.makedirs(OUT, exist_ok=True)
    tree.write(os.path.join(OUT, name + ".xml"), encoding="UTF-8", xml_declaration=True)
    if os.path.exists(png_in):
        im = Image.open(png_in).convert("RGB")
        for x1, y1, x2, y2 in boxes:
            pad = 8
            box = (max(0, x1 - pad), max(0, y1 - pad), min(im.width, x2 + pad), min(im.height, y2 + pad))
            if box[2] > box[0] and box[3] > box[1]:
                im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(25)), box)
        im.save(os.path.join(OUT, name + ".png"))
    print(f"{name}: {len(boxes)} personal field(s) redacted" + ("" if os.path.exists(png_in) else " (no screenshot found)"))

if __name__ == "__main__":
    personal = load_personal()
    if not personal:
        sys.exit(f"error: {PERSONAL} is missing or empty. Add your name, phone, address lines first.")
    names = sys.argv[1:] or sorted(os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(SRC, "*.xml")))
    for n in names:
        scrub(n, personal)
