"""Run python -m frontend.export_references after preparing V2 at the repository root."""
import json
from pathlib import Path

from research.dependencies import links
from research.index import documents
from research.release import Release, VN


def export():
    release = Release(VN)
    adjacency = {}
    for path, matches in links(release, documents(release)).items():
        for edge in matches:
            if edge["resolved"]:
                adjacency.setdefault(path, []).append(edge["target"])

    spans = {}
    for key in sorted(set(adjacency).union(*adjacency.values())):
        citation = release.citation(key)
        spans[key] = {
            "title": release.citation(key.split("/")[0] + "#heading")["text"],
            "text": citation["text"],
            "url": citation["source"],
        }

    # Keep the browser index small. Each row carries a verified heading and its
    # PDF page, plus the number of indexed text spans under that heading.
    articles = []
    chapter = ""
    for key, span in release.spans.items():
        if span["kind"] == "structure":
            line = release.citation(key)["text"]
            if line.startswith("Chương "):
                chapter = line.split()[1]
            elif line.startswith("Phần "):
                chapter = ""
        elif span["kind"] == "heading":
            number = key.split("#")[0]
            articles.append({
                "number": number,
                "title": release.citation(key)["text"].removeprefix(f"Điều {number}. ").strip(),
                "chapter": chapter,
                "page": span["pages"][0],
                "count": 0,
            })
        else:
            assert key.split("/")[0].split("#")[0] == articles[-1]["number"]
            articles[-1]["count"] += 1

    data = {"articles": articles, "release": release.release, "edges": adjacency, "spans": spans}
    target = Path(__file__).parent / "src/components/chat/references.json"
    target.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    export()
