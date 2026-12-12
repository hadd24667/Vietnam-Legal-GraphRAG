"""Two pinned official PDFs. The layout logic applies only to this consolidation."""

import hashlib
import os
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ROOT = Path("data/runtime/research")
SOURCE = ROOT / "sources"
REPO = "repo-04c48f0"
VN = "vbhn-135-2025"
SNAPSHOT = Path("data/processed/blhs_full_text.txt")
SNAPSHOT_SHA = "e4101c4c1b81f6bcf54c077851ee38ab251b2bee56ce18ee7f235194cb79af34"


@dataclass(frozen=True)
class Pdf:
    name: str
    url: str
    sha256: str

    def get(self, download=False):
        path = SOURCE / self.name
        if download and not path.exists():
            import requests

            result = requests.get(self.url, timeout=(10, 75))
            result.raise_for_status()
            if digest(result.content) != self.sha256:
                raise ValueError(
                    f"Unexpected response for {self.url}. Review the source."
                )
            SOURCE.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=SOURCE, delete=False) as f:
                f.write(result.content)
            os.replace(f.name, path)
        if not path.exists() or digest(path.read_bytes()) != self.sha256:
            raise ValueError(
                f"Missing or changed {path}. Check the pin or run with --fetch."
            )
        return path


CODE = Pdf(
    "135-vbhn-vpqh.pdf",
    "https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf",
    "ce7f1dc86e2f40c102f26e5d6980519d51842f864070a979939e182125400155",
)
AMENDMENT = Pdf(
    "86-2025-qh15.pdf",
    "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/6/45528/57612-1-2025955-95686-2025-qh15.pdf",
    "b0f74b7fabe056f2b16232a82b5f53bde9e7b43e9141ee8ea03ea88b806137e3",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def snapshot():
    # On Windows the same Git blob can have CRLF working-tree line endings.
    text = SNAPSHOT.read_text(encoding="utf-8")
    if digest(text.encode()) != SNAPSHOT_SHA:
        raise ValueError("The baseline text has changed")
    return [{"text": t, "line": i} for i, t in enumerate(text.split("\n"), 1)]


def fragments(page):
    for block in page.get_text("dict", flags=0)["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                if s["text"].strip():
                    yield {
                        "page": page.number + 1,
                        "raw": s["text"],
                        "bbox": [round(n, 2) for n in s["bbox"]],
                        "x": round(s["origin"][0]),
                        "y": round(s["origin"][1]),
                        "size": round(s["size"], 1),
                        "bold": "Bold" in s["font"],
                    }


def classify(item, previous):
    p, size, t = item["page"], item["size"], normalize(item["raw"])
    if p == 277:
        # The OCR on this signed scan cannot be used for quotation.
        return "scan"
    if p == 1 and item["y"] == 68:
        return "front"
    if p == 265 and size == 12 and t == "XXV":
        return "body"
    if size in (14, 14.5):
        return "body"
    if size == 13 and t == str(p):
        return "folio"
    if size == 9 and t.isdecimal():
        if t in {"2", "3"} and previous.rstrip().endswith("m"):
            return "exponent"
        return "reference"
    if size == 8 and t.isdecimal():
        return "note_number"
    if size == 12:
        return "note"
    raise ValueError(f"Unclassified fragment {item}")


# Read from the rendered page at the pinned digest. Only the two operative
# paragraphs are transcribed. The scan, certification and notes remain auditable.
FINAL_PAGE = (
    (
        "Bộ luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2018.",
        [80, 50, 482, 71],
    ),
    (
        (
            "Bộ luật Hình sự số 15/1999/QH10 và Luật số 37/2009/QH12 sửa đổi, bổ sung "
            "một số điều của Bộ luật Hình sự hết hiệu lực thi hành kể từ ngày Bộ luật này "
            "có hiệu lực thi hành."
        ),
        [78, 72, 534, 124],
    ),
)


def extract(path):
    """Return paragraph records plus a ledger of every nonempty PDF text span."""
    import fitz

    if digest(path.read_bytes()) != CODE.sha256 or fitz.VersionBind != "1.27.2.3":
        raise ValueError("Expected pinned source and PyMuPDF 1.27.2.3")
    ledger, lines, references, notes = [], [], [], []
    started = False
    with fitz.open(path) as doc:
        if len(doc) != 277:
            raise ValueError("Source page count changed")
        for page in doc:
            previous = ""
            for item in fragments(page):
                role = classify(item, previous)
                p, x, y = item["page"], item["x"], item["y"]
                t = normalize(item["raw"])
                previous = item["raw"]
                if role == "body" and t == "Phần thứ nhất":
                    started = True
                if role == "body" and not started:
                    role = "front"
                item["role"] = role
                idx = len(ledger)
                ledger.append(item)
                if role == "note_number":
                    notes.append(int(t))
                if role == "reference":
                    references.append(int(t))
                    if started:
                        if (
                            not lines
                            or lines[-1]["page"] != p
                            or abs(lines[-1]["y"] - y) > 7
                        ):
                            raise ValueError(f"Detached note reference {item}")
                        lines[-1]["notes"].append(int(t))
                        lines[-1]["fragments"].append(idx)
                if role == "exponent":
                    lines[-1]["text"] += {"2": "²", "3": "³"}[t]
                    lines[-1]["fragments"].append(idx)
                if role != "body":
                    continue
                if lines and p == lines[-1]["page"] and abs(y - lines[-1]["y"]) <= 1:
                    # PDF spans can break a line at a note, a font run or a unit.
                    prev = lines[-1]["text"]
                    join = "" if t[0] in ".,;:)]" or prev.endswith("(") else " "
                    if p == 92 and prev == "Điều 19" and t.startswith("4."):
                        join = ""
                    lines[-1]["text"] = prev + join + t
                    lines[-1]["fragments"].append(idx)
                else:
                    lines.append(
                        {
                            "page": p,
                            "x": x,
                            "y": y,
                            "notes": [],
                            "text": t,
                            "fragments": [idx],
                        }
                    )
    if references != list(range(1, 401)) or notes != references:
        raise ValueError("Unexpected footnote markers or definitions")
    paragraphs = []
    for line in lines:
        # Wrapped lines start at the left margin. Centered structural captions
        # are distinct paragraphs and must never become the preceding rule.
        if line["x"] == 85:
            rec = paragraphs[-1]
            rec["text"] += " " + line["text"]
            rec["fragments"].extend(line["fragments"])
            rec["notes"].extend(line["notes"])
            rec["last_page"] = line["page"]
        else:
            paragraphs.append(
                {
                    "page": line["page"],
                    "last_page": line["page"],
                    "text": line["text"],
                    "fragments": line["fragments"],
                    "notes": line["notes"],
                }
            )
    for i, (text, bbox) in enumerate(FINAL_PAGE):
        idx = len(ledger)
        ledger.append({"page": 277, "raw": text, "bbox": bbox, "role": "manual"})
        paragraphs.append(
            {
                "page": 277,
                "last_page": 277,
                "text": text,
                "fragments": [idx],
                "notes": [401] if i == 0 else [],
            }
        )
    return paragraphs, ledger
