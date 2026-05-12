import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


# ============================================================
# DEFAULT PATHS
# ============================================================

DEFAULT_BASE_DIR = Path("data/processed")

DEFAULT_STRUCTURE_DIR = DEFAULT_BASE_DIR / "structure"
DEFAULT_DETAIL_DIR = DEFAULT_BASE_DIR / "detail"

DEFAULT_CRIME_DIR = DEFAULT_DETAIL_DIR / "crime"
DEFAULT_PENALTY_DIR = DEFAULT_DETAIL_DIR / "penalty"
DEFAULT_CIRCUMSTANCE_DIR = DEFAULT_DETAIL_DIR / "circumstance"

DEFAULT_OUTPUT_DIR = Path("data/kg")


# ============================================================
# JSON UTILS
# ============================================================

def read_jsonl(path: Path, required: bool = False) -> List[Dict[str, Any]]:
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
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ============================================================
# BASIC HELPERS
# ============================================================

def as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def id_part(value: Any) -> str:
    s = as_str(value).upper()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Z0-9_À-Ỹ]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s


def unwrap_record(row: Dict[str, Any]) -> Dict[str, Any]:
    props = row.get("properties")
    if isinstance(props, dict):
        merged = dict(props)
        for k, v in row.items():
            if k != "properties":
                merged[k] = v
        return merged
    return row


# ============================================================
# ID BUILDERS
# ============================================================

def build_part_id(part_no: str) -> str:
    return f"BLHS_PHAN_{id_part(part_no)}"


def build_chapter_id(chapter_no: str) -> str:
    return f"BLHS_CHUONG_{id_part(chapter_no)}"


def build_section_id(chapter_no: str, section_no: str) -> str:
    return f"BLHS_CHUONG_{id_part(chapter_no)}_MUC_{id_part(section_no)}"


def build_subsection_id(chapter_no: str, section_no: str, subsection_no: str) -> str:
    return f"BLHS_CHUONG_{id_part(chapter_no)}_MUC_{id_part(section_no)}_TIEUMUC_{id_part(subsection_no)}"


def build_article_id(article_no: str) -> str:
    return f"BLHS_DIEU_{id_part(article_no)}"


def build_clause_id(article_no: str, clause_no: str) -> str:
    return f"BLHS_DIEU_{id_part(article_no)}_KHOAN_{id_part(clause_no)}"


def build_point_id(article_no: str, clause_no: str, point_no: str) -> str:
    return f"BLHS_DIEU_{id_part(article_no)}_KHOAN_{id_part(clause_no)}_DIEM_{id_part(point_no)}"


# ============================================================
# CANONICAL KG RECORDS
# ============================================================

def make_node(node_type: str, node_id: str, properties: Dict[str, Any], source_file: str = "") -> Dict[str, Any]:
    props = dict(properties)
    props["node_type"] = node_type
    return {
        "record_type": "node",
        "node_type": node_type,
        "id": node_id,
        "properties": props,
        "source_file": source_file,
    }


def make_edge(
    source_id: str,
    source_type: str,
    relation: str,
    target_id: str,
    target_type: str,
    properties: Optional[Dict[str, Any]] = None,
    source_file: str = "",
) -> Dict[str, Any]:
    return {
        "record_type": "edge",
        "relation": relation,
        "source_id": source_id,
        "source_type": source_type,
        "target_id": target_id,
        "target_type": target_type,
        "properties": properties or {},
        "source_file": source_file,
    }


# ============================================================
# ONTOLOGY / SCHEMA
# ============================================================

NODE_ID_FIELDS = {
    "LegalCode": "code_id",
    "Part": "part_id",
    "Chapter": "chapter_id",
    "Section": "section_id",
    "Subsection": "subsection_id",
    "LawArticle": "article_id",
    "Clause": "clause_id",
    "Point": "point_id",
    "Crime": "crime_id",
    "PenaltyType": "penalty_type_id",
    "PenaltyFrame": "penalty_id",
    "AdditionalPenalty": "penalty_id",
    "QualifyingCircumstance": "circumstance_id",
    "SentencingCircumstance": "circumstance_id",
    "Condition": "condition_id",
    "LegalRule": "rule_id",
    "JudicialMeasure": "measure_id",
    "LegalSubject": "subject_id",
    "Chunk": "chunk_id",
}

ALLOWED_NODE_TYPES = set(NODE_ID_FIELDS.keys())

