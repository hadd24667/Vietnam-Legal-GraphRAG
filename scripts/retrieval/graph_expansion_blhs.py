#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Graph expansion for BLHS GraphRAG.

Purpose:
    Expand grounded KG nodes through legal relation whitelist.

Input:
    --grounding-json output from graph_grounding_blhs.py

Output:
    JSON containing:
        - seed_nodes
        - expanded_nodes
        - expanded_edges
        - supporting_chunks

Default:
    max_hops = 1
    relation whitelist excludes Chunk traversal by default.
    It collects supporting chunks after expansion using REPRESENTS / MENTIONS.

Example:
    python scripts/retrieval/graph_expansion_blhs.py ^
      --grounding-json data/eval/graph_grounding/Q02_grounding.json ^
      --max-hops 1 ^
      --output-json data/eval/graph_expansion/Q02_expansion.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
    "penalty_type",
    "penalty_min",
    "penalty_max",
    "circumstance_id",
    "canonical_name",
    "normalized_text",
    "circumstance_type",
    "rule_id",
    "rule_type",
    "condition_id",
    "measure_id",
    "citation_label",
]


# Keep this list small and legally meaningful.
# REPRESENTS / MENTIONS are handled separately in collect_supporting_chunks().
DEFAULT_EXPANSION_RELATIONS: List[str] = [
    "DEFINED_IN",
    "BELONGS_TO_CHAPTER",
    "APPLIES_TO",
    "HAS_ARTICLE",
    "HAS_CLAUSE",
    "HAS_POINT",
    "DEFINES_PENALTY_TYPE",
    "HAS_PENALTY_FRAME",
    "HAS_ADDITIONAL_PENALTY",
    "HAS_PENALTY_TYPE",
    "DESCRIBES_CIRCUMSTANCE",
    "HAS_QUALIFYING_CIRCUMSTANCE",
    "HAS_SENTENCING_CIRCUMSTANCE",
    "APPLIES_WHEN",
    "AFFECTS_SENTENCING",
    "DESCRIBES_CONDITION",
    "DEFINES_LEGAL_RULE",
    "HAS_CONDITION",
    "DEFINES_JUDICIAL_MEASURE",
]


OPTIONAL_CHUNK_RELATIONS: List[str] = [
    "REPRESENTS",
    "MENTIONS",
]


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def compact_props(props: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(props, dict):
        return {}

    compact: Dict[str, Any] = {}
    for key in DISPLAY_FIELDS:
        if key in props and props[key] not in (None, ""):
            compact[key] = props[key]

    for key, value in props.items():
        if key in compact:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            compact[key] = value

    return compact


def canonical_id(labels: List[str], props: Dict[str, Any]) -> Optional[str]:
    for label in labels:
        id_field = ID_FIELDS_BY_LABEL.get(label)
        if id_field and props.get(id_field):
            return str(props[id_field])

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


def edge_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "edge_key": raw.get("edge_key"),
        "relation_type": raw.get("relation_type"),
        "source_internal_id": raw.get("source_internal_id"),
        "target_internal_id": raw.get("target_internal_id"),
        "source_canonical_id": raw.get("source_canonical_id"),
        "target_canonical_id": raw.get("target_canonical_id"),
        "source_labels": raw.get("source_labels") or [],
        "target_labels": raw.get("target_labels") or [],
        "source_properties": compact_props(raw.get("source_properties") or {}),
        "target_properties": compact_props(raw.get("target_properties") or {}),
        "distance": raw.get("distance"),
    }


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


