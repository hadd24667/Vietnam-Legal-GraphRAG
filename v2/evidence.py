"""Product retrieval policy, separate from the frozen experimental rankers."""

import re
from dataclasses import dataclass, field
from threading import Lock

from research.query import DATED, MESSAGES
from research.release import VN, Release
from research.resolve import ARTICLE, CLAUSE, POINT, fold, resolve
from research.search import Search, unit_of
from research.sources import normalize

TITLE = re.compile(r"\b(?:dieu (?:so |luat )?(?:may|nao|bao nhieu)|quy dinh o dau)\b")
REFERENCES = re.compile(
    r"\b(?:dan chieu|duoc nhac den|tham chieu|dan toi|khoan lien quan)\b"
)
QUOTE = re.compile(r"\b(?:trich|nguyen van|toan van|toan bo noi dung|doc lai)\b")
LOCATOR = re.compile(
    r"(?:(?:cho (?:toi|minh) |xin )?(?:xem |tra cuu |noi dung )*)"
    r"(?:(?:diem [a-z]|khoan \d+|dieu \d+[a-z]?)(?:,? | va )*)+"
    r"(?:(?:cua )?(?:bo luat hinh su|blhs) ?)?(?:(?:quy dinh |ghi |noi )?gi)?[?.!]*"
)
OUTSIDE = re.compile(
    r"\b(?:nghi dinh|thong tu|phap lenh|bo luat to tung|luat dat dai|luat dan su)\b"
)
CLARIFY = "Vui lòng nêu rõ một điều, khoản hoặc điểm trong Bộ luật Hình sự để tra cứu."
DATE_NOTICE = (
    "Tôi chỉ tra cứu bản hợp nhất 135/VBHN-VPQH năm 2025. "
    "Chưa thể xác định hiệu lực hoặc văn bản áp dụng cho một thời điểm cụ thể."
)
NO_SUPPORT = "Chưa đủ căn cứ trong các đoạn luật tìm được. Bạn có thể nêu rõ tên tội danh, điều hoặc khoản cần tra cứu."


@dataclass
class Evidence:
    question: str
    status: str
    paths: list[str] = field(default_factory=list)
    notice: str = ""
    mode: str = "text"
    seeds: list[str] = field(default_factory=list)
    promoted: list[str] = field(default_factory=list)
    tokens: int = 0


