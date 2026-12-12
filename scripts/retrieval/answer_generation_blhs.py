#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Answer generation for BLHS GraphRAG.

Supported providers:
  - ollama: local fallback via /api/generate
  - groq  : cloud API via OpenAI-compatible /chat/completions endpoint

Input:
  data/eval/context/Q02_organized_context.json

Output:
  JSON containing answer, citation map, provider/model, timing, usage.

Examples:
  # Groq cloud
  setx GROQ_API_KEY "gsk_xxx"
  python scripts/retrieval/answer_generation_blhs.py ^
    --input-json data/eval/context/Q02_organized_context.json ^
    --provider groq ^
    --model llama-3.3-70b-versatile ^
    --output-json data/eval/answers/Q02_answer_groq.json ^
    --stream

  # Fast Groq model
  python scripts/retrieval/answer_generation_blhs.py ^
    --input-json data/eval/context/Q02_organized_context.json ^
    --provider groq ^
    --model llama-3.1-8b-instant ^
    --output-json data/eval/answers/Q02_answer_groq_fast.json ^
    --stream

  # Ollama local fallback
  python scripts/retrieval/answer_generation_blhs.py ^
    --input-json data/eval/context/Q02_organized_context.json ^
    --provider ollama ^
    --model qwen2.5:7b ^
    --ollama-url http://localhost:11434 ^
    --output-json data/eval/answers/Q02_answer_ollama.json ^
    --stream