def dedupe_edges(edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: Set[str] = set()
    output: List[Dict[str, Any]] = []

    for edge in edges:
        key = str(edge.get("edge_key"))
        if not key or key in seen:
            continue
        seen.add(key)
        output.append(edge)

    return output


def validate_relation_names(relations: List[str]) -> List[str]:
    cleaned: List[str] = []
    for rel in relations:
        rel = rel.strip()
        if not rel:
            continue
        if not rel.replace("_", "").isalnum():
            raise ValueError(f"Invalid relationship name: {rel}")
        cleaned.append(rel)
    return cleaned


def relation_pattern(relations: List[str], max_hops: int) -> str:
    rels = validate_relation_names(relations)
    if not rels:
        raise ValueError("Relation whitelist is empty.")

    # Neo4j 5+ syntax:
    # Correct: [:REL_A|REL_B|REL_C*1..2]
    # Wrong  : [:REL_A|:REL_B|:REL_C*1..2]
    return ":" + "|".join(rels) + f"*1..{max_hops}"


def load_seed_nodes_from_grounding(path: Path, max_seed_nodes: int) -> List[Dict[str, Any]]:
    payload = read_json(path)
    nodes = payload.get("grounded_nodes") or []

    output: List[Dict[str, Any]] = []
    seen: Set[int] = set()

    for node in nodes:
        internal_id = node.get("internal_id")
        if internal_id is None:
            continue
        internal_id = int(internal_id)
        if internal_id in seen:
            continue
        seen.add(internal_id)
        output.append(node)
        if len(output) >= max_seed_nodes:
            break

    return output

def infer_focus_article_no(seed_nodes):
    counts = {}
    for n in seed_nodes:
        props = n.get("properties", {})
        article_no = props.get("article_no")
        if article_no:
            counts[article_no] = counts.get(article_no, 0) + 1

    if not counts:
        return None

    return max(counts.items(), key=lambda x: x[1])[0]


def filter_seed_nodes_by_article(seed_nodes, focus_article_no):
    if not focus_article_no:
        return seed_nodes

    kept = []
    for n in seed_nodes:
        props = n.get("properties", {})
        article_no = props.get("article_no")

        # Giữ node cùng điều luật trọng tâm
        if article_no == focus_article_no:
            kept.append(n)

    return kept

class GraphExpander:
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

    def expand(
        self,
        seed_internal_ids: List[int],
        max_hops: int = 1,
        limit_edges: int = 500,
        relations: Optional[List[str]] = None,
        include_chunk_relations_in_expansion: bool = False,
    ) -> Dict[str, Any]:
        if max_hops < 1 or max_hops > 3:
            raise ValueError("max_hops should be 1, 2, or 3. Recommended: 1.")

        rels = relations or DEFAULT_EXPANSION_RELATIONS
        if include_chunk_relations_in_expansion:
            rels = rels + OPTIONAL_CHUNK_RELATIONS

        rel_pattern = relation_pattern(rels, max_hops)

        # Direction is undirected because legal query can start from either semantic or structure nodes.
        # We extract actual direction using startNode(r), endNode(r).
        query = f"""
        MATCH (s)
        WHERE id(s) IN $seed_ids

        MATCH path = (s)-[{rel_pattern}]-(t)
        WITH path, length(path) AS distance
        UNWIND relationships(path) AS r
        WITH DISTINCT r, distance

        WITH
          startNode(r) AS a,
          endNode(r) AS b,
          r,
          distance
        RETURN DISTINCT
          id(r) AS rel_internal_id,
          type(r) AS relation_type,

          id(a) AS source_internal_id,
          labels(a) AS source_labels,
          properties(a) AS source_properties,

          id(b) AS target_internal_id,
          labels(b) AS target_labels,
          properties(b) AS target_properties,

          distance
        LIMIT $limit_edges
        """

        with self._session() as session:
            records = list(
                session.run(
                    query,
                    seed_ids=seed_internal_ids,
                    limit_edges=limit_edges,
                )
            )

        nodes_by_id: Dict[int, Dict[str, Any]] = {}
        edges: List[Dict[str, Any]] = []

        for rec in records:
            source_raw = {
                "internal_id": rec["source_internal_id"],
                "labels": rec["source_labels"],
                "properties": rec["source_properties"],
            }
            target_raw = {
                "internal_id": rec["target_internal_id"],
                "labels": rec["target_labels"],
                "properties": rec["target_properties"],
            }

            source_node = node_record(source_raw)
            target_node = node_record(target_raw)

            nodes_by_id[source_node["internal_id"]] = source_node
            nodes_by_id[target_node["internal_id"]] = target_node

            edge_key = (
                f"{rec['source_internal_id']}"
                f"-[{rec['relation_type']}:{rec['rel_internal_id']}]->"
                f"{rec['target_internal_id']}"
            )

            edges.append(
                edge_record(
                    {
                        "edge_key": edge_key,
                        "relation_type": rec["relation_type"],
                        "source_internal_id": rec["source_internal_id"],
                        "target_internal_id": rec["target_internal_id"],
                        "source_canonical_id": source_node.get("canonical_id"),
                        "target_canonical_id": target_node.get("canonical_id"),
                        "source_labels": rec["source_labels"],
                        "target_labels": rec["target_labels"],
                        "source_properties": rec["source_properties"],
                        "target_properties": rec["target_properties"],
                        "distance": rec["distance"],
                    }
                )
            )

        return {
            "expanded_nodes": dedupe_nodes(list(nodes_by_id.values())),
            "expanded_edges": dedupe_edges(edges),
            "config": {
                "max_hops": max_hops,
                "relations": rels,
                "limit_edges": limit_edges,
                "include_chunk_relations_in_expansion": include_chunk_relations_in_expansion,
            },
        }

    def collect_supporting_chunks(
        self,
        legal_node_internal_ids: List[int],
        limit_chunks: int = 200,
    ) -> List[Dict[str, Any]]:
        """
        Collect Chunk nodes that REPRESENT or MENTION any grounded/expanded legal node.

        This is not full context lookup yet. It only returns chunk metadata from Neo4j.
        Later collect_context_blhs.py can lookup full text from blhs_chunks_all.jsonl.
        """
        query = """
        MATCH (n)
        WHERE id(n) IN $node_ids

        OPTIONAL MATCH (ch:Chunk)-[rel:REPRESENTS|MENTIONS]->(n)
        WITH DISTINCT ch, rel, n
        WHERE ch IS NOT NULL

        RETURN
          id(ch) AS chunk_internal_id,
          labels(ch) AS chunk_labels,
          properties(ch) AS chunk_properties,
          type(rel) AS relation_type,
          id(n) AS target_internal_id,
          labels(n) AS target_labels,
          properties(n) AS target_properties
        LIMIT $limit_chunks
        """

        with self._session() as session:
            records = list(
                session.run(
                    query,
                    node_ids=legal_node_internal_ids,
                    limit_chunks=limit_chunks,
                )
            )

        chunks: List[Dict[str, Any]] = []
        seen: Set[str] = set()

        for rec in records:
            chunk_node = node_record(
                {
                    "internal_id": rec["chunk_internal_id"],
                    "labels": rec["chunk_labels"],
                    "properties": rec["chunk_properties"],
                }
            )
            target_node = node_record(
                {
                    "internal_id": rec["target_internal_id"],
                    "labels": rec["target_labels"],
                    "properties": rec["target_properties"],
                }
            )

            chunk_id = chunk_node.get("canonical_id")
            key = f"{chunk_id}|{rec['relation_type']}|{target_node.get('internal_id')}"
            if key in seen:
                continue
            seen.add(key)

            chunks.append(
                {
                    "chunk": chunk_node,
                    "relation_type": rec["relation_type"],
                    "target_node": target_node,
                }
            )

        return chunks


def print_summary(payload: Dict[str, Any]) -> None:
    print("=" * 80)
    print("GRAPH EXPANSION BLHS")
    print("=" * 80)

    print(f"Seed nodes       : {len(payload.get('seed_nodes', []))}")
    print(f"Expanded nodes   : {len(payload.get('expanded_nodes', []))}")
    print(f"Expanded edges   : {len(payload.get('expanded_edges', []))}")
    print(f"Support chunks   : {len(payload.get('supporting_chunks', []))}")

    print("\nExpanded nodes preview:")
    for node in payload.get("expanded_nodes", [])[:25]:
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

    print("\nEdges preview:")
    for edge in payload.get("expanded_edges", [])[:25]:
        print(
            f"  - {edge.get('source_canonical_id') or edge.get('source_internal_id')} "
            f"-[:{edge.get('relation_type')}]-> "
            f"{edge.get('target_canonical_id') or edge.get('target_internal_id')}"
        )

    print("\nSupporting chunks preview:")
    for item in payload.get("supporting_chunks", [])[:20]:
        ch = item.get("chunk", {})
        props = ch.get("properties") or {}
        print(
            f"  - {props.get('chunk_id') or ch.get('canonical_id')} "
            f"| {props.get('chunk_type')} "
            f"| {props.get('citation_label')} "
            f"| via {item.get('relation_type')}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Expand grounded BLHS KG nodes through legal relations.")
    parser.add_argument("--grounding-json", type=Path, required=True, help="Output from graph_grounding_blhs.py.")
    parser.add_argument("--max-hops", type=int, default=1, help="Expansion hops. Recommended: 1.")
    parser.add_argument("--max-seed-nodes", type=int, default=50, help="Max grounded nodes used as expansion seeds.")
    parser.add_argument("--limit-edges", type=int, default=500, help="Max expanded edges returned.")
    parser.add_argument("--limit-chunks", type=int, default=200, help="Max supporting chunks returned.")
    parser.add_argument(
        "--include-chunk-relations-in-expansion",
        action="store_true",
        help="Include REPRESENTS/MENTIONS inside expansion traversal. Usually keep off to reduce noise.",
    )
    parser.add_argument(
        "--relations",
        default=None,
        help=(
            "Optional comma-separated relation whitelist. "
            "Default uses legal expansion relations excluding REPRESENTS/MENTIONS."
        ),
    )

    parser.add_argument("--neo4j-uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--neo4j-user", default=os.getenv("NEO4J_USER", "neo4j"))
    parser.add_argument("--neo4j-password", default=os.getenv("NEO4J_PASSWORD", "password"))
    parser.add_argument("--neo4j-database", default=os.getenv("NEO4J_DATABASE", None))

    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("data/eval/graph_expansion/expansion_result.json"),
    )

    args = parser.parse_args()

    seed_nodes = load_seed_nodes_from_grounding(args.grounding_json, args.max_seed_nodes)

    focus_article_no = infer_focus_article_no(seed_nodes)
    seed_nodes = filter_seed_nodes_by_article(seed_nodes, focus_article_no)

    print(f"Focus article_no: {focus_article_no}")
    print(f"Filtered seed nodes: {len(seed_nodes)}")
    
    seed_internal_ids = [int(n["internal_id"]) for n in seed_nodes if n.get("internal_id") is not None]

    if not seed_internal_ids:
        raise ValueError("No seed internal_ids found in grounding JSON.")

    custom_relations = None
    if args.relations:
        custom_relations = [x.strip() for x in args.relations.split(",") if x.strip()]

    expander = GraphExpander(
        uri=args.neo4j_uri,
        user=args.neo4j_user,
        password=args.neo4j_password,
        database=args.neo4j_database,
    )

    try:
        expanded = expander.expand(
            seed_internal_ids=seed_internal_ids,
            max_hops=args.max_hops,
            limit_edges=args.limit_edges,
            relations=custom_relations,
            include_chunk_relations_in_expansion=args.include_chunk_relations_in_expansion,
        )

        # Collect chunks for both seed and expanded legal nodes.
        legal_node_ids: Set[int] = set(seed_internal_ids)
        for node in expanded["expanded_nodes"]:
            labels = node.get("labels") or []
            if "Chunk" not in labels and node.get("internal_id") is not None:
                legal_node_ids.add(int(node["internal_id"]))

        supporting_chunks = expander.collect_supporting_chunks(
            legal_node_internal_ids=sorted(legal_node_ids),
            limit_chunks=args.limit_chunks,
        )

    finally:
        expander.close()

    payload = {
        "grounding_json": str(args.grounding_json),
        "seed_nodes": seed_nodes,
        "expanded_nodes": expanded["expanded_nodes"],
        "expanded_edges": expanded["expanded_edges"],
        "supporting_chunks": supporting_chunks,
        "config": expanded["config"],
        "stats": {
            "seed_node_count": len(seed_nodes),
            "expanded_node_count": len(expanded["expanded_nodes"]),
            "expanded_edge_count": len(expanded["expanded_edges"]),
            "supporting_chunk_count": len(supporting_chunks),
        },
    }

    save_json(args.output_json, payload)
    print_summary(payload)
    print(f"\nSaved expansion JSON: {args.output_json}")


if __name__ == "__main__":
    main()