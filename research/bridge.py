"""Replay structured answers through the unchanged chat contracts, without a server."""

import argparse
import json
import re
import subprocess
import uuid
from collections import Counter
from pathlib import Path

from backend.app.schemas import ChatResponse

from .baseline import read_rows
from .query import citation_payload
from .release import VN
from .router import DIR, dependency_trials, inspect_claims, sha
from .sources import normalize


def bind(release, question, citations, raw, model, *, include_notice=True):
    """Resolve markers against exactly the supplied spans. Has no access to labels."""
    reply = {
        "success": False,
        "query": question,
        "answer": "",
        "citations": [],
        "provider": "9router",
        "model": model,
        "request_id": uuid.uuid4().hex,
        "release": release.release,
        "edition": release.edition,
    }

    def reject(reason):
        return {**reply, "status": reason, "failed_stage": "generation"}

    if not raw:
        return reject("provider_failure")
    if any(
        not isinstance(c, dict)
        or not isinstance(c.get("id"), str)
        or not release.verify(c)
        for c in citations
    ):
        return reject("invalid_source")
    paths = [c["id"].partition(":")[2] for c in citations]
    if len(paths) != len(set(paths)):
        return reject("duplicate_source")
    validated = inspect_claims(raw, paths)
    status = validated["status"]
    if status == "insufficient":
        return {
            **reply,
            "success": True,
            "status": status,
            "answer": "Chưa đủ căn cứ trong các trích đoạn được cung cấp.",
        }
    if status != "answer":
        return reject(status)
    if validated["missing_parent_claims"]:
        return reject("missing_parent")
    claims = json.loads(raw)["claims"]
    lines = [
        "Kết quả thử nghiệm, chưa được thẩm định. "
        + (
            "Văn bản hợp nhất 135/VBHN-VPQH."
            if release.edition == VN
            else "Bản lưu trong kho, chưa xác thực."
        )
    ]
    if not include_notice:
        lines = []
    used = {}
    for claim in claims:
        text = claim["text"].strip()
        if re.search(r"[\[\]<>]|https?://", text, re.IGNORECASE):
            return reject("inline_markup")
        markers = []
        for index in dict.fromkeys(claim["citations"]):
            if index not in used:
                used[index] = citation_payload(
                    release, release.citation(paths[index - 1]), len(used) + 1
                )
            markers.append(used[index]["citation_id"])
        lines.append(text + " " + " ".join(markers))
    return {
        **reply,
        "status": status,
        "success": True,
        "answer": "\n\n".join(lines),
        "citations": list(used.values()),
    }


def check_mapping(payloads):
    """Run both original consumers. No network, conversation or filesystem mutation."""
    for row in payloads:
        parsed = ChatResponse.model_validate(row)
        if [x.chunk_id for x in parsed.citations] != [
            c["id"] for c in row["citations"]
        ]:
            raise ValueError("Dropped citation")
    out = subprocess.run(
        ["node", "--experimental-strip-types", "research/tests/check_chat.mjs"],
        input=json.dumps(payloads, ensure_ascii=False).encode(),
        capture_output=True,
        check=True,
    )
    return json.loads(out.stdout)


def render_excerpts(payload, release):
    """Retain the assigned spans, order them as in the source and quote exactly."""
    if payload["status"] != "answer":
        return payload
    if (
        payload["release"] != release.release
        or not payload["citations"]
        or not all(release.verify(c) for c in payload["citations"])
    ):
        raise ValueError("Unverified source in excerpt view")
    sources = sorted(payload["citations"], key=lambda c: c["start"])
    citations = [
        citation_payload(release, release.citation(c["id"].partition(":")[2]), i)
        for i, c in enumerate(sources, 1)
    ]
    lines = [
        (
            "Trích đoạn theo vị trí được mô hình chọn. Có thể lược bỏ nội dung khác. "
            "Chưa xác định văn bản áp dụng cho vụ việc."
        ),
        "Văn bản hợp nhất 135/VBHN-VPQH"
        if release.edition == VN
        else "Bản lưu trong kho, chưa xác thực",
    ]
    for c in citations:
        lines.append(f"{c['citation_id']} {c['citation_label']}\n\n{c['text']}")
    return {**payload, "answer": "\n\n".join(lines), "citations": citations}


def literal_spans(case, release, answer):
    """Strict diagnostic on excerpt requests. Do not infer entailment."""
    answer = normalize(answer)
    return all(
        any(
            all(normalize(release.citation(p)["text"]) in answer for p in group)
            for group in issue["any_of"]
        )
        for issue in case["issues"]
    )


def replay(folder):
    published = DIR / "router" / "dependencies"
    settings = json.loads((published / "info.json").read_text("utf8"))
    jobs = list(dependency_trials(DIR / "transfer" / "dependencies"))
    rows = read_rows(published / "diagnostics.jsonl")
    payloads = []
    excerpt_checks = {}
    quotes = []
    matched = 0
    for job, receipt in zip(jobs, rows, strict=True):
        case, release, arm, paths, system, prompt, _ = job
        raw = (folder / (case["id"] + "-" + arm + ".txt")).read_bytes().decode("utf8")
        if (
            sha(system + "\0" + prompt) != receipt["prompt_sha256"]
            or sha(raw) != receipt["answer_sha256"]
        ):
            raise ValueError("Unrecognized trial")
        payload = bind(
            release,
            case["query"],
            [release.citation(p) for p in paths],
            raw,
            settings["requested_model"],
        )
        payloads.append(payload)
        if "trích" in case["query"].lower():
            status = payload["status"]
            if status == "answer":
                prose = " ".join(c["text"] for c in json.loads(raw)["claims"])
                status = (
                    "literal" if literal_spans(case, release, prose) else "not_literal"
                )
                quote = render_excerpts(payload, release)
                quotes.append(quote)
                matched += literal_spans(case, release, quote["answer"])
            excerpt_checks.setdefault(case["id"], {})[arm] = status
    return {
        "assignments": len(payloads),
        "status": Counter(p["status"] for p in payloads),
        "mapped": check_mapping(payloads),
        "excerpt_checks": excerpt_checks,
        "excerpt_view": {**check_mapping(quotes), "literal": matched},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(replay(parser.parse_args().folder), indent=2))