ALLOWED_RELATIONS = {
    "HAS_PART": ({"LegalCode"}, {"Part"}),
    "HAS_CHAPTER": ({"LegalCode", "Part"}, {"Chapter"}),
    "HAS_SECTION": ({"Chapter"}, {"Section"}),
    "HAS_SUBSECTION": ({"Section"}, {"Subsection"}),
    "HAS_ARTICLE": ({"Chapter", "Section", "Subsection"}, {"LawArticle"}),
    "HAS_CLAUSE": ({"LawArticle"}, {"Clause"}),
    "HAS_POINT": ({"Clause"}, {"Point"}),
    "DEFINED_IN": ({"Crime"}, {"LawArticle"}),
    "BELONGS_TO_CHAPTER": ({"Crime"}, {"Chapter"}),
    "APPLIES_TO": ({"Crime", "LawArticle", "PenaltyType", "PenaltyFrame", "AdditionalPenalty"}, {"LegalSubject"}),
    "DEFINES_PENALTY_TYPE": ({"Clause", "Point"}, {"PenaltyType"}),
    "HAS_PENALTY_FRAME": ({"Clause"}, {"PenaltyFrame"}),
    "HAS_ADDITIONAL_PENALTY": ({"Clause"}, {"AdditionalPenalty"}),
    "HAS_PENALTY_TYPE": ({"PenaltyFrame", "AdditionalPenalty"}, {"PenaltyType"}),
    "DESCRIBES_CIRCUMSTANCE": ({"Point"}, {"QualifyingCircumstance", "SentencingCircumstance"}),
    "HAS_QUALIFYING_CIRCUMSTANCE": ({"Clause"}, {"QualifyingCircumstance"}),
    "HAS_SENTENCING_CIRCUMSTANCE": ({"Clause"}, {"SentencingCircumstance"}),
    "APPLIES_WHEN": ({"PenaltyFrame"}, {"QualifyingCircumstance"}),
    "AFFECTS_SENTENCING": ({"SentencingCircumstance"}, {"PenaltyFrame"}),
    "DESCRIBES_CONDITION": ({"Point"}, {"Condition"}),
    "DEFINES_LEGAL_RULE": ({"Clause"}, {"LegalRule"}),
    "HAS_CONDITION": ({"LegalRule"}, {"Condition"}),
    "DEFINES_JUDICIAL_MEASURE": ({"Clause", "Point"}, {"JudicialMeasure"}),
    "REPRESENTS": ({"Chunk"}, {"LawArticle", "Clause", "Point"}),
    "MENTIONS": ({"Chunk"}, {"Crime", "PenaltyType", "PenaltyFrame", "AdditionalPenalty", "QualifyingCircumstance", "SentencingCircumstance", "Condition", "LegalRule", "JudicialMeasure"}),
}


# ============================================================
# PENALTY HELPERS
# ============================================================

def get_penalty_node_type(row: Dict[str, Any]) -> str:
    row = unwrap_record(row)

    node_type = as_str(row.get("node_type"))
    if node_type in {"PenaltyType", "PenaltyFrame", "AdditionalPenalty"}:
        return node_type

    kind = as_str(row.get("penalty_node_kind")).lower()

    # VERY IMPORTANT:
    # catalog_type in penalty extraction means ontology PenaltyType
    if kind in {"penalty_type", "catalog_type"}:
        return "PenaltyType"

    if kind == "penalty_frame":
        return "PenaltyFrame"

    if kind == "additional_penalty":
        return "AdditionalPenalty"

    # Fallbacks
    if row.get("is_additional") is True:
        return "AdditionalPenalty"

    if row.get("is_primary") is True:
        return "PenaltyFrame"

    penalty_id = as_str(row.get("penalty_id") or row.get("id"))

    if penalty_id.startswith("PENALTY_TYPE"):
        return "PenaltyType"

    if penalty_id.startswith("PENALTY_FRAME"):
        return "PenaltyFrame"

    if penalty_id.startswith("ADDITIONAL_PENALTY"):
        return "AdditionalPenalty"

    return ""


def get_penalty_node_id(row: Dict[str, Any], node_type: str) -> str:
    row = unwrap_record(row)
    if node_type == "PenaltyType":
        return as_str(row.get("penalty_type_id") or row.get("penalty_id") or row.get("id") or row.get("node_id"))
    return as_str(row.get("penalty_id") or row.get("id") or row.get("node_id"))


def infer_edge_source_type(edge: Dict[str, Any], relation: str) -> str:
    source_type = as_str(edge.get("source_type"))
    if source_type:
        return source_type

    source_id = as_str(edge.get("source_id"))
    source_level = as_str(edge.get("source_level")).lower()

    if relation in {"HAS_PENALTY_FRAME", "HAS_ADDITIONAL_PENALTY"}:
        return "Clause"
    if relation == "HAS_PENALTY_TYPE":
        return "PenaltyFrame"
    if relation == "DEFINES_PENALTY_TYPE":
        if "_DIEM_" in source_id or source_level == "point":
            return "Point"
        return "Clause"
    if relation == "DESCRIBES_CIRCUMSTANCE":
        return "Point"
    if relation in {"HAS_QUALIFYING_CIRCUMSTANCE", "HAS_SENTENCING_CIRCUMSTANCE"}:
        return "Clause"
    if relation == "APPLIES_WHEN":
        return "PenaltyFrame"
    if relation in {"DEFINED_IN", "BELONGS_TO_CHAPTER"}:
        return "Crime"
    return ""


