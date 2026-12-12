"""Load only an explicitly pinned release, with mechanically checkable citations."""

import json
from pathlib import Path

from .corpus import quote
from .sources import CODE, REPO, ROOT, SNAPSHOT, VN, digest

PINS = Path(__file__).parent / "results" / "corpora"


def pin(edition):
    if edition not in (REPO, VN):
        raise ValueError(f"Unknown edition {edition}")
    data = (PINS / f"{edition}.json").read_text("utf-8").encode()
    return digest(data)


class Release:
    def __init__(self, edition, root=ROOT):
        self.edition = edition
        self.release = pin(edition)
        folder = root / "corpora" / edition / self.release
        raw = (folder / "manifest.json").read_bytes()
        self.manifest = json.loads(raw)
        if digest(raw) != self.release or self.manifest["edition"] != edition:
            raise ValueError("Wrong release manifest")
        for name, expected in self.manifest["files"].items():
            if digest((folder / name).read_bytes()) != expected:
                raise ValueError(f"Corrupted file {name}")
        self.text = (folder / "text.txt").read_text("utf-8")
        self.spans = {}
        for line in (folder / "spans.jsonl").read_text("utf-8").splitlines():
            row = json.loads(line)
            tag, path = row["id"].split(":")
            if tag != edition or path in self.spans:
                raise ValueError("Invalid locator " + row["id"])
            self.spans[path] = row
        if len(self.spans) != self.manifest["spans"]:
            raise ValueError("Incomplete span index")

    def citation(self, path):
        span = self.spans[path]
        ref = {
            "id": span["id"],
            "release": self.release,
            "text": quote(self.text, span),
            "start": span["start"],
            "end": span["end"],
            "sha256": span["sha256"],
        }
        if self.edition == VN:
            ref.update(
                source=f"{CODE.url}#page={span['pages'][0]}",
                pages=span["pages"],
                notes=span["notes"],
            )
        else:
            ref.update(
                source=SNAPSHOT.as_posix(), lines=[span["first"] + 1, span["last"] + 1]
            )
        return ref

    def verify(self, citation):
        path = citation.get("id", "").partition(":")[2]
        if path not in self.spans:
            return False
        expected = self.citation(path)
        return all(citation.get(k) == v for k, v in expected.items())
