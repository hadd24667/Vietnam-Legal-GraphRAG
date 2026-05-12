"""
Extract penalties from Vietnamese Criminal Code structured JSONL files.

Pipeline design (final):
  1. Clause-level extraction is the main extraction path.
     - Extract PenaltyFrame from crime clauses.
     - Extract AdditionalPenalty from additional-punishment clauses.

  2. Point-level extraction is ONLY used for PenaltyType catalog.
     - Only extract points from Article 32, Article 33, Article 98.
     - Do NOT extract penalty frames from crime-article points.

  3. Crime-article points are reserved for circumstance/condition extraction.

Input:
  - data/processed/detail/law_clauses.jsonl
  - data/processed/detail/law_points.jsonl

Output:
  - data/processed/detail/penalty/law_clauses_with_penalties.jsonl
  - data/processed/detail/penalty/law_points_with_penalties.jsonl
  - data/processed/detail/penalty/penalty_nodes.jsonl
  - data/processed/detail/penalty/penalty_edges.jsonl
  - data/processed/detail/penalty/penalty_review_suspects.jsonl

Schema:
  - Keys are English.
  - Legal labels/text are Vietnamese.
  - Supports multiple penalties per clause.
  - Keeps raw penalty_text for traceability.

Author: Legal GraphRAG pipeline
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


# ============================================================
# Default paths
# ============================================================

DEFAULT_CLAUSES_INPUT = "data/processed/detail/law_clauses.jsonl"
DEFAULT_POINTS_INPUT = "data/processed/detail/law_points.jsonl"
DEFAULT_OUTPUT_DIR = "data/processed/detail/penalty"

CATALOG_ARTICLES = {"32", "33", "98"}


# ============================================================
# Penalty labels
# ============================================================

PENALTY_LABELS_VI = {
    "imprisonment": "Phạt tù có thời hạn",
    "fine": "Phạt tiền",
    "non_custodial_reform": "Cải tạo không giam giữ",
    "life_imprisonment": "Tù chung thân",
    "death_penalty": "Tử hình",
    "corporate_suspension": "Đình chỉ hoạt động của pháp nhân thương mại",
    "prohibition": "Cấm đảm nhiệm chức vụ, cấm hành nghề hoặc công việc/lĩnh vực nhất định",
    "confiscation": "Tịch thu tài sản",
    "probation": "Quản chế",
    "warning": "Cảnh cáo",
    "expulsion": "Trục xuất",
    "deprivation_of_citizen_rights": "Tước một số quyền công dân",
    "unknown": "Không xác định",
}

PRIMARY_TYPES = {
    "imprisonment",
    "fine",
    "non_custodial_reform",
    "life_imprisonment",
    "death_penalty",
    "corporate_suspension",
    "warning",
    "expulsion",
}

ADDITIONAL_TYPES = {
    "prohibition",
    "confiscation",
    "probation",
    "deprivation_of_citizen_rights",
}


# ============================================================
# Regex anchors from statistical analysis
# ============================================================
# These are span detectors for penalty frames / additional penalties.
# They are used mainly on clauses. They should remain fairly strict
# to avoid matching conditions such as "thiệt hại tài sản từ ... đến ...".
# ============================================================

ANCHOR_PATTERNS: Sequence[str] = [
    # Imprisonment - standard:
    # "thì bị phạt tù từ 02 năm đến 07 năm"
    # "phạt tù từ 06 tháng đến 03 năm"
    # "bị phạt tù từ 01 năm đến 05 năm"
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tù\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Imprisonment - missing min unit:
    # "thì bị phạt tù từ 10 đến 15 năm"
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tù\s+từ\s+\d+\s+đến\s+\d+\s*(?:tháng|năm)",

    # Imprisonment - missing "phạt":
    # "thì bị tù từ 05 năm đến 10 năm"
    r"(?:thì\s+)?bị\s+tù\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Imprisonment - OCR/crawl typo:
    # "thì bị phạt từ từ 03 năm đến 07 năm"
    r"(?:thì\s+)?bị\s+phạt\s+từ\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Imprisonment - typo:
    # "thì phạt tù từ 02 năm đến 07 năm"
    r"(?:thì\s+)?phạt\s+tù\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Imprisonment - typo:
    # "thì bị phạt từ tù 12 năm đến 20 năm"
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+từ\s+tù\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Imprisonment - typo:
    # "thì bị phạt tù 02 năm đến 07 năm"
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tù\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Fine:
    # "thì bị phạt tiền từ 10.000.000 đồng đến 50.000.000 đồng"
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tiền\s+từ\s+\d{1,3}(?:\.\d{3})+\s*đồng\s+đến\s+\d{1,3}(?:\.\d{3})+\s*đồng",

    # Non-custodial reform:
    # "phạt cải tạo không giam giữ đến 03 năm"
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+cải\s+tạo\s+không\s+giam\s+giữ\s+đến\s+\d+\s*(?:tháng|năm)",

    # Life imprisonment
    r"tù\s+chung\s+thân",

    # Death penalty
    r"tử\s+hình",

    # Prohibition:
    # "cấm đảm nhiệm chức vụ, cấm hành nghề ... từ 01 năm đến 05 năm"
    r"cấm\s+[^.;:]{0,180}?\s+(?:là\s+)?từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Confiscation of property - additional penalty.
    # Avoids judicial measure "tịch thu vật, tiền..."
    r"tịch\s+thu\s+(?:một\s+phần\s+hoặc\s+toàn\s+bộ\s+tài\s+sản|tài\s+sản)",

    # Corporate suspension - fixed term
    r"đình\s+chỉ\s+hoạt\s+động\s+(?:có\s+thời\s+hạn\s+)?(?:là\s+)?từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # Corporate suspension - permanent
    r"đình\s+chỉ\s+hoạt\s+động\s+vĩnh\s+viễn",
    r"đình\s+chỉ\s+vĩnh\s+viễn\s+toàn\s+bộ\s+hoạt\s+động",

    # Probation - additional penalty
    r"(?:người\s+phạm\s+tội\s+còn\s+có\s+thể\s+)?bị\s+phạt\s+quản\s+chế\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",
]

COMPILED_ANCHORS = [re.compile(pattern, re.IGNORECASE) for pattern in ANCHOR_PATTERNS]


# ============================================================
# Bare PenaltyType catalog patterns
# ============================================================
# Only used on points of Article 32, Article 33, Article 98.
# These are not penalty frames; they are catalog definitions.
# ============================================================

ITEM_PREFIX_RE = re.compile(r"^\s*(?:\d+\.\s*)?(?:[a-zđ]\)\s*)?", re.IGNORECASE)
TRAILING_PUNCT_RE = re.compile(r"[\s.;:]+$")

BARE_PENALTY_PATTERNS: Sequence[Tuple[str, str]] = [
    ("warning", r"cảnh\s+cáo"),
    ("fine", r"phạt\s+tiền(?:,\s*khi\s+không\s+áp\s+dụng\s+là\s+hình\s+phạt\s+chính)?"),
    ("non_custodial_reform", r"(?:phạt\s+)?cải\s+tạo\s+không\s+giam\s+giữ"),
    ("expulsion", r"trục\s+xuất(?:,\s*khi\s+không\s+áp\s+dụng\s+là\s+hình\s+phạt\s+chính)?"),
    ("imprisonment", r"tù\s+có\s+thời\s+hạn"),
    ("life_imprisonment", r"tù\s+chung\s+thân"),
    ("death_penalty", r"tử\s+hình"),

    ("prohibition", r"cấm\s+đảm\s+nhiệm\s+chức\s+vụ(?:,\s*cấm\s+hành\s+nghề)?(?:\s+hoặc\s+làm\s+công\s+việc\s+nhất\s+định)?"),
    ("prohibition", r"cấm\s+hành\s+nghề(?:\s+hoặc\s+làm\s+công\s+việc\s+nhất\s+định)?"),
    ("prohibition", r"cấm\s+cư\s+trú"),
    ("probation", r"quản\s+chế"),
    ("confiscation", r"tịch\s+thu\s+tài\s+sản"),
    ("deprivation_of_citizen_rights", r"tước\s+một\s+số\s+quyền\s+công\s+dân"),

    ("corporate_suspension", r"đình\s+chỉ\s+hoạt\s+động\s+có\s+thời\s+hạn"),
    ("corporate_suspension", r"đình\s+chỉ\s+hoạt\s+động\s+vĩnh\s+viễn"),
    ("corporate_suspension", r"đình\s+chỉ\s+vĩnh\s+viễn\s+toàn\s+bộ\s+hoạt\s+động"),

    ("prohibition", r"cấm\s+kinh\s+doanh(?:,\s*cấm\s+hoạt\s+động\s+trong\s+một\s+số\s+lĩnh\s+vực\s+nhất\s+định)?"),
    ("prohibition", r"cấm\s+hoạt\s+động\s+trong\s+một\s+số\s+lĩnh\s+vực\s+nhất\s+định"),
    ("prohibition", r"cấm\s+huy\s+động\s+vốn"),

    # Article 81 lists concrete forms of capital-mobilization ban.
    ("prohibition", r"cấm\s+vay\s+vốn\s+ngân\s+hàng,\s*tổ\s+chức\s+tín\s+dụng\s+hoặc\s+các\s+quỹ\s+đầu\s+tư"),
    ("prohibition", r"cấm\s+phát\s+hành,\s*chào\s+bán\s+chứng\s+k\s*hoán"),
    ("prohibition", r"cấm\s+huy\s+động\s+vốn\s+khách\s+hàng"),
    ("prohibition", r"cấm\s+liên\s+doanh,\s*liên\s+kết\s+trong\s+và\s+ngoài\s+nước"),
    ("prohibition", r"cấm\s+hình\s+thành\s+quỹ\s+tín\s+thác\s+bất\s+động\s+sản"),
]

COMPILED_BARE_PENALTIES = [
    (penalty_type, re.compile(rf"^(?:{pattern})$", re.IGNORECASE))
    for penalty_type, pattern in BARE_PENALTY_PATTERNS
]


SUSPECT_WORDS = re.compile(
    r"phạt|tù|tiền|cải\s+tạo|chung\s+thân|tử\s+hình|"
    r"cấm|tước|tịch\s+thu|đình\s+chỉ|quản\s+chế|trục\s+xuất|cảnh\s+cáo",
    re.IGNORECASE,
)

NOISE_HINTS = re.compile(
    r"khung\s+hình\s+phạt|miễn\s+hình\s+phạt|giảm\s+hình\s+phạt|"
    r"xóa\s+án\s+tích|thời\s+hiệu|quyết\s+định\s+hình\s+phạt|"
    r"tổng\s+hợp\s+hình\s+phạt|chấp\s+hành\s+hình\s+phạt|"
    r"trị\s+giá|thiệt\s+hại|số\s+tiền|tiền,\s*tài\s+sản|"
    r"của\s+hối\s+lộ|thu\s+lợi\s+bất\s+chính|"
    r"tịch\s+thu\s+vật|tịch\s+thu\s+sung|tịch\s+thu\s+tiêu\s+hủy|"
    r"đã\s+bị\s+xử\s+phạt\s+vi\s+phạm\s+hành\s+chính",
    re.IGNORECASE,
)


# ============================================================
# Parsing regexes
# ============================================================

MONEY_RANGE_RE = re.compile(
    r"từ\s+(?P<min>\d{1,3}(?:\.\d{3})+)\s*đồng\s+đến\s+(?P<max>\d{1,3}(?:\.\d{3})+)\s*đồng",
    re.IGNORECASE,
)

DURATION_RANGE_RE = re.compile(
    r"(?:từ\s+)?(?P<min_value>\d+)\s*(?P<min_unit>tháng|năm)?\s+đến\s+(?P<max_value>\d+)\s*(?P<max_unit>tháng|năm)",
    re.IGNORECASE,
)

DURATION_MAX_RE = re.compile(
    r"đến\s+(?P<max_value>\d+)\s*(?P<max_unit>tháng|năm)",
    re.IGNORECASE,
)


# ============================================================
# Data structures
# ============================================================

@dataclass
class Penalty:
    penalty_id: str
    penalty_node_kind: str  # catalog_type | penalty_frame | additional_penalty
    penalty_type: str
    penalty_label: str
    penalty_text: str

    penalty_min: Optional[str]
    penalty_max: Optional[str]
    penalty_min_value: Optional[int]
    penalty_min_unit: Optional[str]
    penalty_max_value: Optional[int]
    penalty_max_unit: Optional[str]

    money_min_value: Optional[int]
    money_max_value: Optional[int]

    is_primary: bool
    is_additional: bool

    source_level: str
    article_no: Optional[Any]
    clause_no: Optional[Any]
    point_no: Optional[Any]

    span_start: int
    span_end: int
    extract_method: str = "rule_based"
    confidence: float = 1.0


# ============================================================
# Basic utilities
# ============================================================

def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_matching(text: str) -> str:
    return normalize_space(text).lower()


def normalize_number_text(value: str) -> str:
    try:
        return str(int(value))
    except ValueError:
        return value.lstrip("0") or "0"


def parse_money_to_int(value: str) -> int:
    digits = re.sub(r"\D", "", value)
    return int(digits) if digits else 0


def make_money_text(value: str) -> str:
    raw = value.strip()
    if not raw.endswith("đồng"):
        raw = f"{raw} đồng"
    return raw


def make_duration_text(value: Optional[str], unit: Optional[str]) -> Optional[str]:
    if value is None or unit is None:
        return None
    return f"{normalize_number_text(value)} {unit.lower()}"


def duration_unit_en(unit_vi: Optional[str]) -> Optional[str]:
    if unit_vi is None:
        return None
    unit_vi = unit_vi.lower().strip()
    if unit_vi == "tháng":
        return "month"
    if unit_vi == "năm":
        return "year"
    if unit_vi == "ngày":
        return "day"
    return unit_vi


def stable_hash(parts: Sequence[Any], length: int = 16) -> str:
    raw = "|".join("" if part is None else str(part) for part in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]


def make_penalty_type_id(penalty_type: str) -> str:
    """
    Deterministic ID for catalog-level PenaltyType.
    This prevents duplicated catalog nodes such as multiple 'fine' nodes.
    """
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", penalty_type.upper()).strip("_")
    return f"PENALTY_TYPE_{cleaned}"


def get_source_id(record: Dict[str, Any], source_level: str) -> str:
    for key in ("id", "clause_id", "point_id", "chunk_id"):
        if record.get(key):
            return str(record[key])

    article_no = record.get("article_no")
    clause_no = record.get("clause_no")
    point_no = record.get("point_no")
    text = record.get("text", "")
    suffix = stable_hash([source_level, article_no, clause_no, point_no, text], length=10)

    if source_level == "point":
        return f"article_{article_no}_clause_{clause_no}_point_{point_no}_{suffix}"
    return f"article_{article_no}_clause_{clause_no}_{suffix}"


def is_catalog_article(record: Dict[str, Any]) -> bool:
    return str(record.get("article_no") or "") in CATALOG_ARTICLES


def should_extract_penalty_from_point(record: Dict[str, Any]) -> bool:
    """Point-level penalty extraction is allowed only for PenaltyType catalog."""
    return is_catalog_article(record)


# ============================================================
# Bare catalog detection
# ============================================================

def is_bare_catalog_span(record: Dict[str, Any], span_text: str) -> bool:
    article_no = str(record.get("article_no") or "")
    text = normalize_for_matching(record.get("text", "") or "")
    penalty_text = normalize_for_matching(span_text)

    if article_no not in CATALOG_ARTICLES:
        return False

    stripped = strip_item_marker(text)
    stripped = TRAILING_PUNCT_RE.sub("", stripped).strip()

    return stripped == penalty_text


def is_bare_catalog_record(record: Dict[str, Any], penalty: "Penalty") -> bool:
    article_no = str(record.get("article_no") or "")
    text = normalize_for_matching(record.get("text", "") or "")
    penalty_text = normalize_for_matching(penalty.penalty_text)

    if article_no not in CATALOG_ARTICLES:
        return False

    stripped = strip_item_marker(text)
    stripped = TRAILING_PUNCT_RE.sub("", stripped).strip()

    return stripped == penalty_text

def strip_item_marker(text: str) -> str:
    stripped = ITEM_PREFIX_RE.sub("", normalize_for_matching(text), count=1)
    stripped = TRAILING_PUNCT_RE.sub("", stripped)
    return stripped.strip()


def detect_bare_penalty_span(text: str) -> Optional[Tuple[int, int, str]]:
    """Detect short PenaltyType catalog item.

    Conservative by design:
    - Matches only if the whole marker-stripped text is a known penalty name.
    - Avoids long condition points.
    """
    normalized = normalize_for_matching(text)
    candidate = strip_item_marker(normalized)

    if not candidate or len(candidate) > 220:
        return None

    if re.search(
        r"\b(thì|nếu|trường\s+hợp|đối\s+với|đã\s+bị|"
        r"không\s+tổng\s+hợp|được\s+áp\s+dụng\s+khi|"
        r"tòa\s+án\s+quyết\s+định)\b",
        candidate,
    ):
        return None

    for _penalty_type, regex in COMPILED_BARE_PENALTIES:
        if regex.fullmatch(candidate):
            start = normalized.find(candidate)
            if start < 0:
                start = 0
            return (start, start + len(candidate), candidate)

    return None


# ============================================================
# Span detection
# ============================================================

def detect_clause_penalty_spans(text: str) -> List[Tuple[int, int, str]]:
    """Detect penalty spans from a clause.

    Clause-level extraction is the main extraction path.
    """
    normalized = normalize_for_matching(text)
    spans: List[Tuple[int, int, str]] = []

    for regex in COMPILED_ANCHORS:
        for match in regex.finditer(normalized):
            spans.append((match.start(), match.end(), match.group()))

    spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))

    kept: List[Tuple[int, int, str]] = []
    occupied_until = -1
    for start, end, value in spans:
        if start >= occupied_until:
            kept.append((start, end, value))
            occupied_until = end

    return kept


def detect_point_catalog_penalty_spans(record: Dict[str, Any]) -> List[Tuple[int, int, str]]:
    """Detect PenaltyType catalog from points only in Articles 32, 33, 98."""
    if not should_extract_penalty_from_point(record):
        return []

    bare = detect_bare_penalty_span(record.get("text", "") or "")
    return [bare] if bare is not None else []


def detect_penalty_spans(record: Dict[str, Any], source_level: str) -> List[Tuple[int, int, str]]:
    if source_level == "clause":
        # Catalog articles:
        # - Article 32, 33: catalog is listed in points a,b,c...
        #   Clause text like "Hình phạt chính bao gồm:" should not create penalty frame.
        # - Article 98: catalog items are parsed as clauses 1,2,3,4.
        if is_catalog_article(record):
            bare = detect_bare_penalty_span(record.get("text", "") or "")
            return [bare] if bare is not None else []

        return detect_clause_penalty_spans(record.get("text", "") or "")

    if source_level == "point":
        return detect_point_catalog_penalty_spans(record)

    return []


# ============================================================
# Penalty classification
# ============================================================

def classify_penalty_type(span: str) -> str:
    text = normalize_for_matching(span)

    if "cảnh cáo" in text:
        return "warning"
    if "trục xuất" in text:
        return "expulsion"
    if "tử hình" in text:
        return "death_penalty"
    if "tù chung thân" in text:
        return "life_imprisonment"
    if "tù có thời hạn" in text:
        return "imprisonment"
    if "phạt tiền" in text:
        return "fine"
    if "cải tạo không giam giữ" in text:
        return "non_custodial_reform"
    if "đình chỉ" in text:
        return "corporate_suspension"
    if "tịch thu" in text:
        return "confiscation"
    if "quản chế" in text:
        return "probation"
    if "tước" in text and "quyền công dân" in text:
        return "deprivation_of_citizen_rights"
    if "cấm" in text:
        return "prohibition"
    if "phạt tù" in text or "bị tù" in text or "phạt từ từ" in text or "phạt từ tù" in text:
        return "imprisonment"

    return "unknown"


# ============================================================
# Min/max parsing
# ============================================================

def parse_range(span: str, penalty_type: str) -> Dict[str, Optional[Any]]:
    text = normalize_for_matching(span)

    result: Dict[str, Optional[Any]] = {
        "penalty_min": None,
        "penalty_max": None,
        "penalty_min_value": None,
        "penalty_min_unit": None,
        "penalty_max_value": None,
        "penalty_max_unit": None,
        "money_min_value": None,
        "money_max_value": None,
    }

    if penalty_type == "fine":
        match = MONEY_RANGE_RE.search(text)
        if match:
            min_raw = match.group("min")
            max_raw = match.group("max")
            result["penalty_min"] = make_money_text(min_raw)
            result["penalty_max"] = make_money_text(max_raw)
            result["money_min_value"] = parse_money_to_int(min_raw)
            result["money_max_value"] = parse_money_to_int(max_raw)
            result["penalty_min_unit"] = "vnd"
            result["penalty_max_unit"] = "vnd"
        return result

    match = DURATION_RANGE_RE.search(text)
    if match:
        min_value = match.group("min_value")
        min_unit = match.group("min_unit")
        max_value = match.group("max_value")
        max_unit = match.group("max_unit")

        # For "từ 10 đến 15 năm", infer min unit from max unit.
        if min_unit is None:
            min_unit = max_unit

        result["penalty_min"] = make_duration_text(min_value, min_unit)
        result["penalty_max"] = make_duration_text(max_value, max_unit)
        result["penalty_min_value"] = int(normalize_number_text(min_value))
        result["penalty_max_value"] = int(normalize_number_text(max_value))
        result["penalty_min_unit"] = duration_unit_en(min_unit)
        result["penalty_max_unit"] = duration_unit_en(max_unit)
        return result

    match = DURATION_MAX_RE.search(text)
    if match:
        max_value = match.group("max_value")
        max_unit = match.group("max_unit")
        result["penalty_max"] = make_duration_text(max_value, max_unit)
        result["penalty_max_value"] = int(normalize_number_text(max_value))
        result["penalty_max_unit"] = duration_unit_en(max_unit)
        return result

    return result


# ============================================================
# Role and node-kind inference
# ============================================================

def infer_penalty_role(
    record: Dict[str, Any],
    source_level: str,
    penalty_type: str,
    span_start: int,
    span_end: int,
) -> Tuple[bool, bool]:
    article_no = str(record.get("article_no") or "")
    clause_no = str(record.get("clause_no") or "")
    text = normalize_for_matching(record.get("text", "") or "")
    context = text[max(0, span_start - 100): min(len(text), span_end + 80)]

    # Catalog of penalties for individuals.
    if article_no == "32":
        if clause_no == "1":
            return True, False
        if clause_no == "2":
            return False, True

    # Catalog of penalties for commercial legal persons.
    if article_no == "33":
        if clause_no == "1":
            return True, False
        if clause_no == "2":
            return False, True

    # Catalog for people under 18.
    if article_no == "98":
        return True, False

    if "hình phạt bổ sung" in context or "còn có thể" in context or "khi không áp dụng là hình phạt chính" in context:
        return False, True

    if penalty_type in ADDITIONAL_TYPES:
        return False, True

    if penalty_type in PRIMARY_TYPES:
        return True, False

    return False, False


def infer_penalty_node_kind(record: Dict[str, Any], penalty: "Penalty") -> str:
    if is_bare_catalog_record(record, penalty):
        return "catalog_type"

    if penalty.is_additional:
        return "additional_penalty"

    return "penalty_frame"


def infer_penalty_relation(record: Dict[str, Any], penalty: "Penalty") -> str:
    if penalty.penalty_node_kind == "catalog_type":
        return "DEFINES_PENALTY_TYPE"
    if penalty.penalty_node_kind == "additional_penalty":
        return "HAS_ADDITIONAL_PENALTY"
    return "HAS_PENALTY_FRAME"


def infer_target_type(penalty: "Penalty") -> str:
    if penalty.penalty_node_kind == "catalog_type":
        return "PenaltyType"
    if penalty.penalty_node_kind == "additional_penalty":
        return "AdditionalPenalty"
    return "PenaltyFrame"


# ============================================================
# Build penalty object
# ============================================================

def build_penalty(
    record: Dict[str, Any],
    source_level: str,
    span_start: int,
    span_end: int,
    span_text: str,
    span_index: int,
) -> Penalty:
    penalty_type = classify_penalty_type(span_text)
    parsed = parse_range(span_text, penalty_type)

    article_no = record.get("article_no")
    clause_no = record.get("clause_no")
    point_no = record.get("point_no")
    source_id = get_source_id(record, source_level)

    is_primary, is_additional = infer_penalty_role(
        record=record,
        source_level=source_level,
        penalty_type=penalty_type,
        span_start=span_start,
        span_end=span_end,
    )

    if is_bare_catalog_span(record, span_text):
        penalty_node_kind = "catalog_type"
        penalty_id = make_penalty_type_id(penalty_type)
    elif is_additional:
        penalty_node_kind = "additional_penalty"
        temp_id = stable_hash([source_id, span_index, penalty_type, span_text])
        penalty_id = f"penalty_{temp_id}"
    else:
        penalty_node_kind = "penalty_frame"
        temp_id = stable_hash([source_id, span_index, penalty_type, span_text])
        penalty_id = f"penalty_{temp_id}"

    penalty = Penalty(
        penalty_id=penalty_id,
        penalty_node_kind=penalty_node_kind,
        penalty_type=penalty_type,
        penalty_label=PENALTY_LABELS_VI.get(penalty_type, PENALTY_LABELS_VI["unknown"]),
        penalty_text=span_text,
        penalty_min=parsed["penalty_min"],
        penalty_max=parsed["penalty_max"],
        penalty_min_value=parsed["penalty_min_value"],
        penalty_min_unit=parsed["penalty_min_unit"],
        penalty_max_value=parsed["penalty_max_value"],
        penalty_max_unit=parsed["penalty_max_unit"],
        money_min_value=parsed["money_min_value"],
        money_max_value=parsed["money_max_value"],
        is_primary=is_primary,
        is_additional=is_additional,
        source_level=source_level,
        article_no=article_no,
        clause_no=clause_no,
        point_no=point_no,
        span_start=span_start,
        span_end=span_end,
    )

    return penalty


def extract_penalties_from_record(record: Dict[str, Any], source_level: str) -> List[Penalty]:
    spans = detect_penalty_spans(record, source_level)

    penalties: List[Penalty] = []
    for index, (start, end, span_text) in enumerate(spans):
        penalties.append(
            build_penalty(
                record=record,
                source_level=source_level,
                span_start=start,
                span_end=end,
                span_text=span_text,
                span_index=index,
            )
        )

    return penalties


# ============================================================
# JSONL helpers
# ============================================================

def read_jsonl(path: Path) -> Iterable[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        for line_no, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_no}: {exc}") from exc


def write_jsonl(path: Path, records: Iterable[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


# ============================================================
# Enrichment and review logic
# ============================================================

def enrich_record(record: Dict[str, Any], penalties: List[Penalty]) -> Dict[str, Any]:
    enriched = dict(record)
    penalty_dicts = [asdict(p) for p in penalties]

    enriched["has_penalty"] = bool(penalty_dicts)
    enriched["penalties"] = penalty_dicts

    primary = next(
        (p for p in penalty_dicts if p.get("is_primary")),
        penalty_dicts[0] if penalty_dicts else None,
    )

    if primary:
        enriched["penalty_type"] = primary["penalty_type"]
        enriched["penalty_label"] = primary["penalty_label"]
        enriched["penalty_min"] = primary["penalty_min"]
        enriched["penalty_max"] = primary["penalty_max"]
        enriched["penalty_text"] = primary["penalty_text"]
        enriched["penalty_node_kind"] = primary["penalty_node_kind"]
    else:
        enriched["penalty_type"] = None
        enriched["penalty_label"] = None
        enriched["penalty_min"] = None
        enriched["penalty_max"] = None
        enriched["penalty_text"] = None
        enriched["penalty_node_kind"] = None

    return enriched


def should_review(record: Dict[str, Any], penalties: List[Penalty], source_level: str) -> bool:
    """Flag suspicious records with penalty-like words but no extracted penalty.

    Important:
    - For points outside Article 32/33/98, no penalty extraction is expected.
      These are mostly circumstances/conditions, so they should not pollute
      the penalty review file.
    """
    if penalties:
        return False

    if source_level == "point" and not should_extract_penalty_from_point(record):
        return False

    text = record.get("text", "") or ""
    if not SUSPECT_WORDS.search(text):
        return False

    return True


def review_reason(record: Dict[str, Any], source_level: str) -> str:
    if source_level == "point" and should_extract_penalty_from_point(record):
        return "catalog_point_not_matched"

    text = record.get("text", "") or ""
    if NOISE_HINTS.search(text):
        return "likely_noise_general_rule_or_condition"
    return "suspect_no_penalty_span"


# ============================================================
# Nodes and edges for KG import
# ============================================================

def build_penalty_node(penalty: Penalty) -> Dict[str, Any]:
    data = asdict(penalty)
    is_catalog_type = data["penalty_node_kind"] == "catalog_type"

    return {
        "penalty_id": data["penalty_id"],
        "penalty_type_id": data["penalty_id"] if is_catalog_type else None,
        "penalty_node_kind": data["penalty_node_kind"],
        "is_canonical": is_catalog_type,

        "penalty_type": data["penalty_type"],
        "penalty_label": data["penalty_label"],
        "penalty_text": data["penalty_text"],

        "penalty_min": data["penalty_min"],
        "penalty_max": data["penalty_max"],
        "penalty_min_value": data["penalty_min_value"],
        "penalty_min_unit": data["penalty_min_unit"],
        "penalty_max_value": data["penalty_max_value"],
        "penalty_max_unit": data["penalty_max_unit"],

        "money_min_value": data["money_min_value"],
        "money_max_value": data["money_max_value"],

        "is_primary": data["is_primary"],
        "is_additional": data["is_additional"],
        "extract_method": data["extract_method"],
        "confidence": data["confidence"],
    }


def build_penalty_edge(record: Dict[str, Any], source_level: str, penalty: Penalty) -> Dict[str, Any]:
    source_id = get_source_id(record, source_level)

    return {
        "source_id": source_id,
        "source_level": source_level,
        "relation": infer_penalty_relation(record, penalty),
        "target_id": penalty.penalty_id,
        "target_type": infer_target_type(penalty),
        "penalty_node_kind": penalty.penalty_node_kind,

        "article_no": record.get("article_no"),
        "clause_no": record.get("clause_no"),
        "point_no": record.get("point_no"),

        "penalty_type": penalty.penalty_type,
        "penalty_text": penalty.penalty_text,
    }


# ============================================================
# Pipeline
# ============================================================

def process_file(
    input_path: Path,
    output_path: Path,
    source_level: str,
) -> Tuple[int, int, int, List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    total_records = 0
    records_with_penalty = 0
    total_penalties = 0

    enriched_records: List[Dict[str, Any]] = []
    penalty_nodes: List[Dict[str, Any]] = []
    penalty_edges: List[Dict[str, Any]] = []
    review_records: List[Dict[str, Any]] = []

    for record in read_jsonl(input_path):
        total_records += 1

        penalties = extract_penalties_from_record(record, source_level=source_level)

        if penalties:
            records_with_penalty += 1
            total_penalties += len(penalties)

        enriched_records.append(enrich_record(record, penalties))

        for penalty in penalties:
            penalty_nodes.append(build_penalty_node(penalty))
            penalty_edges.append(build_penalty_edge(record, source_level, penalty))

        if should_review(record, penalties, source_level):
            review_item = dict(record)
            review_item["review_reason"] = review_reason(record, source_level)
            review_records.append(review_item)

    write_jsonl(output_path, enriched_records)

    return (
        total_records,
        records_with_penalty,
        total_penalties,
        penalty_nodes,
        penalty_edges,
        review_records,
    )


def deduplicate_by_id(records: List[Dict[str, Any]], id_key: str) -> List[Dict[str, Any]]:
    seen = set()
    result = []
    for record in records:
        record_id = record.get(id_key)
        if record_id in seen:
            continue
        seen.add(record_id)
        result.append(record)
    return result


def run_pipeline(args: argparse.Namespace) -> None:
    clauses_input = Path(args.clauses_input)
    points_input = Path(args.points_input)
    output_dir = Path(args.output_dir)

    clauses_output = output_dir / "law_clauses_with_penalties.jsonl"
    points_output = output_dir / "law_points_with_penalties.jsonl"
    penalty_nodes_output = output_dir / "penalty_nodes.jsonl"
    penalty_edges_output = output_dir / "penalty_edges.jsonl"
    review_output = output_dir / "penalty_review_suspects.jsonl"

    all_penalty_nodes: List[Dict[str, Any]] = []
    all_penalty_edges: List[Dict[str, Any]] = []
    all_review_records: List[Dict[str, Any]] = []

    summary: Dict[str, Any] = {}

    if clauses_input.exists():
        total, with_penalty, total_penalties, nodes, edges, review = process_file(
            clauses_input,
            clauses_output,
            source_level="clause",
        )

        summary["clauses"] = {
            "input": str(clauses_input),
            "output": str(clauses_output),
            "total_records": total,
            "records_with_penalty": with_penalty,
            "total_penalties": total_penalties,
            "review_suspects": len(review),
        }

        all_penalty_nodes.extend(nodes)
        all_penalty_edges.extend(edges)
        all_review_records.extend(review)
    else:
        summary["clauses"] = {"error": f"Input file not found: {clauses_input}"}

    if points_input.exists():
        total, with_penalty, total_penalties, nodes, edges, review = process_file(
            points_input,
            points_output,
            source_level="point",
        )

        summary["points"] = {
            "input": str(points_input),
            "output": str(points_output),
            "total_records": total,
            "records_with_penalty": with_penalty,
            "total_penalties": total_penalties,
            "review_suspects": len(review),
            "note": "Point-level penalty extraction only runs for Article 32, 33, 98 catalog points.",
        }

        all_penalty_nodes.extend(nodes)
        all_penalty_edges.extend(edges)
        all_review_records.extend(review)
    else:
        summary["points"] = {"error": f"Input file not found: {points_input}"}

    all_penalty_nodes = deduplicate_by_id(all_penalty_nodes, "penalty_id")

    write_jsonl(penalty_nodes_output, all_penalty_nodes)
    write_jsonl(penalty_edges_output, all_penalty_edges)
    write_jsonl(review_output, all_review_records)

    summary["outputs"] = {
        "penalty_nodes": str(penalty_nodes_output),
        "penalty_edges": str(penalty_edges_output),
        "review_suspects": str(review_output),
    }

    summary["total"] = {
        "penalty_nodes": len(all_penalty_nodes),
        "penalty_edges": len(all_penalty_edges),
        "review_suspects": len(all_review_records),
    }

    print(json.dumps(summary, ensure_ascii=False, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract penalty information from Vietnamese Criminal Code clauses/points JSONL files."
    )
    parser.add_argument("--clauses-input", default=DEFAULT_CLAUSES_INPUT)
    parser.add_argument("--points-input", default=DEFAULT_POINTS_INPUT)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    run_pipeline(parse_args())
