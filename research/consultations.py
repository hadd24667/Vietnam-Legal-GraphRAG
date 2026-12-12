"""Offline intake for Nguyen et al., ViLegalExpert, arXiv:2609.39189.

Only the question and its row ID may reach a ranker. Never send the
consultation data to an external model. No test split access.
"""

import json
import re
from dataclasses import dataclass

from .sources import ROOT, digest

REV = "0bb255d8016b3bb8829d5b4b55e8719fd847e034"
URL = (
    f"https://huggingface.co/datasets/DatNguyenAIML/ViLegalExperts/resolve/{REV}/"
    "QA_single_context/dev_data.json?download=true"
)
SHA = "40ea2f580ec3bd82992d9761310305419e65d68c24257d34cfafd58de55403c2"
PATH = ROOT / "external" / "vilegal-dev.json"


@dataclass(frozen=True)
class Question:
    id: str
    query: str


@dataclass(frozen=True)
class Label:
    article: str
    clause: str | None


def select(data):
    questions = []
    judgments = {}
    for key, row in data.items():
        if set(row["contexts"]) != {"0"}:
            continue
        ctx = row["contexts"]["0"]
        if ctx.get("Số hiệu:") != "100/2015/QH13":
            continue
        article = ctx.get("điều")
        if not isinstance(article, str) or not re.fullmatch(r"\d+[a-zđ]?", article):
            continue
        if not key.isdecimal() or not row["question"].strip():
            raise ValueError("Invalid question or identifier")
        clause = ctx.get("khoản")
        if clause is not None and not re.fullmatch(r"\d+", clause):
            raise ValueError("Unrecognized clause")
        q = Question("V" + key, row["question"])
        questions.append(q)
        judgments[q.id] = Label(article, clause)
    return questions, judgments


def load(fetch=False):
    if fetch and not PATH.exists():
        import requests

        response = requests.get(URL, timeout=(12, 120))
        response.raise_for_status()
        if digest(response.content) != SHA:
            raise ValueError("Changed ViLegalExpert file")
        PATH.parent.mkdir(parents=True, exist_ok=True)
        with PATH.open("xb") as f:
            f.write(response.content)
    if not PATH.is_file():
        raise ValueError("Run with --fetch to download the public development split")
    raw = PATH.read_bytes()
    if digest(raw) != SHA:
        raise ValueError("ViLegalExpert file integrity mismatch")
    questions, labels = select(json.loads(raw))
    if (
        len(questions) != 156
        or len({x.query for x in questions}) != 156
        or sum(t.clause is not None for t in labels.values()) != 32
    ):
        raise ValueError("Unexpected consultation cohort")
    return questions, labels