def infer_edge_target_type(edge: Dict[str, Any], relation: str, node_type_by_id: Dict[str, str]) -> str:
    target_type = as_str(edge.get("target_type"))
    if target_type:
        return target_type

    target_id = as_str(edge.get("target_id"))
    if target_id in node_type_by_id:
        return node_type_by_id[target_id]

    if relation == "HAS_PENALTY_FRAME":
        return "PenaltyFrame"
    if relation == "HAS_ADDITIONAL_PENALTY":
        return "AdditionalPenalty"
    if relation in {"HAS_PENALTY_TYPE", "DEFINES_PENALTY_TYPE"}:
        return "PenaltyType"
    if relation == "DESCRIBES_CIRCUMSTANCE":
        if target_id.startswith("QUAL_CIRC"):
            return "QualifyingCircumstance"
        if target_id.startswith("SENT_CIRC"):
            return "SentencingCircumstance"
    if relation == "HAS_QUALIFYING_CIRCUMSTANCE":
        return "QualifyingCircumstance"
    if relation == "HAS_SENTENCING_CIRCUMSTANCE":
        return "SentencingCircumstance"
    if relation == "APPLIES_WHEN":
        return "QualifyingCircumstance"
    if relation == "DEFINED_IN":
        return "LawArticle"
    if relation == "BELONGS_TO_CHAPTER":
        return "Chapter"
    return ""


# ============================================================
# LOAD NODES
# ============================================================