class Library:
    def __init__(self, dense=True):
        self.source = Release(VN)
        self.search = Search(self.source, dense=dense)
        self.channel = "weighted" if dense else "bm25"
        self.lock = Lock()
        self.articles = {}
        self.names = {}
        for path, row in self.source.spans.items():
            article = path.split("#")[0].split("/")[0]
            if row["kind"] == "heading" and not row.get("repeal_marker"):
                self.articles[article] = []
                title = fold(self.search.text[path]).partition(". ")[2]
                if title.startswith("toi "):
                    self.names[article] = title[4:]
            if article in self.articles and row["kind"] in (
                "lead",
                "body",
                "point",
                "tail",
                "clause",
                "heading",
            ):
                self.articles[article].append(path)

    def crime(self, q):
        # Require the entire title with word boundaries. Never pick a partial
        # crime from a disjunction or silently take one side of a comparison.
        found = {
            k: name
            for k, name in self.names.items()
            if " " + name + " " in " " + q + " "
        }
        return [
            k
            for k, name in found.items()
            if not any(name != v and name in v for v in found.values())
        ]

    def lookup(self, question, mode="auto", previous=None):
        text = normalize(question)
        q = fold(text)
        if DATED.search(q) or re.search(
            r"\b(?:dang ap dung|co con ap dung|luat hien hanh|tu ngay|nam nay)\b", q
        ):
            return Evidence(text, "clarify", notice=DATE_NOTICE)
        if OUTSIDE.search(q):
            return Evidence(text, "out_of_scope", notice=MESSAGES["out_of_scope"])
        if re.search(
            r"\b(?:dieu|khoan) \d+[a-z]?(?:, | va | hoac )\d+\b|\bdiem [a-z](?:, | va | hoac )[a-z]\b",
            q,
        ):
            return Evidence(
                text,
                "clarify",
                notice="Hãy ghi đầy đủ từng vị trí, ví dụ “khoản 1 Điều 22 và khoản 2 Điều 22”.",
            )
        if (
            previous
            and not ARTICLE.search(q)
            and re.match(r"^(?:con |the |vay )?(?:khoan|diem)\b", q)
        ):
            text = text.rstrip(" ?.") + f" Điều {previous}"
            q = fold(text)
        # Resolve a known offence before searching similar passages.
        titles = self.crime(re.sub(r"[^\w]+", " ", q))
        if (
            not ARTICLE.search(q)
            and len(titles) == 1
            and (CLAUSE.search(q) or POINT.search(q))
        ):
            text += f" Điều {titles[0]}"
            q = fold(text)
        plan = resolve(self.source, text)
        if plan.status == "repeal":
            return Evidence(text, "repeal", list(plan.anchors), MESSAGES["repeal"])
        if plan.status != "search":
            note = (
                DATE_NOTICE
                if plan.reason == "date_or_scope"
                else MESSAGES.get(plan.reason, CLARIFY)
                if plan.status == "clarify"
                else MESSAGES[plan.status]
            )
            return Evidence(text, plan.status, notice=note)
        if (
            not ARTICLE.search(q)
            and TITLE.search(q)
            and titles
            and not re.search(
                r"\b(?:hinh phat|muc phat|phat tu|dieu kien|bao nhieu nam)\b", q
            )
        ):
            return Evidence(text, "location", [k + "#heading" for k in titles])
        named = list(dict.fromkeys(ARTICLE.findall(q)))
        anchors = list(plan.anchors)
        if (
            len(titles) == 1
            and named
            and titles[0] not in named
            and not REFERENCES.search(q)
        ):
            return Evidence(
                text,
                "clarify",
                notice=f"Tên tội danh khớp với Điều {titles[0]}, khác vị trí bạn nêu. Bạn muốn tra cứu điều nào?",
            )
        follow = mode == "links" or (mode == "auto" and bool(REFERENCES.search(q)))
        exact = bool(
            LOCATOR.fullmatch(re.sub(r"^(?:con|the|vay) ", "", q)) or QUOTE.search(q)
        )
        if (
            named
            and exact
            and not REFERENCES.search(q)
            and not re.search(r"\b(?:so sanh|giai thich|phan tich|vi du)\b", q)
        ):
            if len(named) > 3:
                return Evidence(text, "clarify", notice=CLARIFY)
            paths = []
            for key in anchors:
                paths.extend(self.search.source_paths(key))
            for article in plan.articles:
                paths.extend(self.articles[article])
            if paths:
                return Evidence(text, "quote", list(dict.fromkeys(paths)))
        with self.lock:
            return self.ranked(text, plan, titles, follow)

    def ranked(self, text, plan, titles, follow):
        engine = self.search
        scores = engine.scores(text)
        seeds, order, _ = engine.rank(plan, scores, self.channel)
        if plan.reason == "open_question" and titles:
            # A named offence binds the first candidate, without removing
            # other articles from the remaining shortlist.
            seeds = []
            for number in titles[:3]:
                match = next((u for u in order if u.split("/")[0] == number), None)
                if match is None:
                    match = engine.keys[
                        max(engine.by_article[number], key=lambda i: scores["bm25"][i])
                    ]
                seeds.append(match)
        # Whole units, including leads and tails. A long mandatory unit can
        # enlarge the cap once. Both policies get exactly the same budget.
        mandatory = list(
            dict.fromkeys(p for s in seeds for p in engine.source_paths(s))
        )
        cap = 2048 if engine.count(engine.serialize(mandatory)) > 1024 else 1024
        arm = "links" if follow else "text"
        paths, events, _refs = engine.pack(seeds, order, arm, cap)
        if not paths:
            return Evidence(text, "clarify", notice=MESSAGES["insufficient_budget"])
        kept = [e["unit"] for e in events if e["kept"] and e["via"] == "links"]
        if REFERENCES.search(fold(text)) and follow:
            targets = {
                e["target"]
                for p in engine.source_paths(seeds[0])
                for e in engine.edges.get(p, [])
            }
            supplied = {unit_of(e["unit"]) for e in events if e["kept"]}
            if not targets or targets - supplied:
                return Evidence(
                    text,
                    "insufficient",
                    notice="Chưa thu thập đủ các khoản được dẫn chiếu. Hãy nêu rõ từng khoản cần đối chiếu.",
                )
        return Evidence(
            text,
            "search",
            paths,
            mode=arm,
            seeds=seeds,
            promoted=kept,
            tokens=engine.count(engine.serialize(paths)),
        )