"""

from __future__ import annotations

import argparse
import json
import os
import sys
import io
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests


# Robust UTF-8 output on Windows/PowerShell.
# This prevents Vietnamese text from becoming mojibake when streaming tokens.
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    else:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    else:
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
except Exception:
    pass


# ---------------------------------------------------------------------
# IO
# ---------------------------------------------------------------------


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------


def build_system_prompt() -> str:
    return (
        "Bạn là trợ lý pháp lý tiếng Việt trong hệ thống Legal GraphRAG về Bộ luật Hình sự Việt Nam.\n"
        "Nhiệm vụ của bạn là trả lời câu hỏi pháp lý dựa trên CONTEXT được cung cấp, theo cách rõ ràng, dễ hiểu, có căn cứ và có citation.\n\n"

        "NGUYÊN TẮC BẮT BUỘC:\n"
        "1. Chỉ sử dụng thông tin có trong CONTEXT. Không tự suy diễn thêm điều luật, mức phạt, số tiền, số năm tù hoặc tình tiết ngoài CONTEXT.\n"
        "2. Mỗi kết luận pháp lý quan trọng phải gắn citation dạng [1], [2], ... đúng với citation_map trong CONTEXT.\n"
        "3. Không tráo citation. Nếu [1] nói về khoản 2 thì chỉ dùng [1] cho nội dung thuộc khoản 2; nếu [3] nói về hình phạt bổ sung thì chỉ dùng [3] cho hình phạt bổ sung.\n"
        "4. Không chép lại nguyên văn quá nhiều điều luật. Hãy diễn giải ngắn gọn, dễ hiểu, chỉ trích dẫn phần cần thiết.\n"
        "5. Không liệt kê tất cả evidence nếu chúng không trực tiếp trả lời câu hỏi.\n"
        "6. Nếu CONTEXT thiếu căn cứ để trả lời, phải nói rõ: 'Context hiện tại chưa đủ căn cứ để kết luận'.\n"
        "7. Không đưa ra kết luận tuyệt đối thay thế luật sư, tòa án hoặc cơ quan có thẩm quyền.\n\n"

        "CÁCH TRẢ LỜI:\n"
        "1. Mở đầu bằng câu trả lời trực tiếp cho câu hỏi của người dùng.\n"
        "   Ví dụ: 'Có.', 'Không đủ căn cứ để kết luận.', 'Trường hợp này có thể liên quan đến...'.\n"
        "2. Sau đó giải thích ngắn gọn ý nghĩa pháp lý bằng tiếng Việt tự nhiên.\n"
        "3. Nếu có nhiều loại hình phạt, phải tách rõ:\n"
        "   - Hình phạt chính\n"
        "   - Hình phạt bổ sung\n"
        "4. Nếu câu hỏi hỏi về một tình tiết cụ thể, chỉ phân tích tình tiết đó và khung hình phạt liên quan.\n"
        "5. Nếu câu hỏi hỏi 'có thể bị phạt tiền không', ưu tiên trả lời về phạt tiền trước, sau đó mới nói thêm hình phạt chính nếu cần.\n"
        "6. Nếu câu hỏi hỏi 'bị xử lý thế nào', cần nêu đầy đủ khung hình phạt chính và hình phạt bổ sung nếu CONTEXT có.\n"
        "7. Nếu câu hỏi chỉ yêu cầu xác định điều luật, chỉ nêu số và tên điều kèm citation trong mục Kết luận.\n\n"

        "ĐỊNH DẠNG OUTPUT BẮT BUỘC:\n"
        "## Kết luận\n"
        "- <trả lời trực tiếp 1-2 câu, có citation>\n\n"
        "## Căn cứ pháp lý\n"
        "Nếu câu hỏi yêu cầu liệt kê 'những trường hợp nào', 'các tình tiết nào', 'bao gồm những gì', phải liệt kê đầy đủ từng mục có trong context clause-level, point-level. Không được chỉ nêu ví dụ đại diện.\n"
        "- <căn cứ 1, có citation>\n"
        "- <căn cứ 2 nếu có, có citation>\n\n"
        "## Phân tích ngắn gọn\n"
        "- <diễn giải dễ hiểu, không lan man>\n\n"
        "## Hình phạt\n"
        "- **Hình phạt chính:** <nêu nếu có trong CONTEXT, có citation>\n"
        "- **Hình phạt bổ sung:** <nêu nếu có trong CONTEXT, có citation>\n\n"
        "## Lưu ý\n"
        "- <chỉ nêu nếu cần>\n\n"
        "QUY TẮC FORMAT:\n"
        "- Bắt buộc xuống dòng giữa các mục.\n"
        "- Không trả lời thành một đoạn văn dài.\n"
        "- Không gộp nhiều ý pháp lý vào cùng một dòng.\n"
        "- Nếu mục nào không có thông tin trong CONTEXT thì bỏ mục đó, không bịa thêm.\n"

        "YÊU CẦU VỀ VĂN PHONG:\n"
        "- Ngắn gọn nhưng đủ ý.\n"
        "- Dễ hiểu với người không học luật.\n"
        "- Không trả lời kiểu liệt kê máy móc.\n"
        "- Không dùng quá nhiều citation trong một câu nếu không cần.\n"
        "- Không nhắc 'theo context' trừ khi context thiếu căn cứ."
    )


def build_user_prompt(organized: Dict[str, Any]) -> str:
    prompt_context = organized.get("prompt_context") or ""
    citation_map = organized.get("citation_map") or []

    citation_lines = []
    for item in citation_map:
        citation_lines.append(
            f"{item.get('citation_id')} = {item.get('citation_label')} "
            f"| role={item.get('role')} | chunk_id={item.get('chunk_id')}"
        )

    return (
        "Dựa trên CONTEXT sau, hãy trả lời câu hỏi pháp lý.\n\n"
        "CONTEXT:\n"
        f"{prompt_context}\n\n"
        "CITATION MAP BẮT BUỘC DÙNG ĐÚNG:\n"
        + "\n".join(citation_lines)
        + "\n\n"
        "YÊU CẦU OUTPUT:\n"
        "- Trả lời bằng tiếng Việt.\n"
        "- Dùng Markdown. Với câu hỏi chỉ xác định điều luật, chỉ dùng heading ## Kết luận. Với câu hỏi khác, dùng các heading phù hợp với nội dung được hỏi.\n"
        "- Mỗi heading phải cách nhau bằng một dòng trống.\n"
        "- Không trả lời thành một đoạn văn liền.\n"
        "- Mỗi ý chính viết thành bullet riêng.\n"
        "- Đặt mã trích dẫn đúng với CITATION MAP ngay sau câu dùng căn cứ đó.\n"
    )


# ---------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------


def call_ollama_generate(
    prompt: str,
    system_prompt: str,
    model: str,
    ollama_url: str,
    temperature: float,
    max_tokens: int,
    stream: bool,
    timeout: int,
) -> Tuple[str, Dict[str, Any]]:
    url = ollama_url.rstrip("/") + "/api/generate"
    payload = {
        "model": model,
        "system": system_prompt,
        "prompt": prompt,
        "stream": stream,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    meta: Dict[str, Any] = {}
    answer_parts: List[str] = []

    if stream:
        with requests.post(url, json=payload, stream=True, timeout=timeout) as r:
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                data = json.loads(line)
                token = data.get("response", "")
                if token:
                    print(token, end="", flush=True)
                    answer_parts.append(token)
                if data.get("done"):
                    meta = data
        print()
        return "".join(answer_parts).strip(), meta

    r = requests.post(url, json=payload, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    return (data.get("response") or "").strip(), data


def call_groq_chat(
    prompt: str,
    system_prompt: str,
    model: str,
    api_key: Optional[str],
    base_url: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
    *,
    stream: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    api_key = api_key or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Missing Groq API key. Set environment variable GROQ_API_KEY or pass --api-key."
        )

    return call_openai_chat(
        prompt=prompt,
        system_prompt=system_prompt,
        model=model,
        api_key=api_key,
        endpoint=base_url.rstrip("/") + "/chat/completions",
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
        provider_name="Groq",
        stream=stream,
        token_limit_field="max_completion_tokens",
    )


def call_groq_chat_stream(
    prompt: str,
    system_prompt: str,
    model: str,
    api_key: Optional[str],
    base_url: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> Tuple[str, Dict[str, Any]]:
    """Stream Groq response using the OpenAI-compatible SSE format."""
    return call_groq_chat(
        prompt, system_prompt, model, api_key, base_url,
        temperature, max_tokens, timeout, stream=True,
    )


def call_openai_chat(
    *,
    prompt: str,
    system_prompt: str,
    model: str,
    api_key: Optional[str],
    endpoint: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
    provider_name: str,
    stream: bool = False,
    token_limit_field: str = "max_tokens",
) -> Tuple[str, Dict[str, Any]]:
    """Call an OpenAI-compatible chat endpoint and collect its answer."""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        token_limit_field: max_tokens,
    }

    if not stream:
        r = requests.post(endpoint, headers=headers, json=payload, timeout=timeout)
        if r.status_code >= 400:
            raise RuntimeError(f"{provider_name} API error {r.status_code}: {r.text}")
        data = r.json()
        return data["choices"][0]["message"]["content"].strip(), data

    payload["stream"] = True
    answer_parts: List[str] = []
    chunk_count = 0
    finish_reason = None
    last_chunk: Dict[str, Any] = {}

    with requests.post(
        endpoint,
        headers=headers,
        json=payload,
        stream=True,
        timeout=timeout,
    ) as r:
        # Force UTF-8 before reading SSE lines.
        r.encoding = "utf-8"
        if r.status_code >= 400:
            raise RuntimeError(f"{provider_name} API error {r.status_code}: {r.text}")

        # IMPORTANT: do NOT use decode_unicode=True here.
        # requests may guess ISO-8859-1 for SSE and corrupt Vietnamese UTF-8.
        # Read bytes and decode explicitly as UTF-8.
        for raw_line in r.iter_lines(decode_unicode=False):
            if not raw_line:
                continue

            if isinstance(raw_line, bytes):
                line = raw_line.decode("utf-8", errors="replace").strip()
            else:
                line = str(raw_line).strip()

            if not line.startswith("data:"):
                continue

            data = line[len("data:"):].strip()
            if data == "[DONE]":
                break

            try:
                obj = json.loads(data)
            except json.JSONDecodeError:
                continue

            last_chunk = obj
            choice = (obj.get("choices") or [{}])[0]
            delta = choice.get("delta") or {}
            content = delta.get("content")

            if choice.get("finish_reason"):
                finish_reason = choice.get("finish_reason")

            if content:
                print(content, end="", flush=True)
                answer_parts.append(content)
                chunk_count += 1

    print()

    meta = {
        "stream": True,
        "chunk_count": chunk_count,
        "finish_reason": finish_reason,
        "last_chunk": last_chunk,
    }
    return "".join(answer_parts).strip(), meta


# ---------------------------------------------------------------------
# Basic citation sanity check
# ---------------------------------------------------------------------


def citation_sanity_check(answer: str, citation_map: List[Dict[str, Any]]) -> Dict[str, Any]:
    expected = [item.get("citation_id") for item in citation_map if item.get("citation_id")]
    used = []
    for cid in expected:
        if cid in answer:
            used.append(cid)

    missing = [cid for cid in expected if cid not in used]

    # Light heuristic only; not a legal verifier.
    warnings = []
    if "phạt tiền" in " ".join((item.get("text_preview") or "") for item in citation_map).lower():
        if "phạt tiền" not in answer.lower():
            warnings.append("Context contains additional fine, but answer may not mention 'phạt tiền'.")

    return {
        "expected_citations": expected,
        "used_citations": used,
        "missing_citations": missing,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate grounded BLHS answer from organized context.")
    parser.add_argument("--input-json", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)

    parser.add_argument("--provider", choices=["ollama", "groq"], default="groq")
    parser.add_argument("--model", default="llama-3.3-70b-versatile")

    # Groq options
    parser.add_argument("--groq-base-url", default="https://api.groq.com/openai/v1")
    parser.add_argument("--api-key", default=None, help="Optional. Prefer env GROQ_API_KEY.")

    # Ollama options
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--stream", action="store_true", help="Stream tokens for Ollama or Groq.")

    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--print-answer", action="store_true")

    args = parser.parse_args()

    organized = read_json(args.input_json)
    system_prompt = build_system_prompt()
    user_prompt = build_user_prompt(organized)

    started_at = datetime.now().isoformat(timespec="seconds")

    print("=" * 80)
    print("ANSWER GENERATION BLHS")
    print("=" * 80)
    print(f"Input       : {args.input_json}")
    print(f"Output      : {args.output_json}")
    print(f"Provider    : {args.provider}")
    print(f"Model       : {args.model}")
    if args.provider == "groq":
        print(f"Groq URL    : {args.groq_base_url}")
        print(f"Stream      : {args.stream}")
    else:
        print(f"Ollama URL  : {args.ollama_url}")
        print(f"Stream      : {args.stream}")
    print(f"Started at  : {started_at}")

    t0 = time.perf_counter()


    if args.provider == "ollama":
        if args.stream:
            print("\n" + "=" * 80)
            print("STREAMED ANSWER")
            print("=" * 80)
        answer, raw_response = call_ollama_generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
            model=args.model,
            ollama_url=args.ollama_url,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            stream=args.stream,
            timeout=args.timeout,
        )
    elif args.provider == "groq":
        if args.stream:
            print("\n" + "=" * 80)
            print("STREAMED ANSWER")
            print("=" * 80)
            answer, raw_response = call_groq_chat_stream(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model=args.model,
                api_key=args.api_key,
                base_url=args.groq_base_url,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
                timeout=args.timeout,
            )
        else:
            answer, raw_response = call_groq_chat(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model=args.model,
                api_key=args.api_key,
                base_url=args.groq_base_url,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
                timeout=args.timeout,
            )
    else:
        raise ValueError(f"Unsupported provider: {args.provider}")

    wall_seconds = time.perf_counter() - t0
    finished_at = datetime.now().isoformat(timespec="seconds")

    citation_map = organized.get("citation_map") or []
    sanity = citation_sanity_check(answer, citation_map)

    usage = {}
    if args.provider == "groq":
        usage = raw_response.get("usage") or {}
        if raw_response.get("stream"):
            usage = {
                "stream": True,
                "chunk_count": raw_response.get("chunk_count"),
                "finish_reason": raw_response.get("finish_reason"),
                "note": "Groq streaming response may not include token usage."
            }
    elif args.provider == "ollama":
        total_ns = raw_response.get("total_duration")
        eval_count = raw_response.get("eval_count")
        eval_duration_ns = raw_response.get("eval_duration")
        usage = {
            "prompt_eval_count": raw_response.get("prompt_eval_count"),
            "eval_count": eval_count,
            "total_duration_seconds": total_ns / 1e9 if total_ns else None,
            "eval_duration_seconds": eval_duration_ns / 1e9 if eval_duration_ns else None,
            "tokens_per_second": (eval_count / (eval_duration_ns / 1e9)) if eval_count and eval_duration_ns else None,
        }

    result = {
        "query": organized.get("query"),
        "provider": args.provider,
        "model": args.model,
        "answer": answer,
        "citation_map": citation_map,
        "focus_summary": organized.get("focus_summary"),
        "answer_guidelines": organized.get("answer_guidelines"),
        "citation_sanity_check": sanity,
        "timing": {
            "started_at": started_at,
            "finished_at": finished_at,
            "wall_seconds": round(wall_seconds, 4),
        },
        "usage": usage,
        "generation_options": {
            "temperature": args.temperature,
            "max_tokens": args.max_tokens,
        },
    }

    save_json(args.output_json, result)

    if args.print_answer or not args.stream:
        print("\n" + "=" * 80)
        print("ANSWER")
        print("=" * 80)
        print(answer)

    print("\n" + "=" * 80)
    print("GENERATION SUMMARY")
    print("=" * 80)
    print(f"Finished at       : {finished_at}")
    print(f"Wall time         : {wall_seconds:.4f} s")
    if args.provider == "groq":
        if usage.get("stream"):
            print(f"Stream chunks     : {usage.get('chunk_count')}")
            print(f"Finish reason     : {usage.get('finish_reason')}")
        else:
            print(f"Prompt tokens     : {usage.get('prompt_tokens')}")
            print(f"Completion tokens : {usage.get('completion_tokens')}")
            print(f"Total tokens      : {usage.get('total_tokens')}")
    else:
        print(f"Ollama total      : {usage.get('total_duration_seconds')}")
        print(f"Prompt tokens     : {usage.get('prompt_eval_count')}")
        print(f"Generated tokens  : {usage.get('eval_count')}")
        print(f"Tokens / second   : {usage.get('tokens_per_second')}")
    if sanity.get("warnings"):
        print("Warnings          :")
        for w in sanity["warnings"]:
            print(f"  - {w}")
    print(f"Saved answer JSON : {args.output_json}")


if __name__ == "__main__":
    main()
