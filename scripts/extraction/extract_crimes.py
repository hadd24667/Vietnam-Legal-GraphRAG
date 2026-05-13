import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


# ============================================================
# DEFAULT PATHS
# ============================================================

DEFAULT_ARTICLES_PATH = Path("data/processed/detail/law_articles.jsonl")
DEFAULT_CHAPTERS_PATH = Path("data/processed/structure/law_chapters.jsonl")
DEFAULT_OUTPUT_DIR = Path("data/processed/detail/crime")


# ============================================================
# JSONL UTILS
# ============================================================

def read_jsonl(path: Path, required: bool = True) -> List[Dict[str, Any]]:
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
# NORMALIZATION UTILS
# ============================================================

def as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def normalize_spaces(text: str) -> str:
    text = as_str(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def id_part(value: Any) -> str:
    s = as_str(value).upper()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Z0-9_À-Ỹ]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s


def build_crime_id(article_no: str) -> str:
    return f"CRIME_BLHS_{id_part(article_no)}"


def build_article_id(article_no: str) -> str:
    return f"BLHS_DIEU_{id_part(article_no)}"


def build_chapter_id(chapter_no: str) -> str:
    return f"BLHS_CHUONG_{id_part(chapter_no)}"


def normalize_crime_name(title: str) -> str:
    """
    Keep the legal crime title as-is but normalize spaces.

    Example:
        "Tội trộm cắp tài sản" -> "Tội trộm cắp tài sản"
    """
    title = normalize_spaces(title)
    return title


def infer_legal_subject(article: Dict[str, Any]) -> str:
    """
    Infer legal subject from article text.

    In Vietnamese Criminal Code, most crimes apply to individuals.
    Some crime articles also include liability/punishment for commercial legal entities.

    Returns:
        individual
        individual_and_commercial_legal_entity
    """
    text = (
        as_str(article.get("title")) + " " +
        as_str(article.get("full_title")) + " " +
        as_str(article.get("text"))
    ).lower()

    if "pháp nhân thương mại" in text:
        return "individual_and_commercial_legal_entity"

    return "individual"


# ============================================================
# INDEX BUILDERS
# ============================================================

