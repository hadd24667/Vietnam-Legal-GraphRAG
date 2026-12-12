"""Named-edition extractive interface. No history writes or network providers."""

import argparse
import json
import os
import re
import threading
import uuid
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .release import REPO, VN, Release
from .resolve import fold, resolve
from .search import CHANNELS, Search
from .sources import normalize


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=1500)
    previous: str | None = Field(default=None, max_length=1500)
    previous_release: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    channel: Literal["bm25", "dense", "rrf", "weighted", "cross"] = "bm25"
    arm: Literal["text", "links"] = "text"
    budget: int = Field(default=512, ge=32, le=2048)


MESSAGES = {
    "clarify": "Cần làm rõ điều, khoản, văn bản hoặc thời điểm cần tra cứu.",
    "ambiguous_d": "Bạn muốn tra điểm d hay điểm đ?",
    "missing_article": "Bạn muốn tra khoản hoặc điểm này của điều nào?",
    "unavailable": "Không tìm thấy đúng vị trí được yêu cầu trong bản đã chọn.",
    "out_of_scope": "Văn bản được hỏi nằm ngoài phạm vi tra cứu này.",
    "insufficient_budget": "Đoạn được yêu cầu vượt giới hạn trích dẫn. Hãy chọn một khoản hoặc điểm cụ thể hơn.",
    "repeal": "Vị trí được yêu cầu có ghi chú bãi bỏ trong bản đã chọn.",
}


def label(path):
    parts = path.split("#")[0].split("/")
    names = ["Điều", "khoản", "điểm"]
    return ", ".join(f"{name} {value}" for name, value in zip(names, parts))


def citation_payload(release, c, index):
    path = c["id"].partition(":")[2]
    components = path.partition("#")[0].split("/")
    return {
        **c,
        "citation_id": f"[{index}]",
        "chunk_id": c["id"],
        "role": release.spans[path]["kind"],
        "citation_label": label(path),
        "used_in_answer": True,
        "article_no": components[0],
        "clause_no": components[1] if len(components) > 1 else None,
        "point_no": components[2] if len(components) > 2 else None,
        "source_id": release.edition,
        "source_label": release.edition,
        "source_url": c.get("source") if release.edition == VN else None,
    }


DATED = re.compile(
    r"\b(?:\d{1,2}[./-]\d{1,2}[./-](?:\d{2}|\d{4})|(?:19|20)\d{2}-\d{1,2}-\d{1,2}"
    r"|hieu luc|hien tai|thoi diem|luat ap dung|(?:tu|vao|truoc|sau) (?:19|20)\d{2})\b"
)


def scoped_evidence(engine, request):
    release = engine.release
    if DATED.search(fold(normalize(request.query))):
        return {
            "status": "clarify",
            "reason": "date_or_scope",
            "edition": release.edition,
            "release": release.release,
            "citations": [],
        }
    prior = []
    if (
        request.previous
        and request.previous_release in (None, release.release)
        and not DATED.search(fold(normalize(request.previous)))
    ):
        previous = resolve(release, request.previous)
        if previous.status == "search" and previous.reason == "locator":
            prior = [request.previous]
    return engine.evidence(
        request.query, prior, request.channel, request.arm, request.budget
    )


def present(engine, request):
    result = scoped_evidence(engine, request)
    status = result["status"]
    selected = set()
    # Ranked filler in a fixed-cap experiment is never presented as a quotation
    # of the user's requested provision. Display seeds and direct targets only.
    if status == "evidence":
        for e in result["packing"]:
            if e["kept"] and e["via"] in ("seed", "links"):
                selected.update(engine.source_paths(e["unit"]))
    citations = []
    for c in result["citations"]:
        path = c["id"].split(":")[1]
        if status != "repeal" and path not in selected:
            continue
        citations.append(citation_payload(engine.release, c, len(citations) + 1))
    if status == "evidence":
        notice = "Trích đoạn tìm được trong bản đã chọn. Chưa xác định văn bản áp dụng cho vụ việc."
    else:
        notice = (
            MESSAGES.get(result["reason"], MESSAGES[status])
            if status == "clarify"
            else MESSAGES[status]
        )
    title = (
        "Bản lưu trong kho, chưa xác thực"
        if result["edition"] == REPO
        else "Văn bản hợp nhất 135/VBHN-VPQH"
    )
    lines = [f"**{title}**", notice]
    if status == "evidence" and any(
        e["via"] == "links" and not e["kept"] for e in result["packing"]
    ):
        lines.append("Một số khoản được dẫn chiếu vượt giới hạn trích dẫn.")
    for c in citations:
        lines.append(f"{c['citation_id']} {c['text']}")
    return {
        "success": True,
        "request_id": uuid.uuid4().hex,
        "query": request.query,
        "status": status,
        "reason": result["reason"],
        "edition": result["edition"],
        "release": result["release"],
        "provider": "extractive",
        "model": request.channel,
        "arm": request.arm,
        "answer": "\n\n".join(lines),
        "citations": citations,
    }


def create_app(engine):
    app = FastAPI(title="Named-edition evidence research")
    lock = threading.Lock()

    @app.post("/research/evidence")
    def handle(request: Request):
        if engine.matrix is None and request.channel != "bm25":
            raise HTTPException(422, "Start with --dense for this channel")
        with lock:
            return present(engine, request)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", choices=(REPO, VN))
    parser.add_argument("query", nargs="?")
    parser.add_argument("--previous")
    parser.add_argument("--channel", choices=CHANNELS, default="bm25")
    parser.add_argument("--arm", choices=("text", "links"), default="text")
    parser.add_argument("--budget", type=int, default=512)
    parser.add_argument("--serve", type=int, metavar="PORT")
    parser.add_argument(
        "--dense", action="store_true", help="Enable dense and hybrid for HTTP"
    )
    args = parser.parse_args()
    if bool(args.serve) == bool(args.query):
        parser.error("Provide one query or --serve PORT")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    engine = Search(Release(args.edition), dense=args.dense or args.channel != "bm25")
    if args.serve:
        import uvicorn

        uvicorn.run(
            create_app(engine), host="127.0.0.1", port=args.serve, access_log=False
        )
    else:
        request = Request(
            query=args.query,
            previous=args.previous,
            channel=args.channel,
            arm=args.arm,
            budget=args.budget,
        )
        print(json.dumps(present(engine, request), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
