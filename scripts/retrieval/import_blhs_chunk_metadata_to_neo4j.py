#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
import_blhs_chunk_metadata_to_neo4j.py

Import lightweight Chunk metadata and Chunk-KG edges for BLHS GraphRAG.

Inputs:
  data/processed/chunks/blhs_chunk_nodes.jsonl
  data/processed/chunks/blhs_chunk_edges.jsonl

Neo4j stores only lightweight Chunk metadata. Full text remains in:
  data/processed/chunks/blhs_chunks_all.jsonl

PowerShell example:
  $PY="C:\\Users\\hadd\\miniconda3\\envs\\vku-graphrag-py310\\python.exe"
  & $PY scripts/retrieval/import_blhs_chunk_metadata_to_neo4j.py `
    --neo4j-uri bolt://localhost:7687 `
    --neo4j-user neo4j `
    --neo4j-password 12345678 `
    --neo4j-database criminallegalkg `
    --chunk-nodes data/processed/chunks/blhs_chunk_nodes.jsonl `
    --chunk-edges data/processed/chunks/blhs_chunk_edges.jsonl `
    --clear-existing
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from neo4j import GraphDatabase
except ImportError:
    GraphDatabase = None

SUPPORTED_RELATION_TYPES = {"REPRESENTS", "MENTIONS"}

TARGET_TYPE_CONFIG: Dict[str, Tuple[str, str]] = {
    "LawArticle": ("LawArticle", "article_id"),
    "Clause": ("Clause", "clause_id"),
    "Point": ("Point", "point_id"),
    "Crime": ("Crime", "crime_id"),
    "PenaltyType": ("PenaltyType", "penalty_type_id"),
    "PenaltyFrame": ("PenaltyFrame", "penalty_id"),
    "AdditionalPenalty": ("AdditionalPenalty", "penalty_id"),
    "QualifyingCircumstance": ("QualifyingCircumstance", "circumstance_id"),
    "SentencingCircumstance": ("SentencingCircumstance", "circumstance_id"),
    "Condition": ("Condition", "condition_id"),
    "LegalRule": ("LegalRule", "rule_id"),
    "JudicialMeasure": ("JudicialMeasure", "measure_id"),
    "LegalSubject": ("LegalSubject", "subject_id"),
}


def clean_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_no}: {exc}") from exc
    return rows


def chunked(items: Sequence[Dict[str, Any]], batch_size: int) -> Iterable[List[Dict[str, Any]]]:
    for i in range(0, len(items), batch_size):
        yield list(items[i : i + batch_size])


def normalize_chunk_node(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "chunk_id": clean_text(row.get("chunk_id")),
        "chunk_type": clean_text(row.get("chunk_type")),
        "source_id": clean_text(row.get("source_id")),
        "article_no": clean_text(row.get("article_no")),
        "clause_no": clean_text(row.get("clause_no")),
        "point_no": clean_text(row.get("point_no")),
        "citation_label": clean_text(row.get("citation_label")),
        "text_preview": clean_text(row.get("text_preview")),
    }


def normalize_chunk_edge(row: Dict[str, Any]) -> Dict[str, Any]:
    props = row.get("properties")
    if props is not None and not isinstance(props, dict):
        props = {"value": props}
    return {
        "source_id": clean_text(row.get("source_id")),
        "source_type": clean_text(row.get("source_type")) or "Chunk",
        "relation_type": clean_text(row.get("relation_type")),
        "target_id": clean_text(row.get("target_id")),
        "target_type": clean_text(row.get("target_type")),
        "properties": props or {},
    }


def validate_inputs(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    errors: List[str] = []
    normalized_nodes = [normalize_chunk_node(row) for row in nodes]
    normalized_edges = [normalize_chunk_edge(row) for row in edges]

    node_ids = set()
    duplicate_node_ids = []
    for i, row in enumerate(normalized_nodes, start=1):
        cid = row.get("chunk_id")
        if not cid:
            errors.append(f"Node row #{i} missing chunk_id")
            continue
        if cid in node_ids:
            duplicate_node_ids.append(cid)
        node_ids.add(cid)

    if duplicate_node_ids:
        errors.append(f"Duplicate chunk_id in nodes. Sample: {sorted(set(duplicate_node_ids))[:10]}")

    for i, row in enumerate(normalized_edges, start=1):
        sid = row.get("source_id")
        rel = row.get("relation_type")
        tid = row.get("target_id")
        ttype = row.get("target_type")
        if row.get("source_type") != "Chunk":
            errors.append(f"Edge row #{i} has non-Chunk source_type: {row.get('source_type')}")
        if not sid:
            errors.append(f"Edge row #{i} missing source_id")
        elif sid not in node_ids:
            errors.append(f"Edge row #{i} source_id not found in chunk nodes: {sid}")
        if rel not in SUPPORTED_RELATION_TYPES:
            errors.append(f"Edge row #{i} has unsupported relation_type: {rel}")
        if not tid:
            errors.append(f"Edge row #{i} missing target_id")
        if ttype not in TARGET_TYPE_CONFIG:
            errors.append(f"Edge row #{i} has unsupported target_type: {ttype}")

    return normalized_nodes, normalized_edges, errors


class ChunkMetadataImporter:
    def __init__(self, uri: str, user: str, password: str, database: Optional[str] = None):
        if GraphDatabase is None:
            raise RuntimeError("Missing neo4j Python driver. Install with: pip install neo4j")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database or None

    def close(self) -> None:
        self.driver.close()

    def run(self, query: str, **params: Any) -> List[Dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            result = session.run(query, **params)
            return [dict(record) for record in result]

    def execute_write(self, func, *args, **kwargs):
        with self.driver.session(database=self.database) as session:
            return session.execute_write(func, *args, **kwargs)

    def create_constraints_and_indexes(self) -> None:
        queries = [
            """
            CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS
            FOR (c:Chunk)
            REQUIRE c.chunk_id IS UNIQUE
            """,
            """
            CREATE INDEX chunk_source_id_index IF NOT EXISTS
            FOR (c:Chunk)
            ON (c.source_id)
            """,
            """
            CREATE INDEX chunk_article_no_index IF NOT EXISTS
            FOR (c:Chunk)
            ON (c.article_no)
            """,
            """
            CREATE INDEX chunk_type_index IF NOT EXISTS
            FOR (c:Chunk)
            ON (c.chunk_type)
            """,
        ]
        for q in queries:
            self.run(q)

    def clear_existing_chunks(self) -> None:
        self.run("MATCH (c:Chunk) DETACH DELETE c")

    @staticmethod
    def _import_nodes_tx(tx, rows: List[Dict[str, Any]]) -> None:
        query = """
        UNWIND $rows AS row
        MERGE (c:Chunk {chunk_id: row.chunk_id})
        SET c.chunk_type = row.chunk_type,
            c.source_id = row.source_id,
            c.article_no = row.article_no,
            c.clause_no = row.clause_no,
            c.point_no = row.point_no,
            c.citation_label = row.citation_label,
            c.text_preview = row.text_preview,
            c.updated_at = datetime()
        """
        tx.run(query, rows=rows)

    def import_nodes(self, rows: Sequence[Dict[str, Any]], batch_size: int) -> int:
        total = 0
        for batch in chunked(rows, batch_size):
            self.execute_write(self._import_nodes_tx, batch)
            total += len(batch)
            print(f"  Imported Chunk nodes: {total}/{len(rows)}")
        return total

    @staticmethod
    def _import_edges_tx(tx, rows: List[Dict[str, Any]], relation_type: str, target_label: str, target_id_field: str) -> Dict[str, int]:
        query = f"""
        UNWIND $rows AS row
        MATCH (c:Chunk {{chunk_id: row.source_id}})
        MATCH (t:{target_label} {{{target_id_field}: row.target_id}})
        MERGE (c)-[r:{relation_type}]->(t)
        SET r += row.properties,
            r.updated_at = datetime()
        RETURN count(r) AS matched_or_merged
        """
        result = tx.run(query, rows=rows).single()
        return {"matched_or_merged": result["matched_or_merged"] if result else 0}

    def import_edges(self, rows: Sequence[Dict[str, Any]], batch_size: int) -> int:
        groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
        for row in rows:
            groups[(row["relation_type"], row["target_type"])].append(row)

        imported_total = 0
        for (relation_type, target_type), group_rows in sorted(groups.items()):
            if relation_type not in SUPPORTED_RELATION_TYPES:
                raise ValueError(f"Unsupported relation_type: {relation_type}")
            if target_type not in TARGET_TYPE_CONFIG:
                raise ValueError(f"Unsupported target_type: {target_type}")

            target_label, target_id_field = TARGET_TYPE_CONFIG[target_type]
            print(f"  Importing edges {relation_type} -> {target_type}: {len(group_rows)}")
            done = 0
            for batch in chunked(group_rows, batch_size):
                self.execute_write(self._import_edges_tx, batch, relation_type, target_label, target_id_field)
                done += len(batch)
                imported_total += len(batch)
                print(f"    {done}/{len(group_rows)}")
        return imported_total

    def validation_summary(self) -> Dict[str, Any]:
        summary: Dict[str, Any] = {}
        summary["chunks_by_type"] = self.run(
            """
            MATCH (c:Chunk)
            RETURN c.chunk_type AS chunk_type, count(*) AS total
            ORDER BY total DESC
            """
        )
        summary["chunk_edges_by_type"] = self.run(
            """
            MATCH (:Chunk)-[r]->()
            WHERE type(r) IN ["REPRESENTS", "MENTIONS"]
            RETURN type(r) AS relation_type, count(*) AS total
            ORDER BY relation_type
            """
        )
        summary["chunks_missing_citation"] = self.run(
            """
            MATCH (c:Chunk)
            WHERE c.citation_label IS NULL OR trim(c.citation_label) = ""
            RETURN count(c) AS total
            """
        )[0]["total"]
        summary["canonical_chunks_without_represents"] = self.run(
            """
            MATCH (c:Chunk)
            WHERE c.chunk_type IN ["article", "clause", "point"]
              AND NOT (c)-[:REPRESENTS]->()
            RETURN count(c) AS total
            """
        )[0]["total"]
        summary["all_chunks_without_represents"] = self.run(
            """
            MATCH (c:Chunk)
            WHERE NOT (c)-[:REPRESENTS]->()
            RETURN count(c) AS total
            """
        )[0]["total"]
        summary["clause_chunks_missing_penaltyframe_mentions"] = self.run(
            """
            MATCH (cl:Clause)-[:HAS_PENALTY_FRAME]->(pf:PenaltyFrame)
            MATCH (c:Chunk)-[:REPRESENTS]->(cl)
            WHERE NOT (c)-[:MENTIONS]->(pf)
            RETURN count(*) AS total
            """
        )[0]["total"]
        summary["point_chunks_missing_circumstance_mentions"] = self.run(
            """
            MATCH (p:Point)-[:DESCRIBES_CIRCUMSTANCE]->(x)
            MATCH (c:Chunk)-[:REPRESENTS]->(p)
            WHERE NOT (c)-[:MENTIONS]->(x)
            RETURN count(*) AS total
            """
        )[0]["total"]
        return summary


def count_by_field(rows: Iterable[Dict[str, Any]], field: str) -> Dict[str, int]:
    counter = Counter()
    for row in rows:
        counter[str(row.get(field) or "UNKNOWN")] += 1
    return dict(sorted(counter.items()))


def print_summary(summary: Dict[str, Any]) -> None:
    print("\n" + "=" * 80)
    print("NEO4J VALIDATION SUMMARY")
    print("=" * 80)
    print("\nChunks by type:")
    for row in summary.get("chunks_by_type", []):
        print(f"  {row['chunk_type']}: {row['total']}")

    print("\nChunk edges by type:")
    for row in summary.get("chunk_edges_by_type", []):
        print(f"  {row['relation_type']}: {row['total']}")

    print("\nValidation checks:")
    for key, expectation in [
        ("chunks_missing_citation", "should be 0"),
        ("canonical_chunks_without_represents", "should be 0"),
        ("clause_chunks_missing_penaltyframe_mentions", "should be 0"),
        ("point_chunks_missing_circumstance_mentions", "should be 0"),
    ]:
        print(f"  {key}: {summary.get(key)} ({expectation})")
    print(f"  all_chunks_without_represents: {summary.get('all_chunks_without_represents')} (ideally 0)")


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import BLHS Chunk metadata and Chunk-KG edges into Neo4j.")
    parser.add_argument("--neo4j-uri", "--uri", dest="neo4j_uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--neo4j-user", "--user", dest="neo4j_user", default=os.getenv("NEO4J_USER", "neo4j"))
    parser.add_argument("--neo4j-password", "--password", dest="neo4j_password", default=os.getenv("NEO4J_PASSWORD"))
    parser.add_argument("--neo4j-database", "--database", dest="neo4j_database", default=os.getenv("NEO4J_DATABASE", "criminallegalkg"))
    parser.add_argument("--chunk-nodes", default="data/processed/chunks/blhs_chunk_nodes.jsonl")
    parser.add_argument("--chunk-edges", default="data/processed/chunks/blhs_chunk_edges.jsonl")
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--clear-existing", action="store_true", help="Delete existing (:Chunk) nodes before import.")
    parser.add_argument("--skip-constraints", action="store_true", help="Skip Chunk constraints/indexes creation.")
    parser.add_argument("--strict", action="store_true", help="Stop if input validation finds any issue.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if not args.neo4j_password:
        print("ERROR: Missing Neo4j password. Use --neo4j-password or set NEO4J_PASSWORD.", file=sys.stderr)
        return 2

    chunk_nodes_path = Path(args.chunk_nodes)
    chunk_edges_path = Path(args.chunk_edges)

    print("=" * 80)
    print("IMPORT BLHS CHUNK METADATA TO NEO4J")
    print("=" * 80)
    print(f"Neo4j URI      : {args.neo4j_uri}")
    print(f"Neo4j user     : {args.neo4j_user}")
    print(f"Neo4j database : {args.neo4j_database}")
    print(f"Chunk nodes    : {chunk_nodes_path}")
    print(f"Chunk edges    : {chunk_edges_path}")
    print(f"Batch size     : {args.batch_size}")
    print(f"Clear existing : {args.clear_existing}\n")

    print("[1/5] Loading JSONL files...")
    raw_nodes = load_jsonl(chunk_nodes_path)
    raw_edges = load_jsonl(chunk_edges_path)
    print(f"  Raw chunk nodes: {len(raw_nodes)}")
    print(f"  Raw chunk edges: {len(raw_edges)}")

    print("[2/5] Validating input files...")
    nodes, edges, errors = validate_inputs(raw_nodes, raw_edges)

    print("  Node counts by chunk_type:")
    for k, v in count_by_field(nodes, "chunk_type").items():
        print(f"    {k}: {v}")
    print("  Edge counts by relation_type:")
    for k, v in count_by_field(edges, "relation_type").items():
        print(f"    {k}: {v}")
    print("  Edge counts by target_type:")
    for k, v in count_by_field(edges, "target_type").items():
        print(f"    {k}: {v}")

    if errors:
        print(f"\nInput validation found {len(errors)} issue(s):")
        for err in errors[:50]:
            print(f"  - {err}")
        if len(errors) > 50:
            print(f"  ... and {len(errors) - 50} more")
        if args.strict:
            print("Stopped because --strict is enabled.", file=sys.stderr)
            return 1
        print("Continuing because --strict is not enabled.")
    else:
        print("  Input validation OK.")

    importer = ChunkMetadataImporter(args.neo4j_uri, args.neo4j_user, args.neo4j_password, args.neo4j_database)
    try:
        print("\n[3/5] Preparing Neo4j schema...")
        if not args.skip_constraints:
            importer.create_constraints_and_indexes()
            print("  Constraints/indexes ready.")
        else:
            print("  Skipped constraints/indexes.")

        if args.clear_existing:
            print("  Clearing existing Chunk nodes...")
            importer.clear_existing_chunks()
            print("  Existing Chunk nodes cleared.")

        print("\n[4/5] Importing Chunk nodes...")
        imported_nodes = importer.import_nodes(nodes, batch_size=args.batch_size)
        print(f"  Imported Chunk nodes total: {imported_nodes}")

        print("\n[5/5] Importing Chunk edges...")
        imported_edges = importer.import_edges(edges, batch_size=args.batch_size)
        print(f"  Imported Chunk edges total: {imported_edges}")

        summary = importer.validation_summary()
        print_summary(summary)
    finally:
        importer.close()

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
