import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


# ============================================================
# JSONL UTILS
# ============================================================

def read_jsonl(path: Path, required: bool = True) -> List[Dict[str, Any]]:
    """
    Read a JSONL file into a list of dictionaries.

    Args:
        path: JSONL file path.
        required: If True, raise error when file does not exist.

    Returns:
        List of JSON objects.
    """
    if not path.exists():
        if required:
            raise FileNotFoundError(f"File not found: {path}")
        return []

    rows: List[Dict[str, Any]] = []

    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON in {path} at line {line_no}: {e}")

            if not isinstance(obj, dict):
                raise ValueError(f"Expected JSON object in {path} at line {line_no}")

            rows.append(obj)

    return rows


def write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    """
    Write dictionaries to JSONL.
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, data: Dict[str, Any]) -> None:
    """
    Write dictionary to pretty JSON.
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ============================================================
# NORMALIZATION UTILS
# ============================================================

def as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def normalize_no(value: Any) -> str:
    """
    Normalize article_no, clause_no, point_no to string.
    """
    return as_str(value)


def id_part(value: Any) -> str:
    """
    Convert an identifier part into safe uppercase token.
    Example:
        "a" -> "A"
        "2" -> "2"
        "2a" -> "2A"
    """
    s = as_str(value).upper()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Z0-9_À-Ỹ]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s


def strip_point_prefix(text: str) -> str:
    """
    Remove point prefix if text contains forms like:
        a) Có tổ chức;
        a. Có tổ chức;
        A) Có tổ chức;
    """
    text = as_str(text)
    text = re.sub(r"^\s*[a-zA-ZđĐ]\s*[\)\.]?\s+", "", text)
    return text.strip()


def clean_circumstance_text(text: str) -> str:
    """
    Clean raw point text for canonical display.
    """
    text = strip_point_prefix(text)
    text = text.strip()

    # Remove trailing punctuation common in legal points.
    text = re.sub(r"\s+", " ", text)
    text = text.strip(" ;,.")

    return text


def canonicalize_circumstance(text: str) -> str:
    """
    Produce canonical_name from point text.
    """
    text = clean_circumstance_text(text)

    if not text:
        return ""

    # Capitalize first character only, preserve Vietnamese accents.
    return text[0].upper() + text[1:]


