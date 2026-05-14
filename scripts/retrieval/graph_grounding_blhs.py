#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Graph grounding for BLHS GraphRAG.

Purpose:
    Convert seed chunk_ids from hybrid retrieval into grounded KG nodes.

Input options:
    1) --chunk-id CHUNK_ID              single or repeated
    2) --chunk-ids "id1,id2,id3"        comma-separated
    3) --hybrid-json path/to/Q02.json   output JSON from hybrid_retrieve_blhs.py

Output:
    JSON containing:
        - seed_chunks
        - grounded_chunks
        - grounded_nodes
        - missing_chunks

Neo4j pattern:
    (c:Chunk {chunk_id: ...})-[:REPRESENTS]->(LawArticle|Clause|Point)
    (c:Chunk {chunk_id: ...})-[:MENTIONS]->(Crime|PenaltyFrame|...)

Example:
    python scripts/retrieval/graph_grounding_blhs.py ^
      --hybrid-json data/eval/hybrid_retrieval/per_query_json/Q02.json ^
      --top-k 10 ^
      --output-json data/eval/graph_grounding/Q02_grounding.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from neo4j import GraphDatabase


# Fix Windows console encoding for Vietnamese text.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


ID_FIELDS_BY_LABEL: Dict[str, str] = {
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


DISPLAY_FIELDS: List[str] = [
    "chunk_id",
    "chunk_type",
    "article_id",
    "article_no",
    "clause_id",
    "clause_no",
    "point_id",
    "point_no",
    "crime_id",
    "name",
    "title",
    "full_title",
    "penalty_id",
    "penalty_text",
    "penalty_label",
    "circumstance_id",
    "canonical_name",
    "normalized_text",
    "rule_id",
    "rule_type",
    "condition_id",
    "measure_id",
    "citation_label",
]


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def compact_props(props: Dict[str, Any]) -> Dict[str, Any]:
    """Keep important fields first, but do not throw away original properties."""
    if not isinstance(props, dict):
        return {}

    compact: Dict[str, Any] = {}
    for key in DISPLAY_FIELDS:
        if key in props and props[key] not in (None, ""):
            compact[key] = props[key]

    # Keep additional simple scalar props too.
    for key, value in props.items():
        if key in compact:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            compact[key] = value

    return compact


def canonical_id(labels: List[str], props: Dict[str, Any]) -> Optional[str]:
    """Return stable legal ID based on ontology id fields."""
    for label in labels:
        id_field = ID_FIELDS_BY_LABEL.get(label)
        if id_field and props.get(id_field):
            return str(props[id_field])

    # fallback common fields
    for field in [
        "id",
        "chunk_id",
        "article_id",
        "clause_id",
        "point_id",
        "crime_id",
        "penalty_id",
        "circumstance_id",
        "rule_id",
        "condition_id",
        "measure_id",
        "subject_id",
    ]:
        if props.get(field):
            return str(props[field])

    return None


def node_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    labels = raw.get("labels") or []
    props = raw.get("properties") or {}
    return {
        "internal_id": raw.get("internal_id"),
        "canonical_id": canonical_id(labels, props),
        "labels": labels,
        "properties": compact_props(props),
    }


def relation_node_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    out = node_record(raw)
    out["via_relation"] = raw.get("relation_type")
    out["direction"] = raw.get("direction", "OUT")
    return out


def dedupe_nodes(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: Set[str] = set()
    output: List[Dict[str, Any]] = []

    for node in nodes:
        key = str(node.get("internal_id") or node.get("canonical_id"))
        if not key or key in seen:
            continue
        seen.add(key)
        output.append(node)

    return output


def extract_seed_chunk_ids_from_hybrid_json(path: Path, top_k: int) -> List[str]:
    payload = read_json(path)

    rows: List[Any]
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = (
            payload.get("results")
            or payload.get("final_results")
            or payload.get("fused_results")
            or payload.get("chunks")
            or payload.get("retrieved_chunks")
            or []
        )
    else:
        rows = []

    chunk_ids: List[str] = []
    for row in rows[:top_k]:
        if isinstance(row, dict) and row.get("chunk_id"):
            chunk_ids.append(str(row["chunk_id"]))

    return chunk_ids


def collect_chunk_ids(args: argparse.Namespace) -> List[str]:
    chunk_ids: List[str] = []

    if args.chunk_id:
        chunk_ids.extend(args.chunk_id)

    if args.chunk_ids:
        chunk_ids.extend([x.strip() for x in args.chunk_ids.split(",") if x.strip()])

    if args.hybrid_json:
        chunk_ids.extend(extract_seed_chunk_ids_from_hybrid_json(args.hybrid_json, args.top_k))

    # Deduplicate while preserving order.
    seen: Set[str] = set()
    output: List[str] = []
    for cid in chunk_ids:
        if cid not in seen:
            seen.add(cid)
            output.append(cid)

    return output[: args.top_k]


class GraphGrounder:
    def __init__(
        self,
        uri: str,
        user: str,
        password: str,
        database: Optional[str] = None,
    ) -> None:
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database

    def close(self) -> None:
        self.driver.close()

    def _session(self):
        if self.database:
            return self.driver.session(database=self.database)
        return self.driver.session()

    def ground_chunk(self, chunk_id: str) -> Dict[str, Any]:
        query = """
        MATCH (c:Chunk {chunk_id: $chunk_id})

        OPTIONAL MATCH (c)-[rep:REPRESENTS]->(r)
        WITH c,
             collect(DISTINCT CASE
               WHEN r IS NULL THEN NULL
               ELSE {
                 internal_id: id(r),
                 labels: labels(r),
                 properties: properties(r),
                 relation_type: type(rep),
                 direction: 'OUT'
               }
             END) AS represents_raw

        OPTIONAL MATCH (c)-[men:MENTIONS]->(m)
        WITH c,
             [x IN represents_raw WHERE x IS NOT NULL] AS represents_raw,
             collect(DISTINCT CASE
               WHEN m IS NULL THEN NULL
               ELSE {
                 internal_id: id(m),
                 labels: labels(m),
                 properties: properties(m),
                 relation_type: type(men),
                 direction: 'OUT'
               }
             END) AS mentions_raw

        RETURN
          {
            internal_id: id(c),
            labels: labels(c),
            properties: properties(c)
          } AS chunk,
          represents_raw AS represents,
          [x IN mentions_raw WHERE x IS NOT NULL] AS mentions
        """

        with self._session() as session:
            record = session.run(query, chunk_id=chunk_id).single()

        if record is None:
            return {
                "chunk_id": chunk_id,
                "found": False,
                "chunk": None,
                "represents": [],
                "mentions": [],
                "grounded_nodes": [],
            }

        chunk = node_record(record["chunk"])
        represents = [relation_node_record(x) for x in record["represents"]]
        mentions = [relation_node_record(x) for x in record["mentions"]]
        grounded_nodes = dedupe_nodes(represents + mentions)

        return {
            "chunk_id": chunk_id,
            "found": True,
            "chunk": chunk,
            "represents": represents,
            "mentions": mentions,
            "grounded_nodes": grounded_nodes,
        }

    def ground_chunks(self, chunk_ids: List[str]) -> Dict[str, Any]:
        grounded_chunks: List[Dict[str, Any]] = []
        all_grounded_nodes: List[Dict[str, Any]] = []
        missing_chunks: List[str] = []

        for chunk_id in chunk_ids:
            item = self.ground_chunk(chunk_id)
            grounded_chunks.append(item)

            if not item["found"]:
                missing_chunks.append(chunk_id)
                continue

            all_grounded_nodes.extend(item["grounded_nodes"])

        all_grounded_nodes = dedupe_nodes(all_grounded_nodes)

        return {
            "seed_chunk_ids": chunk_ids,
            "grounded_chunks": grounded_chunks,
            "grounded_nodes": all_grounded_nodes,
            "missing_chunks": missing_chunks,
            "stats": {
                "seed_chunk_count": len(chunk_ids),
                "found_chunk_count": len(chunk_ids) - len(missing_chunks),
                "missing_chunk_count": len(missing_chunks),
                "grounded_node_count": len(all_grounded_nodes),
            },
        }


def print_summary(payload: Dict[str, Any]) -> None:
    stats = payload["stats"]
    print("=" * 80)
    print("GRAPH GROUNDING BLHS")
    print("=" * 80)
    print(f"Seed chunks       : {stats['seed_chunk_count']}")
    print(f"Found chunks      : {stats['found_chunk_count']}")
    print(f"Missing chunks    : {stats['missing_chunk_count']}")
    print(f"Grounded nodes    : {stats['grounded_node_count']}")

    if payload["missing_chunks"]:
        print("\nMissing chunk_ids:")
        for cid in payload["missing_chunks"]:
            print(f"  - {cid}")

    print("\nGrounded nodes preview:")
    for node in payload["grounded_nodes"][:20]:
        labels = ":".join(node.get("labels") or [])
        props = node.get("properties") or {}
        cid = node.get("canonical_id")
        label = (
            props.get("citation_label")
            or props.get("name")
            or props.get("title")
            or props.get("canonical_name")
            or props.get("penalty_text")
            or ""
        )
        print(f"  - [{labels}] {cid} | {label}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ground hybrid retrieval chunks to Neo4j KG nodes.")
    parser.add_argument("--chunk-id", action="append", help="Seed chunk_id. Can be used multiple times.")
    parser.add_argument("--chunk-ids", help="Comma-separated seed chunk_ids.")
    parser.add_argument("--hybrid-json", type=Path, help="JSON output from hybrid_retrieve_blhs.py.")
    parser.add_argument("--top-k", type=int, default=10, help="Max seed chunks to ground.")

    parser.add_argument("--neo4j-uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--neo4j-user", default=os.getenv("NEO4J_USER", "neo4j"))
    parser.add_argument("--neo4j-password", default=os.getenv("NEO4J_PASSWORD", "password"))
    parser.add_argument("--neo4j-database", default=os.getenv("NEO4J_DATABASE", None))

    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("data/eval/graph_grounding/grounding_result.json"),
    )

    args = parser.parse_args()

    chunk_ids = collect_chunk_ids(args)
    if not chunk_ids:
        raise ValueError("No seed chunk_ids provided. Use --chunk-id, --chunk-ids, or --hybrid-json.")

    grounder = GraphGrounder(
        uri=args.neo4j_uri,
        user=args.neo4j_user,
        password=args.neo4j_password,
        database=args.neo4j_database,
    )

    try:
        payload = grounder.ground_chunks(chunk_ids)
    finally:
        grounder.close()

    save_json(args.output_json, payload)
    print_summary(payload)
    print(f"\nSaved grounding JSON: {args.output_json}")


if __name__ == "__main__":
    main()