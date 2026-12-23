"""Capture Shopee / Lazada screens for the FYP dataset.

You move around the app by hand. This script only looks at the screen.
It never taps, swipes, types, sends keys or opens apps.

Each capture saves three things:
  data/xml/{app}_{screentype}_{YYYYMMDD-HHMMSS}.png   lossless screenshot
  data/xml/{app}_{screentype}_{YYYYMMDD-HHMMSS}.xml   view hierarchy
  data/meta/captures.csv                              one row

Usage: python capture/capture.py           (capture loop)
       python capture/capture.py --check   (check saved files against the CSV)

Phone: a USB phone is used first, then a wireless one. Set FYP_PHONE to force one.
"""
import csv, io, os, re, subprocess, sys, threading, time
from collections import Counter
from datetime import datetime
import xml.etree.ElementTree as ET

import uiautomator2 as u2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "xml")
CSV_PATH = os.path.join(ROOT, "data", "meta", "captures.csv")
LAST_PHONE = os.path.join(RAW, ".phone")  # last wireless address, gitignored with data/xml/
COLUMNS = ["base_name", "app", "screen_type", "product", "suspected_patterns"]

sys.path.insert(0, os.path.join(ROOT, "scrub"))
from scrub import is_personal, load_personal  # noqa: E402

APPS = {"s": "shopee", "l": "lazada"}
PACKAGES = {"shopee": "com.shopee.my", "lazada": "com.lazada.android"}
SCREENS = {"p": "product", "s": "search", "c": "cart", "k": "checkout", "o": "popup"}
PATTERNS = {"u": "urgency", "h": "hidden costs", "p": "preselected", "c": "confirmshaming", "a": "ad"}
NAME_RE = re.compile(r"^(shopee|lazada)_(product|search|cart|checkout|popup)_\d{8}-\d{6}$")
SAME_SCREEN = 0.9   # below this overlap, the screen is reported as changed
TIME_LIMIT = 45     # seconds before one capture is given up


class CaptureError(Exception):
    pass


# ---------- phone (read only) ----------

def adb_devices():
    out = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=10).stdout
    return [l.split("\t")[0] for l in out.splitlines() if l.endswith("\tdevice")]


def find_phone():
    forced = os.environ.get("FYP_PHONE")
    online = adb_devices()
    if forced and forced in online:
        return forced
    if not forced and online:
        return sorted(online, key=lambda s: ":" in s)[0]  # USB first
    address = forced
    if not address and os.path.exists(LAST_PHONE):
        with open(LAST_PHONE) as f:
            address = f.read().strip()
    if address and ":" in address:
        try:
            subprocess.run(["adb", "disconnect", address], capture_output=True, timeout=10)
            subprocess.run(["adb", "connect", address], capture_output=True, timeout=10)
        except subprocess.TimeoutExpired:
            pass  # the message below is clearer and does not show the address
        if address in adb_devices():
            return address
    raise CaptureError("phone not found. Check Tailscale is on, or plug in USB.")


def connect():
    serial = find_phone()
    if ":" in serial:
        with open(LAST_PHONE, "w") as f:
            f.write(serial)
    return u2.connect(serial, timeout=15)


def with_limit(fn, seconds):
    """Run fn in a thread so a dead link cannot freeze the script."""
    box = {}

    def run():
        try:
            box["value"] = fn()
        except Exception as e:
            box["error"] = e
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    if t.is_alive():
        raise CaptureError(f"no answer from the phone after {seconds} s.")
    if "error" in box:
        raise box["error"]
    return box["value"]


def grab(phone):
    """XML, screenshot, XML again. The second XML shows if the screen moved."""
    t0 = time.monotonic()
    before = phone.dump_hierarchy()
    t1 = time.monotonic()
    png = subprocess.run(["adb", "-s", phone.serial, "exec-out", "screencap", "-p"],  # lossless
                         capture_output=True, timeout=30, check=True).stdout
    t2 = time.monotonic()
    after = phone.dump_hierarchy()
    return before, png, after, (t1 - t0, t2 - t1)


# ---------- checks ----------

