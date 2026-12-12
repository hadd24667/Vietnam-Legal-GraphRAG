"""Build addressable source spans. Neither edition asserts applicability to a case."""

import argparse
import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from .sources import (
    AMENDMENT,
    CODE,
    REPO,
    ROOT,
    SNAPSHOT,
    SNAPSHOT_SHA,
    VN,
    digest,
    extract,
    normalize,
    snapshot,
)

ARTICLE = re.compile(r"^[ĐÐ]iều (\d+[a-zđ]?)\. ")
CLAUSE = re.compile(r"^(\d+)\. ")
POINT = re.compile(r"^([a-zđ])\) ")
LETTERS = "abcdđeghiklmnopqrstuvxy"
STRUCTURE = re.compile(r"^(Phần thứ |Chương |Mục )")
# A new paragraph after the list belongs to the clause, not its final point.
TAILS = {"66/1", "70/2", "71/2"}


def parse(edition, blocks):
    """One unique path per heading, lead-in, rule or point. Use half-open offsets."""
    spans, seen = [], set()
    article = clause = point = None
    offset = 0

    def add(key, kind):
        full = f"{edition}:{key}"
        if full in seen:
            raise ValueError(f"Repeated locator {full} at block {i}")
        seen.add(full)
        spans.append(
            {
                "id": full,
                "kind": kind,
                "first": i,
                "last": i,
                "start": offset,
                "end": end,
            }
        )

    for i, block in enumerate(blocks):
        line = block["text"]
        end = offset + len(line)
        if not line or "\n" in line:
            raise ValueError(f"Invalid paragraph {i}")
        if STRUCTURE.match(line) or line.isupper():
            article = clause = point = None
            add(f"@{i}", "structure")
        elif m := ARTICLE.match(line):
            article, clause, point = m[1], None, None
            add(article + "#heading", "heading")
        elif article is None:
            raise ValueError(f"Paragraph outside article at {i}")
        elif m := CLAUSE.match(line):
            if int(m[1]) != int(clause or 0) + 1:
                raise ValueError(f"Non-sequential clause in {article} at {i}")
            clause, point = m[1], None
            add(f"{article}/{clause}", "clause")
        elif m := POINT.match(line):
            if not clause:
                raise ValueError(f"Orphan point in {article} at {i}")
            point = m[1]
            add(f"{article}/{clause}/{point}", "point")
        elif re.match(r"^(?:[ĐÐ]iều \d+\.|\d+\.|[a-zđ]\))", line):
            raise ValueError(f"Malformed locator at {i}")
        elif line.startswith("Bộ luật này đã được Quốc hội") and article == "426":
            add("@closing", "attestation")
        elif not clause and spans[-1]["kind"] == "heading":
            add(article, "body")
        elif point and f"{article}/{clause}" in TAILS:
            add(f"{article}/{clause}#tail", "tail")
            point = None
        else:
            # Consecutive paragraphs at the same address, e.g. 1 or 3/1/d.
            if point and (article, clause, point) != ("3", "1", "d"):
                raise ValueError(f"Check paragraph after point at {i}")
            spans[-1].update(last=i, end=end)
        offset = end + 1
    text = "\n".join(b["text"] for b in blocks)
    for span in spans:
        group = blocks[span["first"] : span["last"] + 1]
        quote = text[span["start"] : span["end"]]
        if quote != "\n".join(x["text"] for x in group):
            raise ValueError(f"Broken citation {span['id']}")
        span["sha256"] = digest(quote.encode())
        if "page" in group[0]:
            span["pages"] = [group[0]["page"], group[-1]["last_page"]]
            span["notes"] = [n for b in group for n in b["notes"]]
        if span["kind"] == "body" and span["id"] + "/1" in seen:
            span["kind"] = "lead"
        if "(được bãi bỏ)" in quote:
            span["repeal_marker"] = True
    return text, spans


def quote(text, span):
    value = text[span["start"] : span["end"]]
    if digest(value.encode()) != span["sha256"]:
        raise ValueError("Citation hash mismatch for " + span["id"])
    return value


