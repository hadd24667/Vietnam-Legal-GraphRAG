"""
Import Legal KG JSONL files into Neo4j.

Input:
  - data/kg/kg_nodes.jsonl
  - data/kg/kg_edges.jsonl

Neo4j model:
  (:Crime {kg_id: "...", ...})
  (:Crime)-[:DEFINED_IN {...}]->(:LawArticle)

Install:
  pip install neo4j

Run examples:
  python scripts/import_kg_to_neo4j.py --password your_password --dry-run
  python scripts/import_kg_to_neo4j.py --password your_password --clear
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

try:
    from neo4j import GraphDatabase
except ImportError as exc:
    raise SystemExit(
        "Missing dependency: neo4j\n"
        "Install it with:\n"
        "  pip install neo4j\n"
    ) from exc


DEFAULT_NODES_PATH = Path("data/kg/kg_nodes.jsonl")
DEFAULT_EDGES_PATH = Path("data/kg/kg_edges.jsonl")
DEFAULT_REPORT_PATH = Path("data/kg/neo4j_import_report.json")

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

SAFE_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def read_jsonl(path: Path) -> Iterable[Dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_no}: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"Expected JSON object at {path}:{line_no}")
            yield obj


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def unwrap_record(row: Dict[str, Any]) -> Dict[str, Any]:
    props = row.get("properties")
    if isinstance(props, dict):
        merged = dict(props)
        for k, v in row.items():
            if k != "properties":
                merged[k] = v
        return merged
    return row


def assert_safe_name(name: str, kind: str) -> str:
    """Labels and relationship types cannot be parameterized in Cypher."""
    if not SAFE_NAME_RE.match(name):
        raise ValueError(f"Unsafe {kind}: {name!r}")
    return name


def is_primitive(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool))


def sanitize_property_value(value: Any) -> Any:
    """Neo4j properties must be primitives or arrays of primitives."""
    if value is None:
        return None
    if is_primitive(value):
        return value
    if isinstance(value, list):
        clean_items = [item for item in value if item is not None]
        if not clean_items:
            return []
        if all(is_primitive(item) for item in clean_items):
            item_types = {type(item).__name__ for item in clean_items}
            if len(item_types) == 1:
                return clean_items
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def sanitize_properties(row: Dict[str, Any]) -> Dict[str, Any]:
    props: Dict[str, Any] = {}
    for key, value in row.items():
        if key == "properties":
            continue
        safe_key = as_str(key)
        if not safe_key:
            continue
        safe_key = re.sub(r"[^A-Za-z0-9_]", "_", safe_key)
        sanitized = sanitize_property_value(value)
        if sanitized is not None:
            props[safe_key] = sanitized
    return props


def get_node_type(row: Dict[str, Any]) -> str:
    row = unwrap_record(row)
    return as_str(row.get("node_type") or row.get("type") or row.get("label"))


def get_node_id(row: Dict[str, Any], node_type: str) -> str:
    row = unwrap_record(row)
    for field in ("kg_id", "id", "node_id"):
        if as_str(row.get(field)):
            return as_str(row.get(field))

    id_field = NODE_ID_FIELDS.get(node_type)
    if id_field and as_str(row.get(id_field)):
        return as_str(row.get(id_field))

    for field in (
        "code_id", "part_id", "chapter_id", "section_id", "subsection_id",
        "article_id", "clause_id", "point_id", "crime_id", "penalty_type_id",
        "penalty_id", "circumstance_id", "condition_id", "rule_id",
        "measure_id", "subject_id", "chunk_id",
    ):
        if as_str(row.get(field)):
            return as_str(row.get(field))
    return ""


def normalize_node(row: Dict[str, Any]) -> Dict[str, Any]:
    row = unwrap_record(row)
    node_type = get_node_type(row)
    if not node_type:
        raise ValueError(f"Node missing node_type: {row}")
    node_type = assert_safe_name(node_type, "node label")

    kg_id = get_node_id(row, node_type)
    if not kg_id:
        raise ValueError(f"Node missing id for type={node_type}: {row}")

    props = sanitize_properties(row)
    props["kg_id"] = kg_id
    props["node_type"] = node_type

    return {"kg_id": kg_id, "node_type": node_type, "props": props}


def normalize_edge(row: Dict[str, Any]) -> Dict[str, Any]:
    row = unwrap_record(row)
    source_id = as_str(row.get("source_id") or row.get("source") or row.get("from") or row.get("start_id"))
    target_id = as_str(row.get("target_id") or row.get("target") or row.get("to") or row.get("end_id"))
    source_type = as_str(row.get("source_type"))
    target_type = as_str(row.get("target_type"))
    relation = as_str(row.get("relation") or row.get("relation_type") or row.get("type") or row.get("label"))

    if not source_id or not target_id or not relation:
        raise ValueError(f"Edge missing source_id/target_id/relation: {row}")
    if not source_type or not target_type:
        raise ValueError(f"Edge missing source_type/target_type: {row}")

    source_type = assert_safe_name(source_type, "source label")
    target_type = assert_safe_name(target_type, "target label")
    relation = assert_safe_name(relation, "relationship type")

    props = sanitize_properties(row)
    props["relation"] = relation

    return {
        "source_id": source_id,
        "source_type": source_type,
        "relation": relation,
        "target_id": target_id,
        "target_type": target_type,
        "props": props,
    }


def chunks(items: List[Dict[str, Any]], size: int) -> Iterable[List[Dict[str, Any]]]:
    for i in range(0, len(items), size):
        yield items[i:i + size]


def run_write(session, query: str, parameters: Dict[str, Any] | None = None) -> None:
    parameters = parameters or {}
    session.execute_write(lambda tx: tx.run(query, **parameters).consume())


def clear_database(session) -> None:
    print("Clearing existing graph...")
    run_write(session, "MATCH ()-[r]->() DELETE r")
    run_write(session, "MATCH (n) DELETE n")


def create_constraints(session, labels: Iterable[str]) -> None:
    print("Creating constraints...")
    for label in sorted(set(labels)):
        label = assert_safe_name(label, "node label")
        constraint_name = assert_safe_name(f"constraint_{label}_kg_id", "constraint name")
        query = (
            f"CREATE CONSTRAINT {constraint_name} IF NOT EXISTS "
            f"FOR (n:`{label}`) REQUIRE n.kg_id IS UNIQUE"
        )
        run_write(session, query)


def import_nodes(session, nodes_by_type: Dict[str, List[Dict[str, Any]]], batch_size: int) -> Dict[str, int]:
    print("Importing nodes...")
    counts: Dict[str, int] = {}
    for node_type, rows in sorted(nodes_by_type.items()):
        label = assert_safe_name(node_type, "node label")
        query = (
            f"UNWIND $rows AS row "
            f"MERGE (n:`{label}` {{kg_id: row.kg_id}}) "
            f"SET n += row.props"
        )
        imported = 0
        for batch in chunks(rows, batch_size):
            run_write(session, query, {"rows": batch})
            imported += len(batch)
        counts[node_type] = imported
        print(f"  - {node_type}: {imported}")
    return counts


def import_edges(
    session,
    edges_by_pattern: Dict[Tuple[str, str, str], List[Dict[str, Any]]],
    batch_size: int,
) -> Dict[str, int]:
    print("Importing relationships...")
    relation_counts: Counter[str] = Counter()
    for (source_type, relation, target_type), rows in sorted(edges_by_pattern.items()):
        source_label = assert_safe_name(source_type, "source label")
        rel_type = assert_safe_name(relation, "relationship type")
        target_label = assert_safe_name(target_type, "target label")
        query = (
            f"UNWIND $rows AS row "
            f"MATCH (s:`{source_label}` {{kg_id: row.source_id}}) "
            f"MATCH (t:`{target_label}` {{kg_id: row.target_id}}) "
            f"MERGE (s)-[r:`{rel_type}`]->(t) "
            f"SET r += row.props"
        )
        imported = 0
        for batch in chunks(rows, batch_size):
            run_write(session, query, {"rows": batch})
            imported += len(batch)
        relation_counts[relation] += imported
        print(f"  - ({source_type})-[:{relation}]->({target_type}): {imported}")
    return dict(relation_counts)


def get_db_counts(session) -> Dict[str, Any]:
    node_count = session.run("MATCH (n) RETURN count(n) AS count").single()["count"]
    rel_count = session.run("MATCH ()-[r]->() RETURN count(r) AS count").single()["count"]
    labels = session.run(
        """
        MATCH (n)
        UNWIND labels(n) AS label
        RETURN label, count(*) AS count
        ORDER BY label
        """
    ).data()
    relationships = session.run(
        """
        MATCH ()-[r]->()
        RETURN type(r) AS relation, count(*) AS count
        ORDER BY relation
        """
    ).data()
    return {
        "node_count": node_count,
        "relationship_count": rel_count,
        "nodes_by_label": {row["label"]: row["count"] for row in labels},
        "relationships_by_type": {row["relation"]: row["count"] for row in relationships},
    }


def load_nodes(nodes_path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    normalized_nodes: List[Dict[str, Any]] = []
    nodes_by_type: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    seen = set()
    for raw in read_jsonl(nodes_path):
        node = normalize_node(raw)
        key = (node["node_type"], node["kg_id"])
        if key in seen:
            continue
        seen.add(key)
        normalized_nodes.append(node)
        nodes_by_type[node["node_type"]].append(node)
    return normalized_nodes, dict(nodes_by_type)


def load_edges(edges_path: Path) -> Tuple[List[Dict[str, Any]], Dict[Tuple[str, str, str], List[Dict[str, Any]]]]:
    normalized_edges: List[Dict[str, Any]] = []
    edges_by_pattern: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    seen = set()
    for raw in read_jsonl(edges_path):
        edge = normalize_edge(raw)
        key = (
            edge["source_type"],
            edge["source_id"],
            edge["relation"],
            edge["target_type"],
            edge["target_id"],
        )
        if key in seen:
            continue
        seen.add(key)
        normalized_edges.append(edge)
        pattern = (edge["source_type"], edge["relation"], edge["target_type"])
        edges_by_pattern[pattern].append(edge)
    return normalized_edges, dict(edges_by_pattern)


def validate_loaded_data(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    node_keys = {(n["node_type"], n["kg_id"]) for n in nodes}
    node_id_to_types: Dict[str, set] = defaultdict(set)
    for node in nodes:
        node_id_to_types[node["kg_id"]].add(node["node_type"])
    for edge in edges:
        source_key = (edge["source_type"], edge["source_id"])
        target_key = (edge["target_type"], edge["target_id"])
        if source_key not in node_keys:
            errors.append(
                f"Missing source node: ({edge['source_type']} kg_id={edge['source_id']}) "
                f"for relation={edge['relation']}"
            )
        if target_key not in node_keys:
            errors.append(
                f"Missing target node: ({edge['target_type']} kg_id={edge['target_id']}) "
                f"for relation={edge['relation']}"
            )
    for kg_id, labels in node_id_to_types.items():
        if len(labels) > 1:
            warnings.append(f"Same kg_id appears under multiple labels: {kg_id} labels={sorted(labels)}")
    return {
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors[:100],
        "warnings": warnings[:100],
    }


def import_kg(args: argparse.Namespace) -> Dict[str, Any]:
    nodes_path = Path(args.nodes)
    edges_path = Path(args.edges)
    report_path = Path(args.report)
    nodes, nodes_by_type = load_nodes(nodes_path)
    edges, edges_by_pattern = load_edges(edges_path)
    validation = validate_loaded_data(nodes, edges)
    nodes_by_type_counts = {k: len(v) for k, v in sorted(nodes_by_type.items())}
    edges_by_relation_counts = Counter(edge["relation"] for edge in edges)

    if args.dry_run:
        report = {
            "status": "dry_run",
            "input_files": {"nodes": str(nodes_path), "edges": str(edges_path)},
            "counts": {
                "nodes": len(nodes),
                "edges": len(edges),
                "nodes_by_type": nodes_by_type_counts,
                "edges_by_relation": dict(sorted(edges_by_relation_counts.items())),
            },
            "validation": validation,
        }
        write_json(report_path, report)
        return report

    if not validation["valid"]:
        report = {
            "status": "failed_before_import",
            "input_files": {"nodes": str(nodes_path), "edges": str(edges_path)},
            "counts": {
                "nodes": len(nodes),
                "edges": len(edges),
                "nodes_by_type": nodes_by_type_counts,
                "edges_by_relation": dict(sorted(edges_by_relation_counts.items())),
            },
            "validation": validation,
        }
        write_json(report_path, report)
        return report

    driver = GraphDatabase.driver(args.uri, auth=(args.user, args.password))
    try:
        with driver.session(database=args.database) as session:
            session.run("RETURN 1 AS ok").single()
            if args.clear:
                clear_database(session)
            create_constraints(session, nodes_by_type.keys())
            imported_node_counts = import_nodes(session, nodes_by_type, args.batch_size)
            imported_edge_counts = import_edges(session, edges_by_pattern, args.batch_size)
            db_counts = get_db_counts(session)
    finally:
        driver.close()

    report = {
        "status": "done",
        "neo4j": {
            "uri": args.uri,
            "database": args.database,
            "user": args.user,
            "clear_before_import": args.clear,
        },
        "input_files": {"nodes": str(nodes_path), "edges": str(edges_path)},
        "input_counts": {
            "nodes": len(nodes),
            "edges": len(edges),
            "nodes_by_type": nodes_by_type_counts,
            "edges_by_relation": dict(sorted(edges_by_relation_counts.items())),
        },
        "imported_counts": {
            "nodes_by_type": imported_node_counts,
            "edges_by_relation": imported_edge_counts,
        },
        "database_counts": db_counts,
        "validation": validation,
        "output_files": {"report": str(report_path)},
    }
    write_json(report_path, report)
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import Legal KG JSONL files into Neo4j.")
    parser.add_argument("--nodes", default=str(DEFAULT_NODES_PATH), help="Path to kg_nodes.jsonl.")
    parser.add_argument("--edges", default=str(DEFAULT_EDGES_PATH), help="Path to kg_edges.jsonl.")
    parser.add_argument("--report", default=str(DEFAULT_REPORT_PATH), help="Path to write import report JSON.")
    parser.add_argument("--uri", default="bolt://localhost:7687", help="Neo4j Bolt URI.")
    parser.add_argument("--user", default="neo4j", help="Neo4j username.")
    parser.add_argument("--password", required=True, help="Neo4j password.")
    parser.add_argument("--database", default="neo4j", help="Neo4j database name.")
    parser.add_argument("--batch-size", type=int, default=1000, help="Batch size.")
    parser.add_argument("--clear", action="store_true", help="Delete existing graph before import.")
    parser.add_argument("--dry-run", action="store_true", help="Validate files without importing.")
    return parser.parse_args()


def main() -> None:
    report = import_kg(parse_args())
    print("=" * 80)
    print("NEO4J KG IMPORT")
    print("=" * 80)
    print(f"Status: {report['status']}")
    print("-" * 80)
    counts = report.get("input_counts") or report.get("counts") or {}
    print(f"Input nodes: {counts.get('nodes', 0)}")
    print(f"Input edges: {counts.get('edges', 0)}")
    validation = report.get("validation", {})
    print(f"Validation valid   : {validation.get('valid')}")
    print(f"Validation errors  : {validation.get('error_count')}")
    print(f"Validation warnings: {validation.get('warning_count')}")
    if validation.get("errors"):
        print("\nValidation errors:")
        for err in validation["errors"][:20]:
            print(f"- {err}")
    if validation.get("warnings"):
        print("\nValidation warnings:")
        for warn in validation["warnings"][:20]:
            print(f"- {warn}")
    if report["status"] == "done":
        db_counts = report["database_counts"]
        print("-" * 80)
        print(f"Neo4j nodes        : {db_counts.get('node_count')}")
        print(f"Neo4j relationships: {db_counts.get('relationship_count')}")
    print("-" * 80)
    for name, path in report.get("output_files", {}).items():
        print(f"- {name}: {path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
