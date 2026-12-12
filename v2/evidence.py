"""Product retrieval policy, separate from the frozen experimental rankers."""

import re
from dataclasses import dataclass, field
from threading import Lock
from itertools import zip_longest

from research.query import DATED, MESSAGES
from research.release import VN, Release
from research.resolve import ARTICLE, CLAUSE, POINT, fold, resolve
from research.search import Search
from research.sources import normalize

TITLE = re.compile(r"\b(?:dieu (?:so |luat )?(?:may|nao|bao nhieu)|quy dinh o dau)\b")
REFERENCES = re.compile(
    r"\b(?:dan chieu|duoc nhac den|tham chieu|dan toi|khoan lien quan)\b"
)
QUOTE = re.compile(
    r"\b(?:trich(?! dan (?:nguon|can cu))|nguyen van|toan van|toan bo noi dung|doc lai)\b"
)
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


MISSING_LINKS = (
    "Chưa thu thập đủ các khoản được dẫn chiếu. Hãy nêu rõ từng khoản cần đối chiếu."
)
COMPARE = re.compile(
    r"\b(?:so sanh|phan biet|khac (?:gi|nhau|biet)|giong nhau|doi chieu)\b"
)
EXPLAIN = re.compile(
    r"\b(?:giai thich|phan tich|lam ro|tom tat|y nghia|hieu (?:the nao|sao)|"
    r"vi sao|tai sao|vi du|quan he|lien he|dieu kien|ap dung|truong hop|"
    r"khi nao|quy dinh gi|noi gi|nhu the nao|co phai|danh gia|binh luan)\b"
)
BROAD = re.compile(
    r"\b(?:hinh phat|khung phat|muc phat|cac khoan|cau thanh|xu ly the nao)\b"
)


def intent(q):
    if COMPARE.search(q):
        return "compare"
    if REFERENCES.search(q):
        return "references"
    if EXPLAIN.search(q) or (BROAD.search(q) and not CLAUSE.search(q)):
        return "explain"
    return "direct"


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
    purpose: str = "direct"
    required_links: list[str] = field(default_factory=list)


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
        if COMPARE.search(q):
            # Only expand an unambiguous pair. Leave ranges and bare lookups conservative.
            text = re.sub(
                r"(?i)\b(điều|dieu|khoản|khoan) (\d+[a-z]?) (và|va|với|voi) (\d+[a-z]?)\b(?![.,]\d| (?:nam|năm|tháng|ngày|tuổi|đồng|triệu)\b)",
                r"\1 \2 \3 \1 \4",
                text,
            )
            q = fold(text)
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
            and intent(q) == "direct"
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
        literal = QUOTE.search(q) and not (EXPLAIN.search(q) or COMPARE.search(q))
        exact = literal or (
            LOCATOR.fullmatch(re.sub(r"^(?:con|the|vay) ", "", q))
            and intent(q) == "direct"
        )
        if named and exact and not REFERENCES.search(q):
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
            return self.ranked(text, plan, titles, mode)

    def ranked(self, text, plan, titles, mode):
        engine = self.search
        q = fold(text)
        purpose = intent(q)
        scores = engine.scores(text)
        seeds, order, _ = engine.rank(plan, scores, self.channel)
        named = list(plan.articles)
        if plan.reason == "open_question" and titles:
            if len(titles) > 3:
                return Evidence(text, "clarify", notice=CLARIFY)
            named = titles
            seeds = []
            for number in named:
                match = next((u for u in order if u.split("/")[0] == number), None)
                if match is None:
                    match = engine.keys[
                        max(engine.by_article[number], key=lambda i: scores["bm25"][i])
                    ]
                seeds.append(match)
        if not seeds:
            return Evidence(text, "insufficient", notice=NO_SUPPORT)

        # A heading-only query can rank a short supplementary penalty first.
        # Keep the best matching unit AND the opening provision for each broad subject.
        focused = bool(named or plan.anchors)
        broad = purpose in ("compare", "explain") and not re.search(
            r"\b(?:bo sung|tang nang|giam nhe)\b", q
        )
        opening = [
            engine.keys[engine.by_article[n][0]]
            for n in named
            if engine.by_article.get(n)
        ]
        if broad:
            seeds = list(dict.fromkeys(opening + seeds))

        # For an explicit request for links, start at the actual referring clause
        # even if its short companion clause outranks it on lexical similarity.
        if REFERENCES.search(q) and named and mode != "text":
            origins = [
                engine.keys[i]
                for n in named
                for i in engine.by_article.get(n, [])
                if any(engine.edges.get(p) for p in engine.source_paths(engine.keys[i]))
            ]
            if origins:
                seeds = list(dict.fromkeys(seeds + origins))

        mandatory = list(
            dict.fromkeys(p for s in seeds for p in engine.source_paths(s))
        )
        refs = [edge for p in mandatory for edge in engine.edges.get(p, [])]
        follow = mode == "links" or (
            mode == "auto"
            and (REFERENCES.search(q) or (purpose != "direct" and bool(refs)))
        )
        targets = list(dict.fromkeys(e["target"] for e in refs if e["resolved"]))
        if (
            REFERENCES.search(q)
            and follow
            and (not targets or any(not e["resolved"] for e in refs))
        ):
            return Evidence(text, "insufficient", notice=MISSING_LINKS)

        if focused:
            # Interleave siblings across subjects; don't spend remaining space on
            # other offences just because they contain the same statutory terms.
            groups = [
                [engine.keys[i] for i in engine.by_article.get(n, [])] for n in named
            ]
            order = [key for row in zip_longest(*groups) for key in row if key]
        elif broad:
            # Prioritize context from the best match without excluding open-query alternatives.
            primary = seeds[0].split("/")[0]
            order = list(
                dict.fromkeys([engine.keys[engine.by_article[primary][0]]] + order)
            )
        # Pack graph targets before optional siblings, without touching the frozen ranker.
        priority = targets if follow else []
        required = mandatory + [p for key in priority for p in engine.source_paths(key)]
        size = engine.count(engine.serialize(list(dict.fromkeys(required))))
        cap = (
            3072
            if purpose == "compare"
            else 2048
            if size > 1024 or (broad and named)
            else 1024
        )
        paths, events, _ = engine.pack(seeds, priority + order, "text", cap)
        if not paths or not set(mandatory).issubset(paths):
            return Evidence(text, "clarify", notice=MESSAGES["insufficient_budget"])
        kept = [
            e["unit"]
            for e in events
            if e["kept"] and e["via"] == "ranked" and e["unit"] in priority
        ]
        if REFERENCES.search(q) and follow and not set(targets).issubset(paths):
            return Evidence(text, "insufficient", notice=MISSING_LINKS)

        return Evidence(
            text,
            "search",
            paths,
            mode="links" if follow else "text",
            seeds=seeds,
            promoted=kept,
            tokens=engine.count(engine.serialize(paths)),
            purpose=purpose,
            required_links=targets if REFERENCES.search(q) and follow else [],
        )
