"""G1 deliberately covers only explicit direct, same-code clause references."""

import re

# A plural citation may coordinate clause numbers within an article, or
# coordinate clauses across articles and name the instrument just once.
CLAUSES = r"khoản \d+(?:(?:, | và | hoặc )(?:khoản )?\d+)*"
TARGET = rf"{CLAUSES} Điều \d+[a-zđ]?"
REFERENCE = re.compile(rf"\b{TARGET}(?:(?:, | và | hoặc ){TARGET})* của Bộ luật này\b")
PAIR = re.compile(rf"({CLAUSES}) Điều (\d+[a-zđ]?)")


def links(release, docs):
    edges = {}
    for path, row in release.spans.items():
        if row.get("repeal_marker") or row["kind"] not in {
            "point",
            "clause",
            "body",
            "tail",
            "lead",
        }:
            continue
        text = release.citation(path)["text"]
        for match in REFERENCE.finditer(text):
            for clauses, article in PAIR.findall(match[0]):
                for clause in re.findall(r"\d+", clauses):
                    target = article + "/" + clause
                    edges.setdefault(path, []).append(
                        {
                            "source": path,
                            "target": target,
                            "resolved": target in docs,
                            "start": row["start"] + match.start(),
                            "end": row["start"] + match.end(),
                            "surface": match[0],
                        }
                    )
    return edges
