from pathlib import Path
import json
import re
import time
from typing import Dict, Any, Optional

import requests


INPUT_PATH = Path("data/processed/detail/law_articles.jsonl")
OUTPUT_PATH = Path("data/processed/detail/law_articles_classified.jsonl")
CACHE_PATH = Path("data/processed/detail/article_classification_cache_ollama.json")

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b"


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {path}")

    records = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def write_jsonl(path: Path, records: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_cache(path: Path) -> dict:
    if not path.exists():
        return {}

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print(f"Cache lỗi JSON, bỏ qua cache cũ: {path}")
        return {}


def save_cache(path: Path, cache: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def normalize_text(text: Optional[str]) -> str:
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def safe_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except Exception:
        return None


def rule_classify_with_confidence(article: Dict[str, Any]) -> Dict[str, Any]:
    """
    Rule chỉ quyết định khi đủ chắc.
    Nếu không chắc thì trả need_llm=True để gọi Ollama.
    """

    title = normalize_text(article.get("title", "")).lower()
    full_title = normalize_text(article.get("full_title", "")).lower()
    text = normalize_text(article.get("text", "")).lower()

    chapter_title = normalize_text(article.get("chapter_title", "")).lower()
    section_title = normalize_text(article.get("section_title", "")).lower()
    subsection_title = normalize_text(article.get("subsection_title", "")).lower()

    article_no = safe_int(article.get("article_no"))

    crime_score = 0
    general_score = 0
    reasons = []

    # =========================
    # Very strong structure rule
    # =========================
    # BLHS 2015: các tội phạm cụ thể chủ yếu bắt đầu từ Điều 108.
    # Điều < 108 gần như là phần quy định chung.
    if article_no is not None and article_no < 108:
        general_score += 8
        reasons.append("article_no_before_108_general_part")

    # =========================
    # Strong crime signals
    # =========================
    if title.startswith("tội ") or (
        full_title.startswith("điều") and ". tội " in full_title
    ):
        crime_score += 8
        reasons.append("title_starts_with_toi")

    if "các tội" in chapter_title or "các tội" in section_title or "các tội" in subsection_title:
        crime_score += 5
        reasons.append("inside_crime_group")

    # Điều tội danh thường có mẫu "Người nào ... bị phạt"
    if re.search(r"người nào.{0,600}?(bị phạt|thì bị phạt)", text):
        crime_score += 5
        reasons.append("has_nguoi_nao_bi_phat_pattern")

    # Một số điều tội danh có thể không bắt đầu bằng "Tội", ví dụ "Buôn lậu", "Giết người".
    if article_no is not None and article_no >= 108:
        crime_score += 4
        reasons.append("article_no_from_crime_part")

    penalty_terms = [
        "phạt tù",
        "tù chung thân",
        "tử hình",
        "phạt tiền",
        "cải tạo không giam giữ",
        "cấm đảm nhiệm chức vụ",
        "cấm hành nghề",
        "tịch thu tài sản",
        "trục xuất",
        "đình chỉ hoạt động",
    ]

    if any(term in text for term in penalty_terms):
        crime_score += 2
        reasons.append("has_penalty_terms")

    # =========================
    # Strong general signals
    # =========================
    general_title_terms = [
        "nguyên tắc",
        "tuổi chịu trách nhiệm",
        "cơ sở của trách nhiệm",
        "phòng vệ chính đáng",
        "tình thế cấp thiết",
        "thời hiệu",
        "miễn trách nhiệm hình sự",
        "xóa án tích",
        "mục đích của hình phạt",
        "các hình phạt",
        "hệ thống hình phạt",
        "quyết định hình phạt",
        "án treo",
        "tha tù trước thời hạn",
        "người dưới 18 tuổi",
        "pháp nhân thương mại",
        "chuẩn bị phạm tội",
        "phạm tội chưa đạt",
        "đồng phạm",
        "che giấu tội phạm",
        "không tố giác tội phạm",
        "hiệu lực của bộ luật hình sự",
        "khái niệm tội phạm",
        "phân loại tội phạm",
        "biện pháp tư pháp",
    ]

    if any(term in title for term in general_title_terms):
        general_score += 6
        reasons.append("general_title_keyword")

    general_text_terms = [
        "hệ thống hình phạt",
        "hình phạt chính",
        "hình phạt bổ sung",
        "đối với người phạm tội",
        "đối với pháp nhân thương mại",
        "các biện pháp tư pháp",
        "thời hiệu truy cứu trách nhiệm hình sự",
        "điều kiện xóa án tích",
    ]

    if any(term in text for term in general_text_terms):
        general_score += 4
        reasons.append("general_text_keyword")

    general_chapter_terms = [
        "những quy định chung",
        "điều khoản cơ bản",
        "hiệu lực",
        "hình phạt",
        "biện pháp tư pháp",
        "quyết định hình phạt",
        "xóa án tích",
        "người dưới 18 tuổi",
        "pháp nhân thương mại",
    ]

    if any(term in chapter_title for term in general_chapter_terms):
        general_score += 3
        reasons.append("inside_general_chapter")

    # =========================
    # Decision policy
    # =========================
    if crime_score >= 8 and crime_score - general_score >= 3:
        return {
            "label": "crime_article",
            "confidence": "high",
            "need_llm": False,
            "crime_score": crime_score,
            "general_score": general_score,
            "reasons": reasons,
        }

    if general_score >= 8 and general_score - crime_score >= 3:
        return {
            "label": "general_article",
            "confidence": "high",
            "need_llm": False,
            "crime_score": crime_score,
            "general_score": general_score,
            "reasons": reasons,
        }

    return {
        "label": "unknown",
        "confidence": "low",
        "need_llm": True,
        "crime_score": crime_score,
        "general_score": general_score,
        "reasons": reasons,
    }


def build_prompt(article: Dict[str, Any]) -> str:
    article_no = article.get("article_no")
    title = normalize_text(article.get("title", ""))
    full_title = normalize_text(article.get("full_title", ""))
    chapter_title = normalize_text(article.get("chapter_title", ""))
    section_title = normalize_text(article.get("section_title", ""))
    text = normalize_text(article.get("text", ""))

    text_excerpt = text[:2200]

    return f"""
Bạn là chuyên gia xử lý văn bản Bộ luật Hình sự Việt Nam.

Hãy phân loại điều luật sau thành đúng 1 trong 2 nhãn:

- general_article: điều luật quy định chung, nguyên tắc, khái niệm, điều kiện, hiệu lực, tuổi chịu trách nhiệm hình sự, hệ thống hình phạt, quyết định hình phạt, xóa án tích, người dưới 18 tuổi, pháp nhân thương mại, biện pháp tư pháp. Không phải một tội danh cụ thể.

- crime_article: điều luật quy định một tội danh cụ thể, thường mô tả hành vi phạm tội và khung hình phạt. Ví dụ: Tội trộm cắp tài sản, Tội cướp tài sản, Buôn lậu, Giết người.

Chỉ trả về JSON hợp lệ, không markdown, không giải thích ngoài JSON.

Schema:
{{
  "article_type": "general_article" hoặc "crime_article",
  "confidence": "high" hoặc "medium" hoặc "low",
  "reason": "lý do rất ngắn"
}}

Ví dụ:
Điều 12. Tuổi chịu trách nhiệm hình sự -> general_article
Điều 32. Các hình phạt đối với người phạm tội -> general_article
Điều 168. Tội cướp tài sản -> crime_article
Điều 188. Buôn lậu -> crime_article

Thông tin điều luật:
article_no: {article_no}
full_title: {full_title}
title: {title}
chapter_title: {chapter_title}
section_title: {section_title}

Nội dung rút gọn:
{text_excerpt}
""".strip()


def parse_llm_json(text: str) -> Dict[str, Any]:
    text = text.strip()

    text = re.sub(r"^```json", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"^```", "", text).strip()
    text = re.sub(r"```$", "", text).strip()

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Không tìm thấy JSON trong response: {text}")

    data = json.loads(match.group(0))

    article_type = data.get("article_type")
    if article_type not in ["general_article", "crime_article"]:
        raise ValueError(f"article_type không hợp lệ: {article_type}")

    confidence = data.get("confidence", "medium")
    if confidence not in ["high", "medium", "low"]:
        confidence = "medium"

    return {
        "article_type": article_type,
        "confidence": confidence,
        "reason": data.get("reason", ""),
    }


def call_ollama(prompt: str, timeout: int = 180) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0,
            "num_ctx": 4096,
        },
    }

    response = requests.post(OLLAMA_URL, json=payload, timeout=timeout)
    response.raise_for_status()

    data = response.json()
    return data.get("response", "").strip()


