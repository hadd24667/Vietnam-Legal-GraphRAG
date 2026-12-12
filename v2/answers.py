"""Structured provider calls and edition-bound rendering."""

import logging
from dataclasses import dataclass

import requests
from app.config import settings
from app.services.llm_service import answer_mod

from research.query import citation_payload
from research.router import request_text

from .composition import BUDGET, compose, instructions
from .evidence import NO_SUPPORT


@dataclass
class Answer:
    status: str
    text: str
    citations: list
    generated: bool = False


def generate(evidence, source, request):
    options = {
        "prompt": request_text({"query": evidence.question}, source, evidence.paths),
        "system_prompt": instructions(evidence),
        "model": request.model,
        "temperature": request.temperature,
        "max_tokens": request.max_tokens
        if "max_tokens" in request.model_fields_set
        else BUDGET[evidence.purpose],
        "timeout": min(settings.DEFAULT_TIMEOUT, 90),
        "stream": False,
    }
    if request.provider == "9router":
        endpoint = (
            settings.NINE_ROUTER_ENDPOINT.removesuffix("/chat/completions")
            + "/chat/completions"
        )
        result, meta = answer_mod.call_openai_chat(
            **options,
            api_key=settings.NINE_ROUTER_API_KEY,
            endpoint=endpoint,
            provider_name="9Router",
        )
    elif request.provider == "groq":
        result, meta = answer_mod.call_groq_chat(
            **options, api_key=None, base_url="https://api.groq.com/openai/v1"
        )
    elif request.provider == "ollama":
        result, meta = answer_mod.call_ollama_generate(
            **options, ollama_url=settings.OLLAMA_URL
        )
    else:
        raise ValueError("Unknown provider")
    if meta.get("done_reason") == "length" or any(
        c.get("finish_reason") == "length" for c in meta.get("choices", [])
    ):
        raise ValueError("Provider truncated answer")
    return result


def decorate(c):
    c["source_label"] = f"Bộ luật Hình sự · 135/VBHN-VPQH · Trang {c['pages'][0]}"
    if c["role"] == "tail":
        c["citation_label"] += " · đoạn cuối"
    return c


def quotes(source, paths, status, notice):
    citations = []
    lines = [notice] if notice else []
    for i, path in enumerate(dict.fromkeys(paths), 1):
        c = decorate(citation_payload(source, source.citation(path), i))
        citations.append(c)
        # A leading marker keeps statutory numbering out of Markdown list syntax.
        line = f"{c['citation_id']} {c['text']}"
        if status in ("quote", "excerpts") and len(paths) > 1:
            if path.endswith("#heading"):
                line = "### " + line
            elif notice:
                line = "> " + line.replace("\n", "\n> ")
        lines.append(line)
    return Answer(status, "\n\n".join(lines), citations)


def answer(library, evidence, request, complete=generate):
    r = library.source
    if evidence.status != "search":
        return quotes(r, evidence.paths, evidence.status, evidence.notice)

    def fallback(notice):
        paths = [
            p
            for seed in evidence.seeds + evidence.promoted
            for p in library.search.source_paths(seed)
        ]
        return quotes(r, list(dict.fromkeys(paths)), "excerpts", notice)

    if request.provider == "local":
        return fallback(
            "Chế độ tại máy chỉ trích nguyên văn. Để xem phần giải thích, hãy chọn mô hình trong cài đặt và gửi lại câu hỏi."
        )
    try:
        raw = complete(evidence, r, request)
        result = compose(r, evidence, raw, request.model)
        if result["status"] == "insufficient":
            return Answer("insufficient", NO_SUPPORT, [])
        if result["success"]:
            return Answer(
                "answer",
                result["answer"],
                [decorate(c) for c in result["citations"]],
                True,
            )
    except ValueError:
        logging.getLogger(__name__).warning("Rejected unverified generation")
    except (
        RuntimeError,
        requests.RequestException,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
    ) as exc:
        logging.getLogger(__name__).warning(
            "Generation failed (%s)", type(exc).__name__
        )
        return fallback(
            "Không thể tạo câu trả lời. Dưới đây là đoạn luật tìm được để bạn đối chiếu."
        )
    return fallback(
        "Chưa xác minh được trích dẫn trong câu trả lời. Mời bạn đối chiếu đoạn luật tìm được."
    )