def build_chapter_index(
    chapters: List[Dict[str, Any]]
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """
    Build chapter indexes:
        by chapter_no
        by chapter_id
    """
    by_no: Dict[str, Dict[str, Any]] = {}
    by_id: Dict[str, Dict[str, Any]] = {}

    for row in chapters:
        chapter_no = as_str(row.get("chapter_no"))
        chapter_id = as_str(row.get("chapter_id")) or build_chapter_id(chapter_no)

        if chapter_no:
            by_no[chapter_no] = row

        if chapter_id:
            by_id[chapter_id] = row

    return by_no, by_id


# ============================================================
# NODE / EDGE BUILDERS
# ============================================================

def make_crime_node(article: Dict[str, Any]) -> Dict[str, Any]:
    article_no = as_str(article.get("article_no"))
    article_id = as_str(article.get("article_id")) or build_article_id(article_no)

    title = normalize_crime_name(article.get("title", ""))
    full_title = normalize_spaces(article.get("full_title", ""))

    crime_name = title

    # Fallback if title missing but full_title exists.
    # Example: "Điều 173. Tội trộm cắp tài sản"
    if not crime_name and full_title:
        m = re.match(r"^Điều\s+\d+\.\s*(.+)$", full_title, flags=re.IGNORECASE)
        if m:
            crime_name = normalize_crime_name(m.group(1))

    return {
        "node_type": "Crime",
        "crime_id": build_crime_id(article_no),
        "name": crime_name,
        "article_id": article_id,
        "article_no": article_no,
        "chapter_no": as_str(article.get("chapter_no")) or None,
        "chapter_title": normalize_spaces(article.get("chapter_title")) or None,
        "legal_subject": infer_legal_subject(article),
        "source": "article_title",
        "citation_label": as_str(article.get("citation_label")) or f"Điều {article_no} Bộ luật Hình sự 2015",
        "confidence": 1.0,
    }


def make_edge(
    source_id: str,
    source_type: str,
    relation: str,
    target_id: str,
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

def validate_crime_outputs(
    articles: List[Dict[str, Any]],
    chapters: List[Dict[str, Any]],
    crime_nodes: List[Dict[str, Any]],
    crime_edges: List[Dict[str, Any]],
) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    crime_article_ids = {
        as_str(a.get("article_id")) or build_article_id(as_str(a.get("article_no")))
        for a in articles
        if as_str(a.get("article_type")) == "crime_article"
    }

    crime_ids = {
        as_str(n.get("crime_id"))
        for n in crime_nodes
        if as_str(n.get("crime_id"))
    }

    article_ids = {
        as_str(a.get("article_id")) or build_article_id(as_str(a.get("article_no")))
        for a in articles
        if as_str(a.get("article_id")) or as_str(a.get("article_no"))
    }

    chapter_ids = {
        as_str(c.get("chapter_id")) or build_chapter_id(as_str(c.get("chapter_no")))
        for c in chapters
        if as_str(c.get("chapter_id")) or as_str(c.get("chapter_no"))
    }

    # Duplicate crime_id
    crime_id_counter = Counter(as_str(n.get("crime_id")) for n in crime_nodes)
    duplicate_crime_ids = [
        crime_id for crime_id, count in crime_id_counter.items()
        if crime_id and count > 1
    ]

    if duplicate_crime_ids:
        errors.append(f"Duplicate crime_id found: {duplicate_crime_ids[:30]}")

    # Count match
    if len(crime_nodes) != len(crime_article_ids):
        warnings.append(
            f"Crime node count ({len(crime_nodes)}) != crime_article count ({len(crime_article_ids)})"
        )

    # Required fields
    for node in crime_nodes:
        crime_id = as_str(node.get("crime_id"))
        name = as_str(node.get("name"))
        article_id = as_str(node.get("article_id"))
        article_no = as_str(node.get("article_no"))

        if not crime_id:
            errors.append(f"Crime node missing crime_id: {node}")

        if not name:
            warnings.append(f"Crime node missing name: {crime_id}")

        if not article_id:
            errors.append(f"Crime node missing article_id: {crime_id}")

        if not article_no:
            errors.append(f"Crime node missing article_no: {crime_id}")

    # Edge validation
    for edge in crime_edges:
        source_id = as_str(edge.get("source_id"))
        source_type = as_str(edge.get("source_type"))
        relation = as_str(edge.get("relation"))
        target_id = as_str(edge.get("target_id"))
        target_type = as_str(edge.get("target_type"))

        if source_type != "Crime":
            errors.append(f"Crime edge source_type must be Crime: {edge}")

        if source_id not in crime_ids:
            errors.append(f"Crime edge source_id not found in crime nodes: {source_id}")

        if relation == "DEFINED_IN":
            if target_type != "LawArticle":
                errors.append(f"DEFINED_IN target_type must be LawArticle: {edge}")
            if target_id not in article_ids:
                errors.append(f"DEFINED_IN target_id not found in articles: {target_id}")

        elif relation == "BELONGS_TO_CHAPTER":
            if target_type != "Chapter":
                errors.append(f"BELONGS_TO_CHAPTER target_type must be Chapter: {edge}")
            if target_id not in chapter_ids:
                warnings.append(f"BELONGS_TO_CHAPTER target_id not found in chapters: {target_id}")

        else:
            errors.append(f"Invalid crime relation: {relation}")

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

def extract_crimes(
    articles_path: Path,
    chapters_path: Path,
    output_dir: Path,
) -> Dict[str, Any]:
    articles = read_jsonl(articles_path, required=True)
    chapters = read_jsonl(chapters_path, required=True)

    chapter_by_no, _ = build_chapter_index(chapters)

    crime_nodes: List[Dict[str, Any]] = []
    crime_edges: List[Dict[str, Any]] = []
    articles_with_crimes: List[Dict[str, Any]] = []

    stats = Counter()
    skipped_samples: List[Dict[str, Any]] = []
    crime_samples: List[Dict[str, Any]] = []

    for article in articles:
        article_out = dict(article)
        article_type = as_str(article.get("article_type"))
        article_no = as_str(article.get("article_no"))
        article_id = as_str(article.get("article_id")) or build_article_id(article_no)

        stats["total_articles"] += 1
        stats[f"article_type_{article_type or 'missing'}"] += 1

        if article_type != "crime_article":
            stats["skipped_non_crime_article"] += 1

            if len(skipped_samples) < 20:
                skipped_samples.append({
                    "article_id": article_id,
                    "article_no": article_no,
                    "title": article.get("title"),
                    "article_type": article_type,
                })

            articles_with_crimes.append(article_out)
            continue

        crime_node = make_crime_node(article)
        crime_id = as_str(crime_node["crime_id"])
        citation_label = as_str(article.get("citation_label"))

        crime_nodes.append(crime_node)

        # Crime -> LawArticle
        crime_edges.append(
            make_edge(
                source_id=crime_id,
                source_type="Crime",
                relation="DEFINED_IN",
                target_id=article_id,
                target_type="LawArticle",
                citation_label=citation_label,
            )
        )

        # Crime -> Chapter
        chapter_no = as_str(article.get("chapter_no"))
        chapter_id = ""

        if chapter_no:
            chapter = chapter_by_no.get(chapter_no)
            chapter_id = as_str(chapter.get("chapter_id")) if chapter else ""
            chapter_id = chapter_id or build_chapter_id(chapter_no)

        if chapter_id:
            crime_edges.append(
                make_edge(
                    source_id=crime_id,
                    source_type="Crime",
                    relation="BELONGS_TO_CHAPTER",
                    target_id=chapter_id,
                    target_type="Chapter",
                    citation_label=citation_label,
                )
            )

        article_out["crime_id"] = crime_id
        article_out["crime_name"] = crime_node["name"]
        article_out["crime_extraction_source"] = "article_title"

        articles_with_crimes.append(article_out)

        stats["crime_nodes_created"] += 1

        if crime_node["legal_subject"] == "individual_and_commercial_legal_entity":
            stats["crime_with_commercial_legal_entity"] += 1
        else:
            stats["crime_individual_only"] += 1

        if len(crime_samples) < 20:
            crime_samples.append(crime_node)

    crime_nodes = dedupe_nodes(crime_nodes, "crime_id")
    crime_edges = dedupe_edges(crime_edges)

    validation = validate_crime_outputs(
        articles=articles,
        chapters=chapters,
        crime_nodes=crime_nodes,
        crime_edges=crime_edges,
    )

    crime_nodes_path = output_dir / "crime_nodes.jsonl"
    crime_edges_path = output_dir / "crime_edges.jsonl"
    articles_with_crimes_path = output_dir / "law_articles_with_crimes.jsonl"
    report_path = output_dir / "crime_extraction_report.json"

    write_jsonl(crime_nodes_path, crime_nodes)
    write_jsonl(crime_edges_path, crime_edges)
    write_jsonl(articles_with_crimes_path, articles_with_crimes)

    report = {
        "status": "done",
        "input_files": {
            "law_articles": str(articles_path),
            "law_chapters": str(chapters_path),
        },
        "output_files": {
            "crime_nodes": str(crime_nodes_path),
            "crime_edges": str(crime_edges_path),
            "law_articles_with_crimes": str(articles_with_crimes_path),
            "report": str(report_path),
        },
        "counts": {
            **dict(stats),
            "crime_nodes": len(crime_nodes),
            "crime_edges": len(crime_edges),
            "defined_in_edges": sum(1 for e in crime_edges if e.get("relation") == "DEFINED_IN"),
            "belongs_to_chapter_edges": sum(1 for e in crime_edges if e.get("relation") == "BELONGS_TO_CHAPTER"),
        },
        "samples": {
            "crime_samples": crime_samples,
            "skipped_non_crime_article_samples": skipped_samples,
        },
        "validation": validation,
    }

    write_json(report_path, report)

    return report


def dedupe_nodes(nodes: List[Dict[str, Any]], id_field: str) -> List[Dict[str, Any]]:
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
        description="Extract Crime nodes and Crime relations from LawArticle nodes."
    )

    parser.add_argument(
        "--articles-path",
        type=str,
        default=str(DEFAULT_ARTICLES_PATH),
        help="Path to law_articles.jsonl from detail folder.",
    )

    parser.add_argument(
        "--chapters-path",
        type=str,
        default=str(DEFAULT_CHAPTERS_PATH),
        help="Path to law_chapters.jsonl from structure folder.",
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(DEFAULT_OUTPUT_DIR),
        help="Output directory for crime extraction files.",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    report = extract_crimes(
        articles_path=Path(args.articles_path),
        chapters_path=Path(args.chapters_path),
        output_dir=Path(args.output_dir),
    )

    print("=" * 80)
    print("CRIME EXTRACTION DONE")
    print("=" * 80)
    print(f"Articles input : {report['input_files']['law_articles']}")
    print(f"Chapters input : {report['input_files']['law_chapters']}")
    print("-" * 80)

    counts = report["counts"]

    print(f"Total articles                         : {counts.get('total_articles', 0)}")
    print(f"Crime nodes created                    : {counts.get('crime_nodes', 0)}")
    print(f"Crime articles                         : {counts.get('article_type_crime_article', 0)}")
    print(f"General articles                       : {counts.get('article_type_general_article', 0)}")
    print(f"DEFINED_IN edges                       : {counts.get('defined_in_edges', 0)}")
    print(f"BELONGS_TO_CHAPTER edges               : {counts.get('belongs_to_chapter_edges', 0)}")
    print(f"Crime individual only                  : {counts.get('crime_individual_only', 0)}")
    print(f"Crime with commercial legal entity     : {counts.get('crime_with_commercial_legal_entity', 0)}")
    print("-" * 80)

    validation = report["validation"]
    print(f"Validation valid                       : {validation.get('valid')}")
    print(f"Validation errors                      : {validation.get('error_count')}")
    print(f"Validation warnings                    : {validation.get('warning_count')}")

    if validation.get("errors"):
        print("\nValidation errors:")
        for err in validation["errors"][:20]:
            print(f"- {err}")

    if validation.get("warnings"):
        print("\nValidation warnings:")
        for warn in validation["warnings"][:20]:
            print(f"- {warn}")

    print("-" * 80)
    print("Output files:")
    for name, path in report["output_files"].items():
        print(f"- {name}: {path}")

    print("=" * 80)


if __name__ == "__main__":
    main()