def app_nodes(xml_text):
    root = ET.fromstring(xml_text.encode("utf-8"))
    return [n for n in root.iter("node") if n.get("package") != "com.android.systemui"]


def fingerprint(nodes):
    """Digits become 0, so a ticking countdown does not count as a change."""
    return Counter((n.get("class"), n.get("resource-id"), n.get("bounds"), n.get("checked"),
                    re.sub(r"\d", "0", n.get("text", ""))) for n in nodes)


def overlap(a, b):
    total = sum((a | b).values())
    return sum((a & b).values()) / total if total else 0.0


def check(app, before, png, after):
    """Return (image size, node count, list of warnings). Raise if it must not be saved."""
    nodes = app_nodes(before)
    if not any(n.get("package") == PACKAGES[app] for n in nodes):
        raise CaptureError(f"{app} is not on the screen, or the phone is locked. Nothing saved.")
    try:
        image = Image.open(io.BytesIO(png))
        image.load()
    except Exception:
        raise CaptureError("the screenshot is damaged. Nothing saved.")
    warnings = []
    same = overlap(fingerprint(nodes), fingerprint(app_nodes(after)))
    if same < SAME_SCREEN:
        warnings.append(f"the screen changed during the capture ({same:.0%} the same)")
    if all(lo == hi for lo, hi in image.convert("RGB").getextrema()):
        warnings.append("the screenshot is one flat colour")
    return image.size, len(nodes), warnings


# ---------- saving ----------

def read_rows():
    if not os.path.exists(CSV_PATH):
        return []
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        if reader.fieldnames is not None and reader.fieldnames != COLUMNS:
            raise CaptureError("captures.csv has the wrong columns. Fix it first.")
    return rows


