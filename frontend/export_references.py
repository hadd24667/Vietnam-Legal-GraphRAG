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

    data = {"release": release.release, "edges": adjacency, "spans": spans}
    target = Path(__file__).parent / "src/components/chat/references.json"
    target.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    export()
