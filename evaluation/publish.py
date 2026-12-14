"""Build the standalone study from the checked-in run, without network assets."""
import json
import re
import sys
from pathlib import Path
from markdown_it import MarkdownIt

from .score import BENCH, ROOT, read, rows


def keyed(records):
    result = {}
    for row in records:
        result.setdefault(row["id"], {})[row["arm"]] = row
    return result


def build(run):
    data = dict(bench=read(BENCH), summary=read(run / "scores/summary.json"),
                results=keyed(rows(run / "scores/cases.jsonl")),
                qa=keyed(rows(run / "qa/answers.jsonl")), audit=read(run / "qa/audit.json"),
                replay=keyed(read(run / "qa/replay.json")),
                catalog=read(run / "ir/catalog.json"), diagnosis=read(run / "scores/diagnosis.json"),
                meta={d: read(run / d / "metadata.json") for d in ("ir", "qa")})
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    documents = []
    for name, title in [("REPORT", "Findings and interpretation"), ("REVIEW", "Literature and references"),
                        ("PROTOCOL", "Frozen protocol"), ("README", "How to reproduce")]:
        body = md.render((ROOT / (name + ".md")).read_text("utf8"))
        # Local repository links are informative labels in the offline edition.
        body = re.sub(r'<a href="(?!https?://)[^"]*">(.*?)</a>', r'<strong>\1</strong>', body)
        documents.append(f"<details><summary>{title}</summary><article>{body}</article></details>")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (ROOT / "template.html").read_text("utf8")
    return template.replace("@@PAPER@@", "".join(documents)).replace("@@DATA@@", payload)


if __name__ == "__main__":
    target = Path(sys.argv[2])
    with target.open("x", encoding="utf8", newline="\n") as f:
        f.write(build(Path(sys.argv[1])))
