"""Conservative locator routing for Vietnamese research queries. No as-of decisions."""

import re
import unicodedata
from dataclasses import dataclass

from .sources import normalize

ARTICLE = re.compile(r"\bdieu\s+(\d+[a-z]?)\b")
CLAUSE = re.compile(r"\bkhoan\s+(\d+)\b")
POINT = re.compile(r"\bdiem\s+([a-z])\b")
TIME = re.compile(
    r"\b(hien nay|hien hanh|hom nay|bay gio|con hieu luc|luat moi|nam (?:19|20)\d{2}|ngay \d+|ap dung luat nao)\b"
)
INSTRUMENT = re.compile(r"\b(?:bo )?luat (?!hinh su|nay|nao|moi)\w+")
RANGE = re.compile(
    r"\b(?:dieu|khoan|diem) \w+\s*(?:den|[-–])\s*(?:dieu |khoan |diem )?\w+"
)
FOLLOWUP = re.compile(r"^(?:con |the |vay )?(?:khoan|diem)\b")


def fold(t):
    return "".join(
        ch
        for ch in unicodedata.normalize("NFD", t.lower().replace("đ", "d"))
        if unicodedata.category(ch) != "Mn"
    )


@dataclass(frozen=True)
class Plan:
    status: str
    reason: str
    anchors: tuple[str, ...] = ()
    articles: tuple[str, ...] = ()


def resolve(r, query, prior=()):
    original = normalize(query).lower()
    q = fold(original)
    if not q or TIME.search(q):
        return Plan("clarify", "date_or_scope")
    if INSTRUMENT.search(q):
        return Plan("out_of_scope", "other_instrument")
    if RANGE.search(q):
        return Plan("clarify", "locator_range")
    matches = list(ARTICLE.finditer(q))
    if not matches and (CLAUSE.search(q) or POINT.search(q)):
        previous = set(ARTICLE.findall(fold(normalize(prior[-1])))) if prior else set()
        if len(previous) != 1 or not FOLLOWUP.search(q):
            return Plan("clarify", "missing_article")
        original += " điều " + next(iter(previous))
        q = fold(original)
        matches = list(ARTICLE.finditer(q))
    if not matches:
        return Plan("search", "open_question")
    # Associate each preposed point and clause with the next article. Allow
    # article-first notation only for a single anchor to avoid accidental joins.
    parts = []
    start = 0
    for m in matches:
        parts.append((m[1], start, m.start()))
        start = m.end()
    if CLAUSE.search(q, start) or POINT.search(q, start):
        if len(parts) > 1:
            return Plan("clarify", "ambiguous_order")
        parts = [(parts[0][0], 0, len(q))]
    anchors, articles = [], []
    notices = []
    for article, begin, end in parts:
        heading = article + "#heading"
        if heading not in r.spans:
            return Plan("unavailable", "missing_article")
        if r.spans[heading].get("repeal_marker"):
            notices.append(heading)
            continue
        clauses = CLAUSE.findall(q, begin, end)
        points = list(POINT.finditer(q, begin, end))
        if len(points) > 1 or (points and len(clauses) != 1):
            return Plan("clarify", "ambiguous_point")
        if not clauses:
            if r.spans.get(article, {}).get("kind") == "body":
                anchors.append(article)
            else:
                articles.append(article)
            continue
        for clause in clauses:
            path = article + "/" + clause
            if points:
                letter = original[points[0].start(1)]
                if (
                    letter == "d"
                    and fold(normalize(query)) == normalize(query).lower()
                    and path + "/đ" in r.spans
                ):
                    return Plan("clarify", "ambiguous_d")
                path += "/" + letter
            if path not in r.spans:
                return Plan("unavailable", "missing_path")
            if r.spans[path].get("repeal_marker"):
                notices.append(path)
            else:
                anchors.append(path)
    if notices:
        if anchors or articles:
            return Plan("clarify", "mixed_repealed_and_other")
        return Plan("repeal", "repeal_marker", tuple(notices))
    return Plan(
        "search",
        "locator",
        tuple(dict.fromkeys(anchors)),
        tuple(dict.fromkeys(articles)),
    )