def classify_with_ollama(
    article: Dict[str, Any],
    max_retries: int = 3,
    sleep_seconds: float = 1.5,
) -> Dict[str, Any]:
    prompt = build_prompt(article)

    for attempt in range(1, max_retries + 1):
        try:
            raw_response = call_ollama(prompt)
            result = parse_llm_json(raw_response)

            return {
                "label": result["article_type"],
                "confidence": result["confidence"],
                "need_llm": True,
                "source": "ollama",
                "reason": result["reason"],
            }

        except Exception as e:
            print(
                f"[Ollama error] attempt={attempt}/{max_retries} "
                f"article={article.get('article_no')} error={e}"
            )

            if attempt < max_retries:
                time.sleep(sleep_seconds * attempt)

    # Fallback an toàn nếu Ollama lỗi.
    article_no = safe_int(article.get("article_no"))
    if article_no is not None and article_no >= 108:
        fallback_label = "crime_article"
    else:
        fallback_label = "general_article"

    return {
        "label": fallback_label,
        "confidence": "low",
        "need_llm": True,
        "source": "fallback_after_ollama_error",
        "reason": "Ollama failed after retries; fallback by article_no",
    }


def classify_article(
    article: Dict[str, Any],
    cache: Dict[str, Any],
) -> Dict[str, Any]:
    article_id = article.get("article_id")
    cache_key = article_id or f"ARTICLE_{article.get('article_no')}"

    if cache_key in cache:
        cached = cache[cache_key]
        return {
            "article_type": cached["article_type"],
            "classification_confidence": cached.get("classification_confidence", "unknown"),
            "classification_source": cached.get("classification_source", "cache"),
            "classification_reason": cached.get("classification_reason", ""),
            "crime_score": cached.get("crime_score"),
            "general_score": cached.get("general_score"),
            "rule_reasons": cached.get("rule_reasons", []),
        }

    rule_result = rule_classify_with_confidence(article)

    if not rule_result["need_llm"]:
        final = {
            "article_type": rule_result["label"],
            "classification_confidence": rule_result["confidence"],
            "classification_source": "rule",
            "classification_reason": ", ".join(rule_result["reasons"]),
            "crime_score": rule_result["crime_score"],
            "general_score": rule_result["general_score"],
            "rule_reasons": rule_result["reasons"],
        }
    else:
        llm_result = classify_with_ollama(article)

        final = {
            "article_type": llm_result["label"],
            "classification_confidence": llm_result["confidence"],
            "classification_source": llm_result["source"],
            "classification_reason": llm_result["reason"],
            "crime_score": rule_result["crime_score"],
            "general_score": rule_result["general_score"],
            "rule_reasons": rule_result["reasons"],
        }

    cache[cache_key] = final
    return final