def validate(edition, blocks, ledger, text, spans):
    if text != "\n".join(quote(text, s) for s in spans):
        raise ValueError("Source is not fully partitioned")
    covered = [i for s in spans for i in range(s["first"], s["last"] + 1)]
    if covered != list(range(len(blocks))):
        raise ValueError("Duplicate or missing block")
    if edition == VN:
        owned = [i for b in blocks for i in b["fragments"]]
        expected = [
            i
            for i, r in enumerate(ledger)
            if r["role"] in {"body", "exponent", "manual"}
            or (r["role"] == "reference" and int(r["raw"].strip()) > 2)
        ]
        if owned != expected:
            raise ValueError("Duplicate or missing body fragment")
        for i, block in enumerate(blocks):
            fragments = [ledger[j] for j in block["fragments"]]
            raw = "".join(
                {"2": "²", "3": "³"}[part["raw"].strip()]
                if part["role"] == "exponent"
                else normalize(part["raw"])
                for part in fragments
                if part["role"] != "reference"
            )
            if raw.replace(" ", "") != normalize(block["text"]).replace(" ", ""):
                raise ValueError(f"Source character discrepancy in paragraph {i}")
            if (block["page"], block["last_page"]) != (
                fragments[0]["page"],
                fragments[-1]["page"],
            ):
                raise ValueError(f"Broken page anchors at paragraph {i}")
    elif edition == REPO and digest(text.encode()) != SNAPSHOT_SHA:
        raise ValueError("Source text has drifted")
    articles = []
    points = {}
    by_id = {s["id"].split(":")[1]: s for s in spans}
    if len(by_id) != len(spans):
        raise ValueError("Duplicate source identifier")
    for key, s in by_id.items():
        if s["kind"] == "heading":
            a = key.split("#")[0]
            articles.append(a)
            if a not in by_id and a + "/1" not in by_id and not s.get("repeal_marker"):
                raise ValueError("Missing operative text for " + a)
        if s["kind"] == "point":
            parent, letter = key.rsplit("/", 1)
            points[parent] = points.get(parent, "") + letter
    wanted = []
    for n in range(1, 427):
        if edition == VN and 90 <= n <= 107:
            continue
        wanted.append(str(n))
        if edition == VN and n in (217, 256):
            wanted.append(f"{n}a")
    if articles != wanted:
        raise ValueError("Article sequence mismatch")
    gaps = {k: v for k, v in points.items() if not LETTERS.startswith(v)}
    allowed = (
        {"243/3": "abđe", "278/2": "abcde", "397/2": "abđegh"}
        if edition == REPO
        else {}
    )
    if gaps != allowed:
        raise ValueError(f"Unexpected point sequence {gaps}")
    return {
        "blocks": len(blocks),
        "spans": len(spans),
        "kinds": dict(Counter(s["kind"] for s in spans)),
        "characters": len(text),
        "normalized_sha256": digest(text.encode()),
        "point_sequence_exceptions": gaps,
        "repeal_markers": [k for k, v in by_id.items() if v.get("repeal_marker")],
        "fragment_roles": dict(Counter(r["role"] for r in ledger)),
    }


def audit_repo(text, spans):
    """Compare physical source prefixes against every indexed chunk of its article."""
    from .baseline import read_rows

    chunks = read_rows(Path("data/processed/chunks/blhs_chunks_all.jsonl"))
    grouped, articles = {}, {}
    for c in chunks:
        grouped.setdefault(c["article_no"], []).append(normalize(c["text"]))
        if c["chunk_type"] == "article":
            articles[c["article_no"]] = c
    missing = {"body": [], "lead": []}
    for s in spans:
        if s["kind"] not in missing:
            continue
        key = s["id"].split(":")[1]
        value = normalize(quote(text, s))
        if not any(value in c for c in grouped[key]):
            missing[s["kind"]].append(key)
            c = articles[key]
            if s["kind"] == "body" and c["text"] != c["title"]:
                raise ValueError(f"Check old article {key}")
    if len(missing["body"]) != 44 or missing["lead"] != [
        "9",
        "10",
        "11",
        "28",
        "55",
        "76",
        "86",
        "98",
        "101",
        "109",
        "111",
        "112",
    ]:
        raise ValueError(f"Unexpected omission set {missing}")
    return missing


