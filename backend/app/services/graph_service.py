# -*- coding: utf-8 -*-
"""Persistent Neo4j graph service for BLHS GraphRAG."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from app.config import settings


class GraphService:
    """Reusable Neo4j driver and batched graph grounding/expansion methods."""

    def __init__(
        self,
        uri: str | None = None,
        user: str | None = None,
        password: str | None = None,
        database: str | None = None,
    ) -> None:
        self.uri = uri or settings.NEO4J_URI
        self.user = user or settings.NEO4J_USER
        self.password = password or settings.NEO4J_PASSWORD
        self.database = database or settings.NEO4J_DATABASE

        from neo4j import GraphDatabase
        from scripts.retrieval import graph_expansion_blhs as expansion_mod
        from scripts.retrieval import graph_grounding_blhs as grounding_mod

        self.expansion_mod = expansion_mod
        self.grounding_mod = grounding_mod
        self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))

    def close(self) -> None:
        self.driver.close()

    def _session(self):
        if self.database:
            return self.driver.session(database=self.database)
        return self.driver.session()

    def ground_chunks(self, chunk_ids: List[str]) -> Dict[str, Any]:
        ordered_ids = list(dict.fromkeys(chunk_ids))
        if not ordered_ids:
            return {
                "seed_chunk_ids": [],
                "grounded_chunks": [],
                "grounded_nodes": [],
                "missing_chunks": [],
                "stats": {
                    "seed_chunk_count": 0,
                    "found_chunk_count": 0,
                    "missing_chunk_count": 0,
                    "grounded_node_count": 0,
                },
            }

        query = """
        MATCH (c:Chunk)
        WHERE c.chunk_id IN $chunk_ids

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
          c.chunk_id AS chunk_id,
          {
            internal_id: id(c),
            labels: labels(c),
            properties: properties(c)
          } AS chunk,
          represents_raw AS represents,
          [x IN mentions_raw WHERE x IS NOT NULL] AS mentions
        """

        with self._session() as session:
            records = list(session.run(query, chunk_ids=ordered_ids))

        by_chunk_id: Dict[str, Dict[str, Any]] = {}
        for record in records:
            chunk_id = str(record["chunk_id"])
            chunk = self.grounding_mod.node_record(record["chunk"])
            represents = [self.grounding_mod.relation_node_record(x) for x in record["represents"]]
            mentions = [self.grounding_mod.relation_node_record(x) for x in record["mentions"]]
            grounded_nodes = self.grounding_mod.dedupe_nodes(represents + mentions)
            by_chunk_id[chunk_id] = {
                "chunk_id": chunk_id,
                "found": True,
                "chunk": chunk,
                "represents": represents,
                "mentions": mentions,
                "grounded_nodes": grounded_nodes,
            }

        grounded_chunks: List[Dict[str, Any]] = []
        all_grounded_nodes: List[Dict[str, Any]] = []
        missing_chunks: List[str] = []

        for chunk_id in ordered_ids:
            item = by_chunk_id.get(chunk_id)
            if item is None:
                item = {
                    "chunk_id": chunk_id,
                    "found": False,
                    "chunk": None,
                    "represents": [],
                    "mentions": [],
                    "grounded_nodes": [],
                }
                missing_chunks.append(chunk_id)
            grounded_chunks.append(item)
            all_grounded_nodes.extend(item["grounded_nodes"])

        all_grounded_nodes = self.grounding_mod.dedupe_nodes(all_grounded_nodes)
        return {
            "seed_chunk_ids": ordered_ids,
            "grounded_chunks": grounded_chunks,
            "grounded_nodes": all_grounded_nodes,
            "missing_chunks": missing_chunks,
            "stats": {
                "seed_chunk_count": len(ordered_ids),
                "found_chunk_count": len(ordered_ids) - len(missing_chunks),
                "missing_chunk_count": len(missing_chunks),
                "grounded_node_count": len(all_grounded_nodes),
            },
        }

    def expand(
        self,
        grounding: Dict[str, Any],
        max_hops: int = 1,
        max_seed_nodes: int = 50,
        limit_edges: int = 500,
        limit_chunks: int = 200,
        relations: Optional[List[str]] = None,
        include_chunk_relations_in_expansion: bool = False,
    ) -> Dict[str, Any]:
        seed_nodes = []
        seen: Set[int] = set()
        for node in grounding.get("grounded_nodes") or []:
            internal_id = node.get("internal_id")
            if internal_id is None:
                continue
            internal_id = int(internal_id)
            if internal_id in seen:
                continue
            seen.add(internal_id)
            seed_nodes.append(node)
            if len(seed_nodes) >= max_seed_nodes:
                break

        focus_article_no = self.expansion_mod.infer_focus_article_no(seed_nodes)
        seed_nodes = self.expansion_mod.filter_seed_nodes_by_article(seed_nodes, focus_article_no)
        seed_internal_ids = [int(n["internal_id"]) for n in seed_nodes if n.get("internal_id") is not None]
        if not seed_internal_ids:
            raise ValueError("No seed internal_ids found in grounding result.")

        expanded = self._expand_internal(
            seed_internal_ids=seed_internal_ids,
            max_hops=max_hops,
            limit_edges=limit_edges,
            relations=relations,
            include_chunk_relations_in_expansion=include_chunk_relations_in_expansion,
        )

        legal_node_ids: Set[int] = set(seed_internal_ids)
        for node in expanded["expanded_nodes"]:
            labels = node.get("labels") or []
            if "Chunk" not in labels and node.get("internal_id") is not None:
                legal_node_ids.add(int(node["internal_id"]))

        supporting_chunks = self.collect_supporting_chunks(
            legal_node_internal_ids=sorted(legal_node_ids),
            limit_chunks=limit_chunks,
        )

        return {
            "grounding_json": None,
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

    def _expand_internal(
        self,
        seed_internal_ids: List[int],
        max_hops: int,
        limit_edges: int,
        relations: Optional[List[str]],
        include_chunk_relations_in_expansion: bool,
    ) -> Dict[str, Any]:
        if max_hops < 1 or max_hops > 3:
            raise ValueError("max_hops should be 1, 2, or 3. Recommended: 1.")

        rels = relations or self.expansion_mod.DEFAULT_EXPANSION_RELATIONS
        if include_chunk_relations_in_expansion:
            rels = rels + self.expansion_mod.OPTIONAL_CHUNK_RELATIONS
        rel_pattern = self.expansion_mod.relation_pattern(rels, max_hops)

        query = f"""
        MATCH (s)
        WHERE id(s) IN $seed_ids

        MATCH path = (s)-[{rel_pattern}]-(t)
        WITH path, length(path) AS distance
        UNWIND relationships(path) AS r
        WITH DISTINCT r, distance

        WITH startNode(r) AS a, endNode(r) AS b, r, distance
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
            records = list(session.run(query, seed_ids=seed_internal_ids, limit_edges=limit_edges))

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
            source_node = self.expansion_mod.node_record(source_raw)
            target_node = self.expansion_mod.node_record(target_raw)
            nodes_by_id[source_node["internal_id"]] = source_node
            nodes_by_id[target_node["internal_id"]] = target_node

            edge_key = (
                f"{rec['source_internal_id']}"
                f"-[{rec['relation_type']}:{rec['rel_internal_id']}]->"
                f"{rec['target_internal_id']}"
            )
            edges.append(
                self.expansion_mod.edge_record(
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
            "expanded_nodes": self.expansion_mod.dedupe_nodes(list(nodes_by_id.values())),
            "expanded_edges": self.expansion_mod.dedupe_edges(edges),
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
            chunk_node = self.expansion_mod.node_record(
                {
                    "internal_id": rec["chunk_internal_id"],
                    "labels": rec["chunk_labels"],
                    "properties": rec["chunk_properties"],
                }
            )
            target_node = self.expansion_mod.node_record(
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


_graph_service: GraphService | None = None


def get_graph_service() -> GraphService:
    global _graph_service
    if _graph_service is None:
        _graph_service = GraphService()
    return _graph_service