def append_row(row):
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    read_rows()  # refuse to add to a file with the wrong columns
    with open(CSV_PATH, "a+b") as f:
        size = f.seek(0, os.SEEK_END)
        text = io.StringIO()
        writer = csv.writer(text, lineterminator="\n")
        if size == 0:
            writer.writerow(COLUMNS)
        else:
            f.seek(size - 1)
            if f.read(1) != b"\n":
                text.write("\n")
        writer.writerow(row)
        try:
            f.write(text.getvalue().encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.truncate(size)  # no half-written row
            raise


def save(app, screen, product, patterns, taken, xml_text, png):
    """Both files, then the row. If any part fails, everything from this capture is removed."""
    base = f"{app}_{screen}_{taken:%Y%m%d-%H%M%S}"
    made, temps = [], []
    try:
        for ext, data in ((".png", png), (".xml", xml_text.encode("utf-8"))):
            final = os.path.join(RAW, base + ext)
            temp = os.path.join(RAW, f".tmp-{base}{ext}")
            temps.append(temp)
            with open(temp, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.link(temp, final)  # fails if the name exists, so nothing is overwritten
            made.append(final)
        append_row([base, app, screen, product, patterns])
    except BaseException as e:
        for path in made:
            os.remove(path)
        if isinstance(e, FileExistsError):
            raise CaptureError(f"{base} already exists. Nothing saved, try again.")
        raise
    finally:
        for path in temps:
            if os.path.exists(path):
                os.remove(path)
    return base


def check_all():
    """Compare the files with the CSV. Prints names, sizes and counts only, never content."""
    rows = [r["base_name"] for r in read_rows()]
    files = {}
    for name in os.listdir(RAW):
        base, ext = os.path.splitext(name)
        if NAME_RE.match(base) and ext in (".png", ".xml"):
            files.setdefault(base, set()).add(ext)
    problems = [f"{b}: listed twice in the CSV" for b, n in Counter(rows).items() if n > 1]
    problems += [f"{b}: no CSV row" for b in sorted(set(files) - set(rows))]
    problems += [f"{n}: leftover temporary file" for n in os.listdir(RAW) if n.startswith(".tmp-")]
    good = []
    for base in dict.fromkeys(rows):
        missing = {".png", ".xml"} - files.get(base, set())
        if missing:
            problems.append(f"{base}: missing {' and '.join(sorted(missing))}")
            continue
        try:
            with Image.open(os.path.join(RAW, base + ".png")) as im:
                im.load()
                size = im.size
            nodes = sum(1 for _ in ET.parse(os.path.join(RAW, base + ".xml")).iter("node"))
            good.append(f"{base}: {size[0]}x{size[1]}, {nodes} nodes")
        except Exception as e:
            problems.append(f"{base}: cannot be read ({type(e).__name__})")
    return good, problems


# ---------- prompts ----------

def ask_key(label, options, last):
    menu = "  ".join(f"{k}={v}" for k, v in options.items())
    while True:
        answer = input(f"{label} ({menu})" + (f" [{last}]" if last else "") + ": ").strip().lower()
        if not answer and last:
            return last
        if answer in options:
            return options[answer]
        if answer in options.values():
            return answer
        print("  Use one of the keys shown.")


def ask_product(last, personal):
    while True:
        answer = input("Product name or ID, or search words" + (f" [{last}]" if last else "") + ": ")
        answer = " ".join(answer.split()) or last
        if not answer:
            print("  Needed. It groups the train/val/test split.")
        elif is_personal(answer, personal):
            print("  That looks like personal data. Use another name.")
        else:
            return answer


def ask_patterns(last):
    menu = "  ".join(f"{k}={v}" for k, v in PATTERNS.items())
    while True:
        answer = input(f"Patterns, e.g. ua ({menu}  n=none)" + (f" [{last}]" if last else "") + ": ")
        keys = re.sub(r"[\s,+]", "", answer.lower())
        if not keys and last:
            return last
        if keys == "n":
            return "none"
        if keys and set(keys) <= set(PATTERNS):
            return ", ".join(PATTERNS[k] for k in PATTERNS if k in keys)
        print("  Use the letters shown, or n for none.")


# ---------- main loop ----------

def main():
    os.makedirs(RAW, exist_ok=True)
    good, problems = check_all()
    if "--check" in sys.argv[1:]:
        print("\n".join(good))
        print(f"{len(good)} good capture(s), {len(problems)} problem(s)")
        print("\n".join(problems))
        return 1 if problems else 0
    personal = load_personal()
    if not personal:
        raise CaptureError("personal.txt is missing or empty, so product names cannot be checked.")

    print(f"{len(good)} capture(s) so far. Ctrl+C to stop.")
    if problems:
        print(f"{len(problems)} problem(s) in saved files. Run with --check to see them.")
    phone = None
    app = screen = product = patterns = ""
    while True:
        try:
            if phone is None:
                print("Connecting to the phone...")
                phone = with_limit(connect, TIME_LIMIT)
                print("Connected.")
        except Exception as e:
            print(f"  FAILED: {e}")
            input("Press Enter to try again: ")
            continue

        print()
        app = ask_key("App", APPS, app)
        screen = ask_key("Screen", SCREENS, screen)
        product = ask_product(product, personal)
        patterns = ask_patterns(patterns)
        if input("Hold still, then press Enter to capture (x = change details): ").strip().lower() == "x":
            continue
        try:
            taken = datetime.now()
            before, png, after, (t_xml, t_png) = with_limit(lambda: grab(phone), TIME_LIMIT)
            size, nodes, warnings = check(app, before, png, after)
            for w in warnings:
                print(f"  WARNING: {w}")
            if warnings and input("Keep it anyway? (y / Enter = no): ").strip().lower() != "y":
                print("  Not saved.")
                continue
            base = save(app, screen, product, patterns, taken, before, png)
            print(f"  SAVED {base}")
            print(f"  {size[0]}x{size[1]}, {nodes} nodes, XML {t_xml:.1f} s, screenshot {t_png:.1f} s")
        except CaptureError as e:
            print(f"  FAILED: {e}")
            if "no answer" in str(e):
                phone = None
        except OSError as e:
            print(f"  FAILED: {type(e).__name__}. Nothing saved.")
            phone = None
        except Exception as e:  # uiautomator2 and adb errors
            print(f"  FAILED: phone link problem ({type(e).__name__}). Nothing saved.")
            phone = None


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
    except CaptureError as e:
        sys.exit(f"error: {e}")