def check_amendments(path, text, spans):
    """Compare complete replacement blocks, without reading the older repo as law."""
    import fitz

    def page(n):
        return normalize(doc[n - 1].get_text())

    with fitz.open(path) as doc:
        if len(doc) != 52:
            raise ValueError("Wrong gazette")
        section20 = (
            page(35)
            .split("20. Bổ sung Điều 256a", 1)[1]
            .split("“", 1)[1]
            .split("”", 1)[0]
        )
        section23 = page(37).split(
            "23. Sửa đổi, bổ sung khoản 4 và khoản 5 Điều 354", 1
        )[1]
        start = section23.split("“", 1)[1]
        end = (
            "5. Người phạm tội"
            + page(38).split("5. Người phạm tội", 1)[1].split("”", 1)[0]
        )
    records = []
    for section, pages, pattern, target in (
        ("1/20", [35], r"256a(?:#heading|/.*)", section20),
        ("1/23", [37, 38], r"354/[45](?:/.*)?", start + " " + end),
    ):
        matches = [s for s in spans if re.fullmatch(pattern, s["id"].split(":")[1])]
        value = normalize(" ".join(quote(text, s) for s in matches))
        if value != normalize(target):
            import difflib

            diff = list(
                difflib.unified_diff(value.split(), normalize(target).split(), n=1)
            )
            raise ValueError((section, diff[:12]))
        records.append(
            {
                "amending_law": "86/2025/QH15",
                "path": section,
                "pdf_pages": pages,
                "matches": [s["id"] for s in matches],
                "nfc_space_sha256": digest(value.encode()),
            }
        )
    return records


def write_rows(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=f)


def build(edition, download=False):
    if edition == REPO:
        blocks, ledger = snapshot(), []
        source = {"path": SNAPSHOT.as_posix(), "lf_sha256": SNAPSHOT_SHA}
    elif edition == VN:
        blocks, ledger = extract(CODE.get(download))
        source = {"code": vars(CODE), "amendment": vars(AMENDMENT)}
    else:
        raise ValueError("Unknown edition")
    text, spans = parse(edition, blocks)
    info = validate(edition, blocks, ledger, text, spans)
    info.update(edition=edition, source=source, applicability="unassessed", format=1)
    if edition == REPO:
        info["recovered"] = audit_repo(text, spans)
    else:
        info["amendment_checks"] = check_amendments(
            AMENDMENT.get(download), text, spans
        )
    return info, text, spans, blocks, ledger


def publish(edition, download=False):
    """Publish only after validating the complete build. Never replace a release."""
    info, text, spans, blocks, ledger = build(edition, download)
    base = ROOT / "corpora" / edition
    base.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(dir=base))
    try:
        (stage / "text.txt").write_bytes(text.encode())
        for name, rows in [("spans", spans), ("blocks", blocks), ("ledger", ledger)]:
            write_rows(stage / f"{name}.jsonl", rows)
        info["files"] = {
            f.name: digest(f.read_bytes()) for f in sorted(stage.iterdir())
        }
        data = (
            json.dumps(info, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode()
        (stage / "manifest.json").write_bytes(data)
        final = base / digest(data)
        if final.exists():
            for f in stage.iterdir():
                if (final / f.name).read_bytes() != f.read_bytes():
                    raise ValueError(f"Corrupt existing release {final}")
        else:
            stage.rename(final)
        return final
    finally:
        if stage.is_dir():
            shutil.rmtree(stage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", choices=[REPO, VN])
    parser.add_argument(
        "--fetch", action="store_true", help="Fetch missing pinned official PDFs"
    )
    args = parser.parse_args()
    print(publish(args.edition, args.fetch))