def check_ollama_available():
    try:
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": "Trả lời đúng một từ: OK",
            "stream": False,
            "options": {"temperature": 0},
        }
        response = requests.post(OLLAMA_URL, json=payload, timeout=60)
        response.raise_for_status()
        print(f"Ollama OK. Model: {OLLAMA_MODEL}")
    except Exception as e:
        raise RuntimeError(
            f"Không gọi được Ollama tại {OLLAMA_URL} với model {OLLAMA_MODEL}. "
            f"Hãy kiểm tra: ollama list, ollama pull {OLLAMA_MODEL}. Lỗi: {e}"
        )


def main():
    check_ollama_available()

    articles = read_jsonl(INPUT_PATH)
    cache = load_cache(CACHE_PATH)

    classified_articles = []

    total = len(articles)
    ollama_count = 0
    rule_count = 0
    cache_count = 0

    for idx, article in enumerate(articles, start=1):
        cache_key = article.get("article_id") or f"ARTICLE_{article.get('article_no')}"
        before_in_cache = cache_key in cache

        classification = classify_article(article, cache)

        if before_in_cache:
            cache_count += 1
        elif classification["classification_source"] == "rule":
            rule_count += 1
        else:
            ollama_count += 1
            # CPU local nên nghỉ rất nhẹ để tránh nghẽn.
            time.sleep(0.1)

        article.update(classification)
        classified_articles.append(article)

        print(
            f"[{idx}/{total}] Điều {article.get('article_no')} "
            f"-> {article['article_type']} "
            f"({article['classification_source']}, {article['classification_confidence']})"
        )

        if idx % 20 == 0:
            save_cache(CACHE_PATH, cache)

    write_jsonl(OUTPUT_PATH, classified_articles)
    save_cache(CACHE_PATH, cache)

    crime_count = sum(
        1 for a in classified_articles
        if a.get("article_type") == "crime_article"
    )
    general_count = sum(
        1 for a in classified_articles
        if a.get("article_type") == "general_article"
    )

    print("\nDone.")
    print(f"Input : {INPUT_PATH}")
    print(f"Output: {OUTPUT_PATH}")
    print(f"Cache : {CACHE_PATH}")
    print(f"Total articles   : {total}")
    print(f"Crime articles   : {crime_count}")
    print(f"General articles : {general_count}")
    print(f"Rule classified  : {rule_count}")
    print(f"Ollama classified: {ollama_count}")
    print(f"Cache reused     : {cache_count}")


if __name__ == "__main__":
    main()