def load_structure_nodes(structure_dir: Path, detail_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    stats = Counter()

    legal_code = {
        "code_id": "BLHS_2015",
        "title": "Bộ luật Hình sự 2015",
        "version": "2015 sửa đổi, bổ sung 2017",
        "jurisdiction": "Vietnam",
        "language": "vi",
    }
    nodes.append(make_node("LegalCode", "BLHS_2015", legal_code, "generated"))
    stats["LegalCode_nodes"] += 1

    files = [
        ("Part", structure_dir / "law_parts.jsonl", detail_dir / "law_parts.jsonl"),
        ("Chapter", structure_dir / "law_chapters.jsonl", detail_dir / "law_chapters.jsonl"),
        ("Section", structure_dir / "law_sections.jsonl", detail_dir / "law_sections.jsonl"),
        ("Subsection", structure_dir / "law_subsections.jsonl", detail_dir / "law_subsections.jsonl"),
    ]

    for node_type, preferred_path, fallback_path in files:
        path = preferred_path if preferred_path.exists() else fallback_path
        rows = read_jsonl(path, required=False)

        for raw in rows:
            row = unwrap_record(raw)
            props = dict(row)

            if node_type == "Part":
                node_id = as_str(props.get("part_id")) or build_part_id(props.get("part_no"))
                props["part_id"] = node_id
            elif node_type == "Chapter":
                node_id = as_str(props.get("chapter_id")) or build_chapter_id(props.get("chapter_no"))
                props["chapter_id"] = node_id
            elif node_type == "Section":
                node_id = as_str(props.get("section_id")) or build_section_id(props.get("chapter_no") or props.get("parent_chapter_no"), props.get("section_no"))
                props["section_id"] = node_id
            elif node_type == "Subsection":
                node_id = as_str(props.get("subsection_id")) or build_subsection_id(props.get("chapter_no") or props.get("parent_chapter_no"), props.get("section_no") or props.get("parent_section_no"), props.get("subsection_no"))
                props["subsection_id"] = node_id
            else:
                continue

            if node_id:
                nodes.append(make_node(node_type, node_id, props, str(path)))
                stats[f"{node_type}_nodes"] += 1

    return nodes, dict(stats)


def load_legal_unit_nodes(detail_dir: Path, circumstance_dir: Path, penalty_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    stats = Counter()

    article_path = detail_dir / "law_articles.jsonl"
    for raw in read_jsonl(article_path, required=True):
        row = unwrap_record(raw)
        props = dict(row)
        article_no = as_str(props.get("article_no"))
        node_id = as_str(props.get("article_id")) or build_article_id(article_no)
        props["article_id"] = node_id
        nodes.append(make_node("LawArticle", node_id, props, str(article_path)))
        stats["LawArticle_nodes"] += 1

    clause_path = penalty_dir / "law_clauses_with_penalties.jsonl"
    if not clause_path.exists():
        clause_path = detail_dir / "law_clauses.jsonl"

    for raw in read_jsonl(clause_path, required=True):
        row = unwrap_record(raw)
        props = dict(row)
        article_no = as_str(props.get("article_no"))
        clause_no = as_str(props.get("clause_no"))
        node_id = as_str(props.get("clause_id")) or build_clause_id(article_no, clause_no)
        props["clause_id"] = node_id
        nodes.append(make_node("Clause", node_id, props, str(clause_path)))
        stats["Clause_nodes"] += 1

    point_path = circumstance_dir / "law_points_with_circumstances.jsonl"
    if not point_path.exists():
        point_path = penalty_dir / "law_points_with_penalties.jsonl"
    if not point_path.exists():
        point_path = detail_dir / "law_points.jsonl"

    for raw in read_jsonl(point_path, required=True):
        row = unwrap_record(raw)
        props = dict(row)
        article_no = as_str(props.get("article_no"))
        clause_no = as_str(props.get("clause_no"))
        point_no = as_str(props.get("point_no"))
        node_id = as_str(props.get("point_id")) or build_point_id(article_no, clause_no, point_no)
        props["point_id"] = node_id
        nodes.append(make_node("Point", node_id, props, str(point_path)))
        stats["Point_nodes"] += 1

    return nodes, dict(stats)


def load_crime_nodes(crime_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    stats = Counter()

    path = crime_dir / "crime_nodes.jsonl"
    for raw in read_jsonl(path, required=True):
        row = unwrap_record(raw)
        props = dict(row)
        node_id = as_str(props.get("crime_id") or props.get("id"))
        if node_id:
            props["crime_id"] = node_id
            nodes.append(make_node("Crime", node_id, props, str(path)))
            stats["Crime_nodes"] += 1

    return nodes, dict(stats)


def load_penalty_nodes(penalty_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    stats = Counter()

    path = penalty_dir / "penalty_nodes.jsonl"
    for raw in read_jsonl(path, required=True):
        row = unwrap_record(raw)
        props = dict(row)
        node_type = get_penalty_node_type(props)
        if not node_type:
            stats["unknown_penalty_node_kind"] += 1
            continue

        node_id = get_penalty_node_id(props, node_type)
        if not node_id:
            stats["penalty_node_missing_id"] += 1
            continue

        id_field = NODE_ID_FIELDS[node_type]
        props[id_field] = node_id
        nodes.append(make_node(node_type, node_id, props, str(path)))
        stats[f"{node_type}_nodes"] += 1

    return nodes, dict(stats)


def load_circumstance_nodes(circumstance_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    stats = Counter()

    path = circumstance_dir / "circumstance_nodes.jsonl"
    for raw in read_jsonl(path, required=True):
        row = unwrap_record(raw)
        props = dict(row)
        node_type = as_str(props.get("node_type"))

        if node_type not in {"QualifyingCircumstance", "SentencingCircumstance"}:
            stats["unknown_circumstance_node_type"] += 1
            continue

        node_id = as_str(props.get("circumstance_id") or props.get("id"))
        if not node_id:
            stats["circumstance_node_missing_id"] += 1
            continue

        props["circumstance_id"] = node_id
        nodes.append(make_node(node_type, node_id, props, str(path)))
        stats[f"{node_type}_nodes"] += 1

    return nodes, dict(stats)


# ============================================================
# LOAD EDGES
# ============================================================

def load_structure_edges(structure_dir: Path, detail_dir: Path, node_ids_by_type: Dict[str, set]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    edges: List[Dict[str, Any]] = []
    stats = Counter()
    legal_code_id = "BLHS_2015"

    for part_id in sorted(node_ids_by_type.get("Part", set())):
        edges.append(make_edge(legal_code_id, "LegalCode", "HAS_PART", part_id, "Part", {"extraction_source": "generated"}, "generated"))
        stats["HAS_PART_edges"] += 1

    if node_ids_by_type.get("Part"):
        chapters_path = structure_dir / "law_chapters.jsonl"
        if not chapters_path.exists():
            chapters_path = detail_dir / "law_chapters.jsonl"

        for raw in read_jsonl(chapters_path, required=False):
            row = unwrap_record(raw)
            chapter_no = as_str(row.get("chapter_no"))
            chapter_id = as_str(row.get("chapter_id")) or build_chapter_id(chapter_no)
            parent_part_id = as_str(row.get("parent_part_id"))

            if parent_part_id and parent_part_id in node_ids_by_type.get("Part", set()):
                edges.append(make_edge(parent_part_id, "Part", "HAS_CHAPTER", chapter_id, "Chapter", {}, str(chapters_path)))
            else:
                edges.append(make_edge(legal_code_id, "LegalCode", "HAS_CHAPTER", chapter_id, "Chapter", {}, str(chapters_path)))
            stats["HAS_CHAPTER_edges"] += 1
    else:
        for chapter_id in sorted(node_ids_by_type.get("Chapter", set())):
            edges.append(make_edge(legal_code_id, "LegalCode", "HAS_CHAPTER", chapter_id, "Chapter", {"extraction_source": "generated_no_part"}, "generated"))
            stats["HAS_CHAPTER_edges"] += 1

    sections_path = structure_dir / "law_sections.jsonl"
    if not sections_path.exists():
        sections_path = detail_dir / "law_sections.jsonl"

    for raw in read_jsonl(sections_path, required=False):
        row = unwrap_record(raw)
        chapter_no = as_str(row.get("chapter_no") or row.get("parent_chapter_no"))
        section_no = as_str(row.get("section_no"))
        section_id = as_str(row.get("section_id")) or build_section_id(chapter_no, section_no)
        parent_chapter_id = as_str(row.get("parent_chapter_id")) or build_chapter_id(chapter_no)
        if parent_chapter_id and section_id:
            edges.append(make_edge(parent_chapter_id, "Chapter", "HAS_SECTION", section_id, "Section", {}, str(sections_path)))
            stats["HAS_SECTION_edges"] += 1

    subsections_path = structure_dir / "law_subsections.jsonl"
    if not subsections_path.exists():
        subsections_path = detail_dir / "law_subsections.jsonl"

    for raw in read_jsonl(subsections_path, required=False):
        row = unwrap_record(raw)
        chapter_no = as_str(row.get("chapter_no") or row.get("parent_chapter_no"))
        section_no = as_str(row.get("section_no") or row.get("parent_section_no"))
        subsection_no = as_str(row.get("subsection_no"))
        subsection_id = as_str(row.get("subsection_id")) or build_subsection_id(chapter_no, section_no, subsection_no)
        parent_section_id = as_str(row.get("parent_section_id")) or build_section_id(chapter_no, section_no)
        if parent_section_id and subsection_id:
            edges.append(make_edge(parent_section_id, "Section", "HAS_SUBSECTION", subsection_id, "Subsection", {}, str(subsections_path)))
            stats["HAS_SUBSECTION_edges"] += 1

    articles_path = detail_dir / "law_articles.jsonl"
    for raw in read_jsonl(articles_path, required=True):
        row = unwrap_record(raw)
        article_no = as_str(row.get("article_no"))
        article_id = as_str(row.get("article_id")) or build_article_id(article_no)
        chapter_no = as_str(row.get("chapter_no"))
        section_no = as_str(row.get("section_no"))
        subsection_no = as_str(row.get("subsection_no"))

        if subsection_no and section_no and chapter_no:
            parent_id = build_subsection_id(chapter_no, section_no, subsection_no)
            parent_type = "Subsection"

        elif section_no and chapter_no:
            parent_id = build_section_id(chapter_no, section_no)
            parent_type = "Section"

        elif chapter_no:
            parent_id = build_chapter_id(chapter_no)
            parent_type = "Chapter"

        else:
            # PATCH: Điều 426 - Điều khoản thi hành nằm trực tiếp dưới Part III
            if article_no == "426":
                parent_id = "BLHS_PHAN_III"
                parent_type = "Part"
            else:
                continue

        edges.append(make_edge(parent_id, parent_type, "HAS_ARTICLE", article_id, "LawArticle", {"citation_label": as_str(row.get("citation_label"))}, str(articles_path)))
        stats["HAS_ARTICLE_edges"] += 1

    clauses_path = detail_dir / "law_clauses.jsonl"
    for raw in read_jsonl(clauses_path, required=True):
        row = unwrap_record(raw)
        article_no = as_str(row.get("article_no"))
        clause_no = as_str(row.get("clause_no"))
        article_id = as_str(row.get("article_id")) or build_article_id(article_no)
        clause_id = as_str(row.get("clause_id")) or build_clause_id(article_no, clause_no)
        edges.append(make_edge(article_id, "LawArticle", "HAS_CLAUSE", clause_id, "Clause", {"citation_label": as_str(row.get("citation_label"))}, str(clauses_path)))
        stats["HAS_CLAUSE_edges"] += 1

    points_path = detail_dir / "law_points.jsonl"
    for raw in read_jsonl(points_path, required=True):
        row = unwrap_record(raw)
        article_no = as_str(row.get("article_no"))
        clause_no = as_str(row.get("clause_no"))
        point_no = as_str(row.get("point_no"))
        clause_id = as_str(row.get("clause_id")) or build_clause_id(article_no, clause_no)
        point_id = as_str(row.get("point_id")) or build_point_id(article_no, clause_no, point_no)
        edges.append(make_edge(clause_id, "Clause", "HAS_POINT", point_id, "Point", {"citation_label": as_str(row.get("citation_label"))}, str(points_path)))
        stats["HAS_POINT_edges"] += 1

    return edges, dict(stats)


def convert_existing_edges(path: Path, node_type_by_id: Dict[str, str], required: bool = True) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    edges: List[Dict[str, Any]] = []
    stats = Counter()

    for raw in read_jsonl(path, required=required):
        row = unwrap_record(raw)
        relation = as_str(row.get("relation") or row.get("relation_type"))
        source_id = as_str(row.get("source_id"))
        target_id = as_str(row.get("target_id"))

        if not relation or not source_id or not target_id:
            stats["skipped_edge_missing_core_field"] += 1
            continue

        source_type = as_str(row.get("source_type")) or infer_edge_source_type(row, relation)
        target_type = as_str(row.get("target_type")) or infer_edge_target_type(row, relation, node_type_by_id)

        if source_id in node_type_by_id:
            source_type = node_type_by_id[source_id]
        if target_id in node_type_by_id:
            target_type = node_type_by_id[target_id]

        props = dict(row)
        for k in ["record_type", "source_id", "source_type", "relation", "relation_type", "target_id", "target_type", "properties"]:
            props.pop(k, None)
        if isinstance(raw.get("properties"), dict):
            props.update(raw["properties"])

        edges.append(make_edge(source_id, source_type, relation, target_id, target_type, props, str(path)))
        stats[f"{relation}_edges"] += 1

    return edges, dict(stats)


def build_penalty_type_edges_from_nodes(nodes: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Build semantic edges:
      PenaltyFrame      -[:HAS_PENALTY_TYPE]-> PenaltyType
      AdditionalPenalty -[:HAS_PENALTY_TYPE]-> PenaltyType

    Matching rule:
      source.properties.penalty_type == target.properties.penalty_type

    Only one canonical PenaltyType per penalty_type should exist after extract_penalty.py fix.
    """
    edges: List[Dict[str, Any]] = []
    stats = Counter()

    penalty_type_id_by_type: Dict[str, str] = {}

    for node in nodes:
        node_type = as_str(node.get("node_type"))
        if node_type != "PenaltyType":
            continue

        props = node.get("properties") or {}
        penalty_type = as_str(props.get("penalty_type"))
        node_id = as_str(node.get("id"))

        if not penalty_type or not node_id:
            continue

        # Keep first canonical node for each penalty_type.
        if penalty_type not in penalty_type_id_by_type:
            penalty_type_id_by_type[penalty_type] = node_id

    for node in nodes:
        source_type = as_str(node.get("node_type"))
        if source_type not in {"PenaltyFrame", "AdditionalPenalty"}:
            continue

        props = node.get("properties") or {}
        penalty_type = as_str(props.get("penalty_type"))
        source_id = as_str(node.get("id"))

        if not penalty_type or not source_id:
            stats["missing_penalty_type_on_source"] += 1
            continue

        target_id = penalty_type_id_by_type.get(penalty_type)
        if not target_id:
            stats["missing_catalog_penalty_type"] += 1
            continue

        edges.append(
            make_edge(
                source_id=source_id,
                source_type=source_type,
                relation="HAS_PENALTY_TYPE",
                target_id=target_id,
                target_type="PenaltyType",
                properties={
                    "penalty_type": penalty_type,
                    "extraction_source": "generated_from_penalty_type_property",
                },
                source_file="generated",
            )
        )
        stats["HAS_PENALTY_TYPE_edges"] += 1

    stats["canonical_penalty_types"] = len(penalty_type_id_by_type)
    return edges, dict(stats)


# ============================================================
# DEDUPE / VALIDATION
# ============================================================

def dedupe_nodes(nodes: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    seen: Dict[str, Dict[str, Any]] = {}
    conflicts = []
    duplicates = 0

    for node in nodes:
        node_id = as_str(node.get("id"))
        node_type = as_str(node.get("node_type"))
        if not node_id:
            continue

        if node_id in seen:
            duplicates += 1
            old_type = as_str(seen[node_id].get("node_type"))
            if old_type != node_type:
                conflicts.append({
                    "id": node_id,
                    "old_type": old_type,
                    "new_type": node_type,
                    "old_source": seen[node_id].get("source_file"),
                    "new_source": node.get("source_file"),
                })
            else:
                old_props = seen[node_id].setdefault("properties", {})
                new_props = node.get("properties", {})
                for k, v in new_props.items():
                    if k not in old_props or old_props[k] in [None, ""]:
                        old_props[k] = v
            continue
        seen[node_id] = node

    return list(seen.values()), {
        "duplicate_node_records_removed": duplicates,
        "node_type_conflicts": conflicts[:100],
        "node_type_conflict_count": len(conflicts),
    }


def dedupe_edges(edges: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    seen = set()
    result = []
    duplicates = 0

    for edge in edges:
        key = (as_str(edge.get("source_id")), as_str(edge.get("relation")), as_str(edge.get("target_id")))
        if not all(key):
            continue
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        result.append(edge)

    return result, {"duplicate_edge_records_removed": duplicates}


def validate_kg(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    node_type_by_id: Dict[str, str] = {}

    for node in nodes:
        node_id = as_str(node.get("id"))
        node_type = as_str(node.get("node_type"))
        props = node.get("properties") or {}

        if not node_id:
            errors.append(f"Node missing id: {node}")
            continue

        if node_type not in ALLOWED_NODE_TYPES:
            errors.append(f"Invalid node_type={node_type} for node_id={node_id}")

        id_field = NODE_ID_FIELDS.get(node_type)
        if id_field and not as_str(props.get(id_field)):
            warnings.append(f"Node {node_id} ({node_type}) missing id_field property {id_field}")

        node_type_by_id[node_id] = node_type

    for edge in edges:
        source_id = as_str(edge.get("source_id"))
        source_type = as_str(edge.get("source_type"))
        relation = as_str(edge.get("relation"))
        target_id = as_str(edge.get("target_id"))
        target_type = as_str(edge.get("target_type"))

        if relation not in ALLOWED_RELATIONS:
            errors.append(f"Invalid relation={relation}: {source_id}->{target_id}")
            continue

        if source_id not in node_type_by_id:
            errors.append(f"Edge source_id not found: {source_id} relation={relation}")
            continue

        if target_id not in node_type_by_id:
            errors.append(f"Edge target_id not found: {target_id} relation={relation}")
            continue

        actual_source_type = node_type_by_id[source_id]
        actual_target_type = node_type_by_id[target_id]

        if source_type and source_type != actual_source_type:
            warnings.append(f"Edge source_type mismatch for {source_id}: edge={source_type}, node={actual_source_type}")

        if target_type and target_type != actual_target_type:
            warnings.append(f"Edge target_type mismatch for {target_id}: edge={target_type}, node={actual_target_type}")

        allowed_source_types, allowed_target_types = ALLOWED_RELATIONS[relation]

        if actual_source_type not in allowed_source_types:
            errors.append(f"Relation {relation} invalid source type: {actual_source_type}. source_id={source_id}, allowed={sorted(allowed_source_types)}")

        if actual_target_type not in allowed_target_types:
            errors.append(f"Relation {relation} invalid target type: {actual_target_type}. target_id={target_id}, allowed={sorted(allowed_target_types)}")

        if relation == "APPLIES_WHEN" and actual_target_type != "QualifyingCircumstance":
            errors.append(f"APPLIES_WHEN must target QualifyingCircumstance: {edge}")

        if relation == "APPLIES_WHEN" and actual_source_type != "PenaltyFrame":
            errors.append(f"APPLIES_WHEN must start from PenaltyFrame: {edge}")

        if relation == "HAS_PENALTY_FRAME" and actual_source_type == "Point":
            errors.append(f"Point must not create PenaltyFrame: {edge}")

    counts_by_node_type = Counter(node.get("node_type") for node in nodes)
    counts_by_relation = Counter(edge.get("relation") for edge in edges)

    return {
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors[:200],
        "warnings": warnings[:200],
        "counts": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "nodes_by_type": dict(counts_by_node_type),
            "edges_by_relation": dict(counts_by_relation),
        },
    }


# ============================================================
# MAIN BUILD
# ============================================================

def build_full_kg(
    base_dir: Path,
    structure_dir: Path,
    detail_dir: Path,
    crime_dir: Path,
    penalty_dir: Path,
    circumstance_dir: Path,
    output_dir: Path,
) -> Dict[str, Any]:
    all_nodes: List[Dict[str, Any]] = []
    all_edges: List[Dict[str, Any]] = []
    load_stats: Dict[str, Any] = {}

    node_groups = [
        ("structure_nodes", load_structure_nodes(structure_dir, detail_dir)),
        ("legal_unit_nodes", load_legal_unit_nodes(detail_dir, circumstance_dir, penalty_dir)),
        ("crime_nodes", load_crime_nodes(crime_dir)),
        ("penalty_nodes", load_penalty_nodes(penalty_dir)),
        ("circumstance_nodes", load_circumstance_nodes(circumstance_dir)),
    ]

    for group_name, (nodes, stats) in node_groups:
        all_nodes.extend(nodes)
        load_stats[group_name] = stats

    all_nodes, node_dedupe_report = dedupe_nodes(all_nodes)

    node_type_by_id = {as_str(node.get("id")): as_str(node.get("node_type")) for node in all_nodes}

    node_ids_by_type: Dict[str, set] = defaultdict(set)
    for node in all_nodes:
        node_ids_by_type[as_str(node.get("node_type"))].add(as_str(node.get("id")))

    structure_edges, structure_edge_stats = load_structure_edges(structure_dir, detail_dir, node_ids_by_type)
    all_edges.extend(structure_edges)
    load_stats["structure_edges"] = structure_edge_stats

    edge_files = [
        crime_dir / "crime_edges.jsonl",
        penalty_dir / "penalty_edges.jsonl",
        circumstance_dir / "circumstance_edges.jsonl",
        circumstance_dir / "clause_circumstance_edges.jsonl",
        circumstance_dir / "penalty_circumstance_edges.jsonl",
    ]

    for edge_path in edge_files:
        edges, stats = convert_existing_edges(edge_path, node_type_by_id, required=True)
        all_edges.extend(edges)
        load_stats[f"edges::{edge_path}"] = stats

    penalty_type_edges, penalty_type_edge_stats = build_penalty_type_edges_from_nodes(all_nodes)
    all_edges.extend(penalty_type_edges)
    load_stats["generated_penalty_type_edges"] = penalty_type_edge_stats

    all_edges, edge_dedupe_report = dedupe_edges(all_edges)
    validation = validate_kg(all_nodes, all_edges)

    output_dir.mkdir(parents=True, exist_ok=True)
    kg_nodes_path = output_dir / "kg_nodes.jsonl"
    kg_edges_path = output_dir / "kg_edges.jsonl"
    report_path = output_dir / "kg_validation_report.json"

    write_jsonl(kg_nodes_path, all_nodes)
    write_jsonl(kg_edges_path, all_edges)

    report = {
        "status": "done",
        "base_dir": str(base_dir),
        "input_dirs": {
            "structure_dir": str(structure_dir),
            "detail_dir": str(detail_dir),
            "crime_dir": str(crime_dir),
            "penalty_dir": str(penalty_dir),
            "circumstance_dir": str(circumstance_dir),
        },
        "output_files": {
            "kg_nodes": str(kg_nodes_path),
            "kg_edges": str(kg_edges_path),
            "kg_validation_report": str(report_path),
        },
        "load_stats": load_stats,
        "dedupe": {
            "nodes": node_dedupe_report,
            "edges": edge_dedupe_report,
        },
        "validation": validation,
    }

    write_json(report_path, report)
    return report


# ============================================================
# CLI
# ============================================================

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build full Vietnamese Criminal Law KG from extracted node/edge JSONL files.")

    parser.add_argument("--base-dir", type=str, default=str(DEFAULT_BASE_DIR), help="Base processed directory.")
    parser.add_argument("--structure-dir", type=str, default=str(DEFAULT_STRUCTURE_DIR), help="Directory containing structure files.")
    parser.add_argument("--detail-dir", type=str, default=str(DEFAULT_DETAIL_DIR), help="Directory containing detail files.")
    parser.add_argument("--crime-dir", type=str, default=str(DEFAULT_CRIME_DIR), help="Directory containing crime files.")
    parser.add_argument("--penalty-dir", type=str, default=str(DEFAULT_PENALTY_DIR), help="Directory containing penalty files.")
    parser.add_argument("--circumstance-dir", type=str, default=str(DEFAULT_CIRCUMSTANCE_DIR), help="Directory containing circumstance files.")
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR), help="Output directory for KG files.")

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    report = build_full_kg(
        base_dir=Path(args.base_dir),
        structure_dir=Path(args.structure_dir),
        detail_dir=Path(args.detail_dir),
        crime_dir=Path(args.crime_dir),
        penalty_dir=Path(args.penalty_dir),
        circumstance_dir=Path(args.circumstance_dir),
        output_dir=Path(args.output_dir),
    )

    validation = report["validation"]
    counts = validation["counts"]

    print("=" * 80)
    print("FULL KG BUILD DONE")
    print("=" * 80)

    print("Output files:")
    for name, path in report["output_files"].items():
        print(f"- {name}: {path}")

    print("-" * 80)
    print(f"Total nodes      : {counts.get('total_nodes', 0)}")
    print(f"Total edges      : {counts.get('total_edges', 0)}")
    print(f"Validation valid : {validation.get('valid')}")
    print(f"Errors           : {validation.get('error_count')}")
    print(f"Warnings         : {validation.get('warning_count')}")

    print("-" * 80)
    print("Nodes by type:")
    for node_type, count in sorted(counts.get("nodes_by_type", {}).items()):
        print(f"- {node_type}: {count}")

    print("-" * 80)
    print("Edges by relation:")
    for relation, count in sorted(counts.get("edges_by_relation", {}).items()):
        print(f"- {relation}: {count}")

    if validation.get("errors"):
        print("-" * 80)
        print("Validation errors:")
        for err in validation["errors"][:30]:
            print(f"- {err}")

    if validation.get("warnings"):
        print("-" * 80)
        print("Validation warnings:")
        for warn in validation["warnings"][:30]:
            print(f"- {warn}")

    print("=" * 80)


if __name__ == "__main__":
    main()