def normalize_circumstance_text(text: str) -> str:
    """
    Produce normalized_text for matching/deduplication.
    """
    text = clean_circumstance_text(text).lower()

    # Replace punctuation with space, keep Vietnamese letters and numbers.
    text = re.sub(r"[;:,.()\[\]{}\"“”'’`/\\\-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text


def is_empty_or_noise_text(text: str) -> bool:
    """
    Detect unusable point text.
    """
    text = clean_circumstance_text(text)
    if not text:
        return True

    lower = text.lower()

    noise_values = {
        "...",
        "…",
        "v.v",
        "v.v.",
    }

    if lower in noise_values:
        return True

    return False


# ============================================================
# ROBUST RECORD HELPERS
# ============================================================

def unwrap_record(row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Support both flat records and wrapped records:

    Flat:
        {
          "node_type": "PenaltyFrame",
          "penalty_id": "...",
          ...
        }

    Wrapped:
        {
          "record_type": "node",
          "node_type": "PenaltyFrame",
          "id": "...",
          "properties": {...}
        }
    """
    props = row.get("properties")
    if isinstance(props, dict):
        merged = dict(props)
        for k, v in row.items():
            if k != "properties":
                merged[k] = v
        return merged

    return row


def get_node_type(row: Dict[str, Any]) -> str:
    row = unwrap_record(row)
    return as_str(row.get("node_type") or row.get("type") or row.get("label"))


def get_penalty_id(row: Dict[str, Any]) -> str:
    row = unwrap_record(row)
    return as_str(
        row.get("penalty_id")
        or row.get("id")
        or row.get("node_id")
    )


def is_penalty_frame_node(row: Dict[str, Any]) -> bool:
    """
    Detect whether a penalty node is PenaltyFrame.

    Supports both the ontology-style format:
        {"node_type": "PenaltyFrame", "penalty_id": "PENALTY_FRAME_..."}

    and the current extractor format:
        {"penalty_node_kind": "penalty_frame", "penalty_id": "penalty_..."}
    """
    row = unwrap_record(row)

    node_type = get_node_type(row)
    penalty_id = get_penalty_id(row)
    penalty_node_kind = as_str(row.get("penalty_node_kind"))

    if node_type == "PenaltyFrame":
        return True

    if penalty_node_kind == "penalty_frame":
        return True

    if penalty_id.startswith("PENALTY_FRAME"):
        return True

    # Fallback for flat records without node_type / penalty_node_kind.
    if row.get("is_primary") is True and row.get("is_additional") is not True:
        return True

    return False


def extract_penalty_frame_ids_from_clause(row: Dict[str, Any]) -> List[str]:
    """
    Try to extract penalty frame IDs from law_clauses_with_penalties.jsonl.

    This function is intentionally defensive because your previous scripts may
    store penalties in slightly different field names.
    """
    row = unwrap_record(row)

    result: List[str] = []

    possible_list_fields = [
        "penalty_frame_ids",
        "penalty_frames",
        "penalties",
        "extracted_penalties",
        "penalty_nodes",
    ]

    for field in possible_list_fields:
        value = row.get(field)

        if not value:
            continue

        if isinstance(value, str):
            # Accept both ontology IDs (PENALTY_FRAME_...) and current IDs (penalty_...).
            result.append(value)
            continue

        if isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    # Accept both ontology IDs (PENALTY_FRAME_...) and current IDs (penalty_...).
                    if item:
                        result.append(item)
                elif isinstance(item, dict):
                    item = unwrap_record(item)
                    penalty_id = get_penalty_id(item)

                    if is_penalty_frame_node(item) and penalty_id:
                        result.append(penalty_id)

    # Deduplicate while preserving order.
    seen = set()
    deduped = []
    for pid in result:
        if pid not in seen:
            seen.add(pid)
            deduped.append(pid)

    return deduped


def clause_record_has_penalty_frame(row: Dict[str, Any]) -> bool:
    """
    Detect whether a clause has at least one PenaltyFrame.
    """
    row = unwrap_record(row)

    if row.get("has_penalty_frame") is True:
        return True

    if row.get("has_primary_penalty") is True:
        return True

    penalty_ids = extract_penalty_frame_ids_from_clause(row)
    if penalty_ids:
        return True

    return False


# ============================================================
# ID BUILDERS
# ============================================================

def build_clause_id(article_no: str, clause_no: str) -> str:
    return f"BLHS_DIEU_{id_part(article_no)}_KHOAN_{id_part(clause_no)}"


def build_qualifying_circumstance_id(article_no: str, clause_no: str, point_no: str) -> str:
    return f"QUAL_CIRC_BLHS_{id_part(article_no)}_{id_part(clause_no)}_{id_part(point_no)}"


def build_sentencing_circumstance_id(article_no: str, clause_no: str, point_no: str) -> str:
    return f"SENT_CIRC_BLHS_{id_part(article_no)}_{id_part(clause_no)}_{id_part(point_no)}"


# ============================================================
# INDEX BUILDERS
# ============================================================

def build_article_index(
    articles: List[Dict[str, Any]],
    classified_articles: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """
    Build article indexes by article_id and article_no.

    If classified_articles is provided, merge classification fields into articles.
    """
    classified_articles = classified_articles or []

    classification_fields = [
        "article_type",
        "classification_confidence",
        "classification_source",
        "classification_reason",
        "crime_score",
        "general_score",
        "rule_reasons",
    ]

    classified_by_id: Dict[str, Dict[str, Any]] = {}
    classified_by_no: Dict[str, Dict[str, Any]] = {}

    for row in classified_articles:
        row = unwrap_record(row)
        article_id = as_str(row.get("article_id"))
        article_no = normalize_no(row.get("article_no"))

        if article_id:
            classified_by_id[article_id] = row
        if article_no:
            classified_by_no[article_no] = row

    by_id: Dict[str, Dict[str, Any]] = {}
    by_no: Dict[str, Dict[str, Any]] = {}

    for row in articles:
        row = unwrap_record(row)
        article = dict(row)

        article_id = as_str(article.get("article_id"))
        article_no = normalize_no(article.get("article_no"))

        classified = None
        if article_id and article_id in classified_by_id:
            classified = classified_by_id[article_id]
        elif article_no and article_no in classified_by_no:
            classified = classified_by_no[article_no]

        if classified:
            for field in classification_fields:
                if field in classified and field not in article:
                    article[field] = classified[field]

        if article_id:
            by_id[article_id] = article
        if article_no:
            by_no[article_no] = article

    return by_id, by_no


def build_clause_indexes(
    clauses_with_penalties: List[Dict[str, Any]]
) -> Tuple[
    Dict[Tuple[str, str], Dict[str, Any]],
    Dict[Tuple[str, str], bool],
    Dict[Tuple[str, str], List[str]]
]:
    """
    Build:
        clause_by_key[(article_no, clause_no)]
        clause_has_penalty[(article_no, clause_no)]
        penalty_frame_ids_by_clause[(article_no, clause_no)]
    """
    clause_by_key: Dict[Tuple[str, str], Dict[str, Any]] = {}
    clause_has_penalty: Dict[Tuple[str, str], bool] = defaultdict(bool)
    penalty_frame_ids_by_clause: Dict[Tuple[str, str], List[str]] = defaultdict(list)

    for row in clauses_with_penalties:
        row = unwrap_record(row)

        article_no = normalize_no(row.get("article_no"))
        clause_no = normalize_no(row.get("clause_no"))

        if not article_no or not clause_no:
            continue

        key = (article_no, clause_no)
        clause_by_key[key] = row

        if clause_record_has_penalty_frame(row):
            clause_has_penalty[key] = True

        frame_ids = extract_penalty_frame_ids_from_clause(row)
        for pid in frame_ids:
            if pid not in penalty_frame_ids_by_clause[key]:
                penalty_frame_ids_by_clause[key].append(pid)

    return clause_by_key, clause_has_penalty, penalty_frame_ids_by_clause



def parse_clause_key_from_clause_id(clause_id: str) -> Optional[Tuple[str, str]]:
    """
    Parse a Clause ID into (article_no, clause_no).

    Expected examples:
        BLHS_DIEU_173_KHOAN_2
        BLHS_DIEU_173_KHOAN_2_DIEM_A  -> returns (173, 2) defensively
    """
    clause_id = as_str(clause_id)
    m = re.search(r"BLHS_DIEU_([^_]+)_KHOAN_([^_]+)", clause_id)
    if not m:
        return None
    return (m.group(1), m.group(2))


def get_edge_relation(row: Dict[str, Any]) -> str:
    """
    Get relation name from different possible edge formats.
    """
    row = unwrap_record(row)
    return as_str(
        row.get("relation")
        or row.get("relation_type")
        or row.get("type")
        or row.get("label")
    )


def get_edge_source_id(row: Dict[str, Any]) -> str:
    """
    Get source ID from different possible edge formats.
    """
    row = unwrap_record(row)
    return as_str(
        row.get("source_id")
        or row.get("source")
        or row.get("from")
        or row.get("start_id")
        or row.get("head")
    )


def get_edge_target_id(row: Dict[str, Any]) -> str:
    """
    Get target ID from different possible edge formats.
    """
    row = unwrap_record(row)
    return as_str(
        row.get("target_id")
        or row.get("target")
        or row.get("to")
        or row.get("end_id")
        or row.get("tail")
    )


def build_penalty_frame_index_from_edges(
    penalty_edges: List[Dict[str, Any]],
    penalty_frame_node_ids: Optional[set] = None,
) -> Dict[Tuple[str, str], List[str]]:
    """
    Build index from penalty_edges.jsonl:
        (article_no, clause_no) -> [penalty_id, ...]

    This is necessary when penalty_nodes.jsonl does not contain article_no/clause_no,
    but penalty_edges.jsonl contains:
        Clause --HAS_PENALTY_FRAME--> PenaltyFrame
    """
    index: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    penalty_frame_node_ids = penalty_frame_node_ids or set()

    for raw_edge in penalty_edges:
        edge = unwrap_record(raw_edge)
        relation = get_edge_relation(edge)

        if relation != "HAS_PENALTY_FRAME":
            continue

        source_id = get_edge_source_id(edge)
        target_id = get_edge_target_id(edge)

        key = parse_clause_key_from_clause_id(source_id)
        if not key or not target_id:
            continue

        # If we know penalty frame IDs, use that as an extra safety check.
        # If not, trust the HAS_PENALTY_FRAME relation.
        if penalty_frame_node_ids and target_id not in penalty_frame_node_ids:
            continue

        if target_id not in index[key]:
            index[key].append(target_id)

    return index


def collect_penalty_frame_node_ids(penalty_nodes: List[Dict[str, Any]]) -> set:
    """
    Collect all IDs that represent PenaltyFrame nodes.
    """
    ids = set()
    for row in penalty_nodes:
        row = unwrap_record(row)
        if is_penalty_frame_node(row):
            pid = get_penalty_id(row)
            if pid:
                ids.add(pid)
    return ids

def build_penalty_frame_index(
    penalty_nodes: List[Dict[str, Any]]
) -> Dict[Tuple[str, str], List[str]]:
    """
    Build index:
        penalty_frame_ids_by_clause[(article_no, clause_no)] = [penalty_id, ...]
    """
    index: Dict[Tuple[str, str], List[str]] = defaultdict(list)

    for row in penalty_nodes:
        row = unwrap_record(row)

        if not is_penalty_frame_node(row):
            continue

        penalty_id = get_penalty_id(row)
        article_no = normalize_no(row.get("article_no"))
        clause_no = normalize_no(row.get("clause_no"))

        if not penalty_id or not article_no or not clause_no:
            continue

        key = (article_no, clause_no)

        if penalty_id not in index[key]:
            index[key].append(penalty_id)

    return index


def merge_penalty_frame_indexes(
    primary: Dict[Tuple[str, str], List[str]],
    secondary: Dict[Tuple[str, str], List[str]],
) -> Dict[Tuple[str, str], List[str]]:
    """
    Merge two penalty frame indexes.
    """
    merged: Dict[Tuple[str, str], List[str]] = defaultdict(list)

    for source in [primary, secondary]:
        for key, ids in source.items():
            for pid in ids:
                if pid not in merged[key]:
                    merged[key].append(pid)

    return merged


# ============================================================
# CLASSIFICATION
# ============================================================

def looks_like_penalty_text(text):
    text = normalize_circumstance_text(text)

    penalty_patterns = [
        "thì bị phạt",
        "bị phạt tiền",
        "bị phạt tù",
        "còn có thể bị phạt",
        "đình chỉ hoạt động",
        "cấm kinh doanh",
        "cấm hoạt động",
        "cấm huy động vốn",
    ]

    return any(p in text for p in penalty_patterns)

def classify_point_role(
    point: Dict[str, Any],
    article_type: str,
    clause_has_penalty: bool,
) -> str:
    """
    Classify point role for circumstance extraction.

    Returns:
        qualifying_circumstance
        sentencing_circumstance_mitigating
        sentencing_circumstance_aggravating
        catalog_penalty_type
        unknown
    """
    article_no = normalize_no(point.get("article_no"))
    clause_no = normalize_no(point.get("clause_no"))

    # Catalog penalty type articles. These are not circumstances.
    if article_no in {"32", "33", "98"}:
        return "catalog_penalty_type"

    # Article 51: mitigating circumstances.
    if article_no == "51":
        return "sentencing_circumstance_mitigating"

    # Article 52: aggravating circumstances.
    if article_no == "52":
        return "sentencing_circumstance_aggravating"

    # Crime article point under a penalty-frame clause.
    # Clause 1 is usually the basic act/basic frame, so we skip it for qualifying circumstances.
    if article_type == "crime_article" and clause_no and clause_no != "1":
        if looks_like_penalty_text(point.get("text")):
            return "penalty_text_point"
        return "qualifying_circumstance"

    return "unknown"


# ============================================================
# NODE / EDGE BUILDERS
# ============================================================

def make_qualifying_node(point: Dict[str, Any]) -> Dict[str, Any]:
    article_no = normalize_no(point.get("article_no"))
    clause_no = normalize_no(point.get("clause_no"))
    point_no = normalize_no(point.get("point_no"))

    circumstance_id = build_qualifying_circumstance_id(article_no, clause_no, point_no)
    canonical_name = canonicalize_circumstance(as_str(point.get("text")))
    normalized_text = normalize_circumstance_text(as_str(point.get("text")))

    return {
        "node_type": "QualifyingCircumstance",
        "circumstance_id": circumstance_id,
        "canonical_name": canonical_name,
        "normalized_text": normalized_text,
        "article_no": article_no,
        "clause_no": clause_no,
        "point_no": point_no,
        "source_point_id": as_str(point.get("point_id")),
        "source_clause_id": as_str(point.get("clause_id")) or build_clause_id(article_no, clause_no),
        "source_article_id": as_str(point.get("article_id")),
        "citation_label": as_str(point.get("citation_label")),
        "extraction_source": "rule",
        "confidence": 1.0,
    }


def make_sentencing_node(point: Dict[str, Any], circumstance_type: str) -> Dict[str, Any]:
    article_no = normalize_no(point.get("article_no"))
    clause_no = normalize_no(point.get("clause_no"))
    point_no = normalize_no(point.get("point_no"))

    circumstance_id = build_sentencing_circumstance_id(article_no, clause_no, point_no)
    canonical_name = canonicalize_circumstance(as_str(point.get("text")))
    normalized_text = normalize_circumstance_text(as_str(point.get("text")))

    return {
        "node_type": "SentencingCircumstance",
        "circumstance_id": circumstance_id,
        "canonical_name": canonical_name,
        "normalized_text": normalized_text,
        "circumstance_type": circumstance_type,
        "article_no": article_no,
        "clause_no": clause_no,
        "point_no": point_no,
        "source_point_id": as_str(point.get("point_id")),
        "source_clause_id": as_str(point.get("clause_id")) or build_clause_id(article_no, clause_no),
        "source_article_id": as_str(point.get("article_id")),
        "citation_label": as_str(point.get("citation_label")),
        "extraction_source": "rule",
        "confidence": 1.0,
    }


def make_edge(
    source_id: str,
    relation: str,
    target_id: str,
    source_type: str,
    target_type: str,
    citation_label: str = "",
    confidence: float = 1.0,
    extraction_source: str = "rule",
) -> Dict[str, Any]:
    return {
        "source_id": source_id,
        "source_type": source_type,
        "relation": relation,
        "target_id": target_id,
        "target_type": target_type,
        "citation_label": citation_label,
        "confidence": confidence,
        "extraction_source": extraction_source,
    }


# ============================================================
# VALIDATION
# ============================================================

def validate_outputs(
    points: List[Dict[str, Any]],
    nodes: List[Dict[str, Any]],
    circumstance_edges: List[Dict[str, Any]],
    clause_edges: List[Dict[str, Any]],
    penalty_edges: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Validate hard constraints for Circumstance extraction.
    """
    errors: List[str] = []
    warnings: List[str] = []

    point_ids = {as_str(p.get("point_id")) for p in points if as_str(p.get("point_id"))}
    node_ids = {as_str(n.get("circumstance_id")) for n in nodes if as_str(n.get("circumstance_id"))}

    node_type_by_id = {
        as_str(n.get("circumstance_id")): as_str(n.get("node_type"))
        for n in nodes
        if as_str(n.get("circumstance_id"))
    }

    # 1. Duplicate node IDs.
    id_counter = Counter(as_str(n.get("circumstance_id")) for n in nodes)
    duplicate_ids = [node_id for node_id, count in id_counter.items() if node_id and count > 1]
    if duplicate_ids:
        errors.append(f"Duplicate circumstance_id found: {duplicate_ids[:20]}")

    # 2. Point -> Circumstance edge must start from existing point and target existing circumstance.
    for edge in circumstance_edges:
        sid = as_str(edge.get("source_id"))
        tid = as_str(edge.get("target_id"))

        if sid not in point_ids:
            warnings.append(f"DESCRIBES_CIRCUMSTANCE source point not found: {sid}")

        if tid not in node_ids:
            errors.append(f"DESCRIBES_CIRCUMSTANCE target circumstance not found: {tid}")

    # 3. APPLIES_WHEN must target QualifyingCircumstance only.
    for edge in penalty_edges:
        relation = as_str(edge.get("relation"))
        tid = as_str(edge.get("target_id"))
        target_type = node_type_by_id.get(tid)

        if relation != "APPLIES_WHEN":
            errors.append(f"Invalid relation in penalty_circumstance_edges: {relation}")

        if target_type != "QualifyingCircumstance":
            errors.append(
                f"APPLIES_WHEN must target QualifyingCircumstance only, got {target_type}: {tid}"
            )

    # 4. SentencingCircumstance must not appear in APPLIES_WHEN.
    sentencing_ids = {
        as_str(n.get("circumstance_id"))
        for n in nodes
        if as_str(n.get("node_type")) == "SentencingCircumstance"
    }

    for edge in penalty_edges:
        if as_str(edge.get("target_id")) in sentencing_ids:
            errors.append(
                f"SentencingCircumstance incorrectly used in APPLIES_WHEN: {edge.get('target_id')}"
            )

    return {
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors[:100],
        "warnings": warnings[:100],
    }


# ============================================================
# MAIN EXTRACTION
# ============================================================

def extract_circumstances(
    detail_dir: Path,
    penalty_dir: Path,
    output_dir: Path,
) -> Dict[str, Any]:
    
    articles_path = detail_dir / "law_articles.jsonl"
    points_path = detail_dir / "law_points.jsonl"

    clauses_with_penalties_path = penalty_dir / "law_clauses_with_penalties.jsonl"
    penalty_nodes_path = penalty_dir / "penalty_nodes.jsonl"
    penalty_edges_path = penalty_dir / "penalty_edges.jsonl"

    # Required files.
    articles = read_jsonl(articles_path, required=True)
    points = read_jsonl(points_path, required=True)
    clauses_with_penalties = read_jsonl(clauses_with_penalties_path, required=True)
    penalty_nodes = read_jsonl(penalty_nodes_path, required=True)

    # Optional but strongly recommended.
    # Needed when penalty_nodes.jsonl does not include article_no/clause_no.
    penalty_edges = read_jsonl(penalty_edges_path, required=False)

    article_by_id, article_by_no = build_article_index(articles)

    (
        clause_by_key,
        clause_has_penalty_from_clauses,
        penalty_frame_ids_from_clauses,
    ) = build_clause_indexes(clauses_with_penalties)

    penalty_frame_node_ids = collect_penalty_frame_node_ids(penalty_nodes)
    penalty_frame_ids_from_nodes = build_penalty_frame_index(penalty_nodes)
    penalty_frame_ids_from_edges = build_penalty_frame_index_from_edges(
        penalty_edges,
        penalty_frame_node_ids=penalty_frame_node_ids,
    )

    penalty_frame_ids_by_clause = merge_penalty_frame_indexes(
        penalty_frame_ids_from_nodes,
        penalty_frame_ids_from_clauses,
    )
    penalty_frame_ids_by_clause = merge_penalty_frame_indexes(
        penalty_frame_ids_by_clause,
        penalty_frame_ids_from_edges,
    )

    # If penalty_frame_ids_by_clause has IDs, then clause has penalty.
    clause_has_penalty: Dict[Tuple[str, str], bool] = defaultdict(bool)
    for key, value in clause_has_penalty_from_clauses.items():
        clause_has_penalty[key] = bool(value)
    for key, ids in penalty_frame_ids_by_clause.items():
        if ids:
            clause_has_penalty[key] = True

    circumstance_nodes: List[Dict[str, Any]] = []
    circumstance_edges: List[Dict[str, Any]] = []
    clause_circumstance_edges: List[Dict[str, Any]] = []
    penalty_circumstance_edges: List[Dict[str, Any]] = []
    points_with_circumstances: List[Dict[str, Any]] = []

    stats = Counter()
    unknown_samples: List[Dict[str, Any]] = []
    missing_article_type_samples: List[Dict[str, Any]] = []
    qualifying_without_penalty_frame_ids: List[Dict[str, Any]] = []

    for raw_point in points:
        point = unwrap_record(raw_point)
        point_out = dict(point)

        stats["total_points"] += 1

        point_id = as_str(point.get("point_id"))
        article_id = as_str(point.get("article_id"))
        article_no = normalize_no(point.get("article_no"))
        clause_no = normalize_no(point.get("clause_no"))
        point_no = normalize_no(point.get("point_no"))
        point_text = as_str(point.get("text"))
        citation_label = as_str(point.get("citation_label"))

        if is_empty_or_noise_text(point_text):
            stats["skipped_empty_or_noise"] += 1
            point_out["point_role"] = point_out.get("point_role") or "unknown"
            points_with_circumstances.append(point_out)
            continue

        # Find article metadata.
        article = None
        if article_id and article_id in article_by_id:
            article = article_by_id[article_id]
        elif article_no and article_no in article_by_no:
            article = article_by_no[article_no]

        article_type = as_str(article.get("article_type")) if article else ""

        if not article_type:
            stats["missing_article_type"] += 1
            if len(missing_article_type_samples) < 20:
                missing_article_type_samples.append(
                    {
                        "point_id": point_id,
                        "article_id": article_id,
                        "article_no": article_no,
                        "clause_no": clause_no,
                        "point_no": point_no,
                        "text": point_text,
                    }
                )

        key = (article_no, clause_no)
        has_penalty = bool(clause_has_penalty.get(key, False))

        point_role = classify_point_role(point, article_type, has_penalty)

        # Default enrichment for point output.
        point_out["point_role"] = point_role

        if point_role == "catalog_penalty_type":
            stats["skipped_catalog_penalty_type"] += 1
            points_with_circumstances.append(point_out)
            continue

        if point_role == "qualifying_circumstance":
            node = make_qualifying_node(point)
            circumstance_id = as_str(node["circumstance_id"])
            clause_id = as_str(point.get("clause_id")) or build_clause_id(article_no, clause_no)

            circumstance_nodes.append(node)

            # Point -> QualifyingCircumstance
            circumstance_edges.append(
                make_edge(
                    source_id=point_id,
                    source_type="Point",
                    relation="DESCRIBES_CIRCUMSTANCE",
                    target_id=circumstance_id,
                    target_type="QualifyingCircumstance",
                    citation_label=citation_label,
                )
            )

            # Clause -> QualifyingCircumstance
            clause_circumstance_edges.append(
                make_edge(
                    source_id=clause_id,
                    source_type="Clause",
                    relation="HAS_QUALIFYING_CIRCUMSTANCE",
                    target_id=circumstance_id,
                    target_type="QualifyingCircumstance",
                    citation_label=citation_label,
                )
            )

            # PenaltyFrame -> QualifyingCircumstance
            penalty_frame_ids = penalty_frame_ids_by_clause.get(key, [])

            if not penalty_frame_ids:
                qualifying_without_penalty_frame_ids.append(
                    {
                        "point_id": point_id,
                        "article_no": article_no,
                        "clause_no": clause_no,
                        "point_no": point_no,
                        "circumstance_id": circumstance_id,
                    }
                )

            for penalty_id in penalty_frame_ids:
                penalty_circumstance_edges.append(
                    make_edge(
                        source_id=penalty_id,
                        source_type="PenaltyFrame",
                        relation="APPLIES_WHEN",
                        target_id=circumstance_id,
                        target_type="QualifyingCircumstance",
                        citation_label=citation_label,
                    )
                )

            point_out["circumstance_id"] = circumstance_id
            point_out["circumstance_node_type"] = "QualifyingCircumstance"
            point_out["canonical_circumstance_name"] = node["canonical_name"]

            stats["qualifying_circumstances"] += 1
            stats["penalty_applies_when_edges"] += len(penalty_frame_ids)

        elif point_role in {
            "sentencing_circumstance_mitigating",
            "sentencing_circumstance_aggravating",
        }:
            circumstance_type = (
                "mitigating"
                if point_role == "sentencing_circumstance_mitigating"
                else "aggravating"
            )

            node = make_sentencing_node(point, circumstance_type)
            circumstance_id = as_str(node["circumstance_id"])
            clause_id = as_str(point.get("clause_id")) or build_clause_id(article_no, clause_no)

            circumstance_nodes.append(node)

            # Point -> SentencingCircumstance
            circumstance_edges.append(
                make_edge(
                    source_id=point_id,
                    source_type="Point",
                    relation="DESCRIBES_CIRCUMSTANCE",
                    target_id=circumstance_id,
                    target_type="SentencingCircumstance",
                    citation_label=citation_label,
                )
            )

            # Clause -> SentencingCircumstance
            clause_circumstance_edges.append(
                make_edge(
                    source_id=clause_id,
                    source_type="Clause",
                    relation="HAS_SENTENCING_CIRCUMSTANCE",
                    target_id=circumstance_id,
                    target_type="SentencingCircumstance",
                    citation_label=citation_label,
                )
            )

            # Important:
            # Do NOT create APPLIES_WHEN for SentencingCircumstance.
            # AFFECTS_SENTENCING can be created later in case/query-specific reasoning.

            point_out["circumstance_id"] = circumstance_id
            point_out["circumstance_node_type"] = "SentencingCircumstance"
            point_out["circumstance_type"] = circumstance_type
            point_out["canonical_circumstance_name"] = node["canonical_name"]

            stats["sentencing_circumstances"] += 1
            stats[f"sentencing_{circumstance_type}"] += 1

        else:
            stats["unknown_points"] += 1

            if len(unknown_samples) < 50:
                unknown_samples.append(
                    {
                        "point_id": point_id,
                        "article_type": article_type,
                        "article_no": article_no,
                        "clause_no": clause_no,
                        "point_no": point_no,
                        "clause_has_penalty": has_penalty,
                        "text": point_text,
                    }
                )

        points_with_circumstances.append(point_out)

    # Deduplicate nodes and edges.
    circumstance_nodes = dedupe_nodes_by_id(circumstance_nodes, "circumstance_id")
    circumstance_edges = dedupe_edges(circumstance_edges)
    clause_circumstance_edges = dedupe_edges(clause_circumstance_edges)
    penalty_circumstance_edges = dedupe_edges(penalty_circumstance_edges)

    validation = validate_outputs(
        points=points,
        nodes=circumstance_nodes,
        circumstance_edges=circumstance_edges,
        clause_edges=clause_circumstance_edges,
        penalty_edges=penalty_circumstance_edges,
    )

    # Output paths.
    circumstance_nodes_path = output_dir / "circumstance_nodes.jsonl"
    circumstance_edges_path = output_dir / "circumstance_edges.jsonl"
    clause_circumstance_edges_path = output_dir / "clause_circumstance_edges.jsonl"
    penalty_circumstance_edges_path = output_dir / "penalty_circumstance_edges.jsonl"
    points_with_circumstances_path = output_dir / "law_points_with_circumstances.jsonl"
    report_path = output_dir / "circumstance_extraction_report.json"

    write_jsonl(circumstance_nodes_path, circumstance_nodes)
    write_jsonl(circumstance_edges_path, circumstance_edges)
    write_jsonl(clause_circumstance_edges_path, clause_circumstance_edges)
    write_jsonl(penalty_circumstance_edges_path, penalty_circumstance_edges)
    write_jsonl(points_with_circumstances_path, points_with_circumstances)

    article_type_counter = Counter()
    for article in article_by_no.values():
        article_type_counter[as_str(article.get("article_type")) or "missing"] += 1

    report = {
        "status": "done",
        "input_dirs": {
            "detail_dir": str(detail_dir),
            "penalty_dir": str(penalty_dir),
        },
        "output_dir": str(output_dir),
        "input_files": {
            "law_articles": str(articles_path),
            "law_points": str(points_path),
            "law_clauses_with_penalties": str(clauses_with_penalties_path),
            "penalty_nodes": str(penalty_nodes_path),
            "penalty_edges_optional": str(penalty_edges_path),
        },
        "output_files": {
            "circumstance_nodes": str(circumstance_nodes_path),
            "circumstance_edges": str(circumstance_edges_path),
            "clause_circumstance_edges": str(clause_circumstance_edges_path),
            "penalty_circumstance_edges": str(penalty_circumstance_edges_path),
            "law_points_with_circumstances": str(points_with_circumstances_path),
            "report": str(report_path),
        },
        "counts": {
            **dict(stats),
            "circumstance_nodes": len(circumstance_nodes),
            "circumstance_edges": len(circumstance_edges),
            "clause_circumstance_edges": len(clause_circumstance_edges),
            "penalty_circumstance_edges": len(penalty_circumstance_edges),
            "clauses_with_penalty_frames": len(penalty_frame_ids_by_clause),
            "penalty_frame_nodes_detected": len(penalty_frame_node_ids),
            "penalty_frame_clauses_from_nodes": len(penalty_frame_ids_from_nodes),
            "penalty_frame_clauses_from_clauses": len(penalty_frame_ids_from_clauses),
            "penalty_frame_clauses_from_edges": len(penalty_frame_ids_from_edges),
            "penalty_edges_loaded": len(penalty_edges),
            "articles_by_type": dict(article_type_counter),
        },
        "samples": {
            "missing_article_type_samples": missing_article_type_samples,
            "unknown_point_samples": unknown_samples,
            "qualifying_without_penalty_frame_ids": qualifying_without_penalty_frame_ids[:50],
            "penalty_frame_index_samples": [
                {"clause_key": list(key), "penalty_frame_ids": ids[:5]}
                for key, ids in list(penalty_frame_ids_by_clause.items())[:20]
            ],
        },
        "validation": validation,
    }

    write_json(report_path, report)

    return report


def dedupe_nodes_by_id(nodes: List[Dict[str, Any]], id_field: str) -> List[Dict[str, Any]]:
    """
    Deduplicate nodes by id_field, preserving first occurrence.
    """
    seen = set()
    result = []

    for node in nodes:
        node_id = as_str(node.get(id_field))
        if not node_id:
            continue

        if node_id in seen:
            continue

        seen.add(node_id)
        result.append(node)

    return result


def dedupe_edges(edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Deduplicate edges by source_id, relation, target_id.
    """
    seen = set()
    result = []

    for edge in edges:
        key = (
            as_str(edge.get("source_id")),
            as_str(edge.get("relation")),
            as_str(edge.get("target_id")),
        )

        if not all(key):
            continue

        if key in seen:
            continue

        seen.add(key)
        result.append(edge)

    return result


# ============================================================
# CLI
# ============================================================

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract QualifyingCircumstance and SentencingCircumstance from Vietnamese Criminal Law points."
    )

    parser.add_argument(
        "--detail-dir",
        type=str,
        default="data/processed/detail",
        help="Directory containing law_articles.jsonl and law_points.jsonl.",
    )

    parser.add_argument(
        "--penalty-dir",
        type=str,
        default="data/processed/detail/penalty",
        help="Directory containing law_clauses_with_penalties.jsonl, penalty_nodes.jsonl, penalty_edges.jsonl.",
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default="data/processed/detail/circumstance",
        help="Directory to write circumstance output files.",
    )

    return parser.parse_args()

def main() -> None:
    args = parse_args()

    detail_dir = Path(args.detail_dir)
    penalty_dir = Path(args.penalty_dir)
    output_dir = Path(args.output_dir)

    report = extract_circumstances(
        detail_dir=detail_dir,
        penalty_dir=penalty_dir,
        output_dir=output_dir,
    )

    print("=" * 80)
    print("CIRCUMSTANCE EXTRACTION DONE")
    print("=" * 80)
    print(f"Detail dir : {report['input_dirs']['detail_dir']}")
    print(f"Penalty dir: {report['input_dirs']['penalty_dir']}")
    print(f"Output dir : {report['output_dir']}")
    print("-" * 80)

    counts = report["counts"]
    print(f"Total points                      : {counts.get('total_points', 0)}")
    print(f"QualifyingCircumstance nodes      : {counts.get('qualifying_circumstances', 0)}")
    print(f"SentencingCircumstance nodes      : {counts.get('sentencing_circumstances', 0)}")
    print(f"  - mitigating                    : {counts.get('sentencing_mitigating', 0)}")
    print(f"  - aggravating                   : {counts.get('sentencing_aggravating', 0)}")
    print(f"APPLIES_WHEN edges                : {counts.get('penalty_applies_when_edges', 0)}")
    print(f"PenaltyFrame nodes detected       : {counts.get('penalty_frame_nodes_detected', 0)}")
    print(f"PenaltyFrame clauses from edges   : {counts.get('penalty_frame_clauses_from_edges', 0)}")
    print(f"Penalty edges loaded              : {counts.get('penalty_edges_loaded', 0)}")
    print(f"Unknown points                    : {counts.get('unknown_points', 0)}")
    print(f"Missing article_type              : {counts.get('missing_article_type', 0)}")
    print(f"Skipped catalog penalty type      : {counts.get('skipped_catalog_penalty_type', 0)}")
    print(f"Skipped empty/noise               : {counts.get('skipped_empty_or_noise', 0)}")
    print("-" * 80)

    validation = report["validation"]
    print(f"Validation valid                  : {validation.get('valid')}")
    print(f"Validation errors                 : {validation.get('error_count')}")
    print(f"Validation warnings               : {validation.get('warning_count')}")

    if not validation.get("valid"):
        print("\nValidation errors:")
        for err in validation.get("errors", [])[:20]:
            print(f"- {err}")

    print("-" * 80)
    print("Output files:")
    for name, path in report["output_files"].items():
        print(f"- {name}: {path}")

    print("=" * 80)


if __name__ == "__main__":
    main()