#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_blhs_chunks.py

Build chunk layer for Vietnamese Criminal Law (BLHS) GraphRAG.

Design:
- Neo4j/KG keeps legal nodes, semantic nodes, relationships, and lightweight Chunk metadata.
- Chunk store JSONL keeps full text + embedding_text + rich metadata.
- This script only BUILDS JSONL outputs. It does not import Chunk nodes into Neo4j.

Outputs:
  data/processed/chunks/blhs_chunks_all.jsonl
  data/processed/chunks/blhs_chunk_nodes.jsonl
  data/processed/chunks/blhs_chunk_edges.jsonl
  data/processed/chunks/by_type/*.jsonl (optional)

Typical usage:
  python scripts/retrieval/build_blhs_chunks.py `
    --neo4j-uri bolt://localhost:7687 `
    --neo4j-user neo4j `
    --neo4j-password your_password `
    --neo4j-database criminallegalkg `
    --out-dir data/processed/chunks `
    --include-semantic `
    --write-by-type

Environment variables supported:
  NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from neo4j import GraphDatabase
except ImportError:  # pragma: no cover
    GraphDatabase = None


# -----------------------------------------------------------------------------
# Utilities
# -----------------------------------------------------------------------------


def clean_text(value: Any) -> str:
    """Normalize whitespace and protect against None."""
    if value is None:
        return ""
    text = str(value)
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def none_if_empty(value: Any) -> Optional[str]:
    text = clean_text(value)
    return text if text else None


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> int:
    ensure_dir(path.parent)
    count = 0
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def safe_id_part(value: Any, default: str = "NA") -> str:
    """Convert arbitrary legal ids/labels into stable uppercase id segments."""
    text = clean_text(value)
    if not text:
        return default
    text = text.upper()
    # Keep Vietnamese-unaccented? IDs should be ASCII-like. Replace non alnum with underscore.
    # Keep digits and A-Z. For Vietnamese letters, strip accents first.
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"[^A-Z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text or default


def natural_key(value: Any) -> Tuple[int, str]:
    """Sort numbers naturally, keep fallback lexical."""
    text = clean_text(value)
    try:
        return (int(text), text)
    except Exception:
        return (10**9, text)


def text_preview(text: str, max_len: int = 300) -> str:
    text = clean_text(text)
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def dedupe_preserve_order(values: Iterable[str]) -> List[str]:
    seen = set()
    out = []
    for value in values:
        value = clean_text(value)
        if not value or value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def add_sentence(parts: List[str], value: Any) -> None:
    text = clean_text(value)
    if text:
        parts.append(text)


def format_point_prefix(point_no: Optional[str]) -> str:
    if not point_no:
        return ""
    return f"{point_no})"


def normalize_source_id(id_value: str) -> str:
    """Keep source ids as-is after whitespace cleanup."""
    return clean_text(id_value)


# -----------------------------------------------------------------------------
# Dataclasses
# -----------------------------------------------------------------------------


@dataclass
class KGData:
    articles: List[Dict[str, Any]]
    clauses: List[Dict[str, Any]]
    points: List[Dict[str, Any]]
    crimes: List[Dict[str, Any]]
    penalty_frames: List[Dict[str, Any]]
    additional_penalties: List[Dict[str, Any]]
    qualifying_circumstances: List[Dict[str, Any]]
    sentencing_circumstances: List[Dict[str, Any]]
    legal_rules: List[Dict[str, Any]]
    conditions: List[Dict[str, Any]]
    judicial_measures: List[Dict[str, Any]]


# -----------------------------------------------------------------------------
# Neo4j Exporter
# -----------------------------------------------------------------------------


class Neo4jExporter:
    def __init__(self, uri: str, user: str, password: str, database: Optional[str] = None):
        if GraphDatabase is None:
            raise RuntimeError(
                "Missing neo4j Python driver. Install with: pip install neo4j"
            )
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.database = database or None

    def close(self) -> None:
        self.driver.close()

    def run(self, query: str, **params: Any) -> List[Dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            result = session.run(query, **params)
            return [dict(record) for record in result]

    def export_all(self) -> KGData:
        return KGData(
            articles=self.export_articles(),
            clauses=self.export_clauses(),
            points=self.export_points(),
            crimes=self.export_crimes(),
            penalty_frames=self.export_penalty_frames(),
            additional_penalties=self.export_additional_penalties(),
            qualifying_circumstances=self.export_qualifying_circumstances(),
            sentencing_circumstances=self.export_sentencing_circumstances(),
            legal_rules=self.export_legal_rules(),
            conditions=self.export_conditions(),
            judicial_measures=self.export_judicial_measures(),
        )

    def export_articles(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (a:LawArticle)
        RETURN
          coalesce(a.article_id, a.id) AS article_id,
          a.article_no AS article_no,
          a.title AS title,
          a.full_title AS full_title,
          a.article_type AS article_type,
          a.chapter_no AS chapter_no,
          a.chapter_title AS chapter_title,
          a.section_no AS section_no,
          a.section_title AS section_title,
          a.subsection_no AS subsection_no,
          a.subsection_title AS subsection_title,
          a.citation_label AS citation_label
        ORDER BY toInteger(coalesce(a.article_no, "0"))
        """
        return self.run(query)

    def export_clauses(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (a:LawArticle)-[:HAS_CLAUSE]->(cl:Clause)
        RETURN
          coalesce(cl.clause_id, cl.id) AS clause_id,
          coalesce(cl.article_id, a.article_id) AS article_id,
          a.article_no AS article_no,
          cl.clause_no AS clause_no,
          cl.text AS text,
          cl.clause_role AS clause_role,
          cl.citation_label AS citation_label,
          a.full_title AS article_title,
          a.title AS article_short_title
        ORDER BY toInteger(coalesce(a.article_no, "0")), toInteger(coalesce(cl.clause_no, "0"))
        """
        return self.run(query)

    def export_points(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (a:LawArticle)-[:HAS_CLAUSE]->(cl:Clause)-[:HAS_POINT]->(p:Point)
        RETURN
          coalesce(p.point_id, p.id) AS point_id,
          coalesce(p.clause_id, cl.clause_id) AS clause_id,
          coalesce(p.article_id, a.article_id) AS article_id,
          a.article_no AS article_no,
          cl.clause_no AS clause_no,
          p.point_no AS point_no,
          p.text AS text,
          p.point_role AS point_role,
          p.citation_label AS citation_label,
          cl.citation_label AS clause_citation_label,
          a.full_title AS article_title,
          a.title AS article_short_title
        ORDER BY toInteger(coalesce(a.article_no, "0")), toInteger(coalesce(cl.clause_no, "0")), p.point_no
        """
        return self.run(query)

    def export_crimes(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (c:Crime)-[:DEFINED_IN]->(a:LawArticle)
        RETURN
          coalesce(c.crime_id, c.id) AS crime_id,
          c.name AS name,
          coalesce(c.article_id, a.article_id) AS article_id,
          a.article_no AS article_no,
          c.chapter_no AS chapter_no,
          c.chapter_title AS chapter_title,
          c.legal_subject AS legal_subject,
          c.source AS source,
          a.full_title AS article_title,
          a.citation_label AS citation_label
        ORDER BY toInteger(coalesce(a.article_no, "0"))
        """
        return self.run(query)

    def export_penalty_frames(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (cl:Clause)-[:HAS_PENALTY_FRAME]->(pf:PenaltyFrame)
        OPTIONAL MATCH (pf)-[:HAS_PENALTY_TYPE]->(pt:PenaltyType)
        RETURN
          coalesce(pf.penalty_id, pf.id) AS penalty_id,
          cl.clause_id AS clause_id,
          cl.article_no AS article_no,
          cl.clause_no AS clause_no,
          pf.penalty_type AS penalty_type,
          pf.penalty_label AS penalty_label,
          pf.penalty_text AS penalty_text,
          pf.penalty_min AS penalty_min,
          pf.penalty_max AS penalty_max,
          pf.penalty_min_value AS penalty_min_value,
          pf.penalty_min_unit AS penalty_min_unit,
          pf.penalty_max_value AS penalty_max_value,
          pf.penalty_max_unit AS penalty_max_unit,
          pf.money_min_value AS money_min_value,
          pf.money_max_value AS money_max_value,
          pf.is_primary AS is_primary,
          pf.source_level AS source_level,
          pf.confidence AS confidence,
          cl.citation_label AS citation_label,
          collect(DISTINCT pt.penalty_label) AS penalty_type_labels
        ORDER BY toInteger(coalesce(cl.article_no, "0")), toInteger(coalesce(cl.clause_no, "0"))
        """
        return self.run(query)

    def export_additional_penalties(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (cl:Clause)-[:HAS_ADDITIONAL_PENALTY]->(ap:AdditionalPenalty)
        OPTIONAL MATCH (ap)-[:HAS_PENALTY_TYPE]->(pt:PenaltyType)
        RETURN
          coalesce(ap.penalty_id, ap.id) AS penalty_id,
          cl.clause_id AS clause_id,
          cl.article_no AS article_no,
          cl.clause_no AS clause_no,
          ap.penalty_type AS penalty_type,
          ap.penalty_label AS penalty_label,
          ap.penalty_text AS penalty_text,
          ap.penalty_min AS penalty_min,
          ap.penalty_max AS penalty_max,
          ap.money_min_value AS money_min_value,
          ap.money_max_value AS money_max_value,
          ap.is_additional AS is_additional,
          ap.source_level AS source_level,
          ap.confidence AS confidence,
          cl.citation_label AS citation_label,
          collect(DISTINCT pt.penalty_label) AS penalty_type_labels
        ORDER BY toInteger(coalesce(cl.article_no, "0")), toInteger(coalesce(cl.clause_no, "0"))
        """
        return self.run(query)

    def export_qualifying_circumstances(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (cl:Clause)-[:HAS_QUALIFYING_CIRCUMSTANCE]->(q:QualifyingCircumstance)
        OPTIONAL MATCH (p:Point)-[:DESCRIBES_CIRCUMSTANCE]->(q)
        OPTIONAL MATCH (pf:PenaltyFrame)-[:APPLIES_WHEN]->(q)
        RETURN
          coalesce(q.circumstance_id, q.id) AS circumstance_id,
          q.canonical_name AS canonical_name,
          q.normalized_text AS normalized_text,
          q.article_no AS article_no,
          q.clause_no AS clause_no,
          q.point_no AS point_no,
          q.source_point_id AS source_point_id,
          q.citation_label AS citation_label,
          cl.clause_id AS clause_id,
          p.point_id AS point_id,
          collect(DISTINCT pf.penalty_id) AS penalty_frame_ids
        ORDER BY toInteger(coalesce(q.article_no, "0")), toInteger(coalesce(q.clause_no, "0")), q.point_no
        """
        return self.run(query)

    def export_sentencing_circumstances(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (cl:Clause)-[:HAS_SENTENCING_CIRCUMSTANCE]->(s:SentencingCircumstance)
        OPTIONAL MATCH (p:Point)-[:DESCRIBES_CIRCUMSTANCE]->(s)
        RETURN
          coalesce(s.circumstance_id, s.id) AS circumstance_id,
          s.canonical_name AS canonical_name,
          s.normalized_text AS normalized_text,
          s.circumstance_type AS circumstance_type,
          s.article_no AS article_no,
          s.clause_no AS clause_no,
          s.point_no AS point_no,
          s.source_point_id AS source_point_id,
          s.citation_label AS citation_label,
          cl.clause_id AS clause_id,
          p.point_id AS point_id
        ORDER BY toInteger(coalesce(s.article_no, "0")), toInteger(coalesce(s.clause_no, "0")), s.point_no
        """
        return self.run(query)

    def export_legal_rules(self) -> List[Dict[str, Any]]:
        query = """
        MATCH (cl:Clause)-[:DEFINES_LEGAL_RULE]->(r:LegalRule)
        RETURN
          coalesce(r.rule_id, r.id) AS rule_id,
          r.rule_type AS rule_type,
          r.text AS text,
          r.article_no AS article_no,
          r.clause_no AS clause_no,
          r.citation_label AS citation_label,
          cl.clause_id AS clause_id
        ORDER BY toInteger(coalesce(r.article_no, "0")), toInteger(coalesce(r.clause_no, "0"))
        """
        return self.run(query)

    def export_conditions(self) -> List[Dict[str, Any]]:
        query = """
        OPTIONAL MATCH (p:Point)-[:DESCRIBES_CONDITION]->(c:Condition)
        OPTIONAL MATCH (r:LegalRule)-[:HAS_CONDITION]->(c)
        WITH c, p, collect(DISTINCT r.rule_id) AS rule_ids
        WHERE c IS NOT NULL
        RETURN
          coalesce(c.condition_id, c.id) AS condition_id,
          c.text AS text,
          c.normalized_text AS normalized_text,
          c.condition_type AS condition_type,
          c.source_id AS source_id,
          c.citation_label AS citation_label,
          c.article_no AS article_no,
          c.clause_no AS clause_no,
          c.point_no AS point_no,
          p.point_id AS point_id,
          p.clause_id AS clause_id,
          rule_ids AS rule_ids
        ORDER BY toInteger(coalesce(c.article_no, "0")), toInteger(coalesce(c.clause_no, "0")), c.point_no
        """
        return self.run(query)

    def export_judicial_measures(self) -> List[Dict[str, Any]]:
        query = """
        OPTIONAL MATCH (cl:Clause)-[:DEFINES_JUDICIAL_MEASURE]->(jm:JudicialMeasure)
        OPTIONAL MATCH (p:Point)-[:DEFINES_JUDICIAL_MEASURE]->(jm)
        WITH jm, cl, p
        WHERE jm IS NOT NULL
        RETURN DISTINCT
          coalesce(jm.measure_id, jm.id) AS measure_id,
          jm.measure_type AS measure_type,
          jm.text AS text,
          jm.source_id AS source_id,
          jm.citation_label AS citation_label,
          jm.article_no AS article_no,
          jm.clause_no AS clause_no,
          jm.point_no AS point_no,
          cl.clause_id AS clause_id,
          p.point_id AS point_id
        ORDER BY toInteger(coalesce(jm.article_no, "0")), toInteger(coalesce(jm.clause_no, "0")), jm.point_no
        """
        return self.run(query)


# -----------------------------------------------------------------------------
# Chunk Builder
# -----------------------------------------------------------------------------


class BLHSChunkBuilder:
    def __init__(self, kg: KGData, preview_len: int = 300, include_semantic: bool = True):
        self.kg = kg
        self.preview_len = preview_len
        self.include_semantic = include_semantic

        self.articles_by_id: Dict[str, Dict[str, Any]] = {}
        self.clauses_by_id: Dict[str, Dict[str, Any]] = {}
        self.points_by_id: Dict[str, Dict[str, Any]] = {}

        self.clauses_by_article: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.points_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.crimes_by_article: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.pfs_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.aps_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.qcs_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.qcs_by_point: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.scs_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.scs_by_point: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.rules_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.conditions_by_point: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.conditions_by_rule: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.judicial_measures_by_clause: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.judicial_measures_by_point: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        self.chunks: List[Dict[str, Any]] = []
        self.chunk_nodes: List[Dict[str, Any]] = []
        self.chunk_edges: List[Dict[str, Any]] = []
        self.edge_seen = set()
        self.chunk_seen = set()

        self._index_kg()

    def _index_kg(self) -> None:
        for a in self.kg.articles:
            aid = clean_text(a.get("article_id"))
            if aid:
                self.articles_by_id[aid] = a

        for cl in self.kg.clauses:
            cid = clean_text(cl.get("clause_id"))
            aid = clean_text(cl.get("article_id"))
            if cid:
                self.clauses_by_id[cid] = cl
            if aid:
                self.clauses_by_article[aid].append(cl)

        for p in self.kg.points:
            pid = clean_text(p.get("point_id"))
            cid = clean_text(p.get("clause_id"))
            if pid:
                self.points_by_id[pid] = p
            if cid:
                self.points_by_clause[cid].append(p)

        for c in self.kg.crimes:
            aid = clean_text(c.get("article_id"))
            if aid:
                self.crimes_by_article[aid].append(c)

        for pf in self.kg.penalty_frames:
            cid = clean_text(pf.get("clause_id"))
            if cid:
                self.pfs_by_clause[cid].append(pf)

        for ap in self.kg.additional_penalties:
            cid = clean_text(ap.get("clause_id"))
            if cid:
                self.aps_by_clause[cid].append(ap)

        for q in self.kg.qualifying_circumstances:
            cid = clean_text(q.get("clause_id"))
            pid = clean_text(q.get("point_id") or q.get("source_point_id"))
            if cid:
                self.qcs_by_clause[cid].append(q)
            if pid:
                self.qcs_by_point[pid].append(q)

        for s in self.kg.sentencing_circumstances:
            cid = clean_text(s.get("clause_id"))
            pid = clean_text(s.get("point_id") or s.get("source_point_id"))
            if cid:
                self.scs_by_clause[cid].append(s)
            if pid:
                self.scs_by_point[pid].append(s)

        for r in self.kg.legal_rules:
            cid = clean_text(r.get("clause_id"))
            if cid:
                self.rules_by_clause[cid].append(r)

        for cond in self.kg.conditions:
            pid = clean_text(cond.get("point_id"))
            if pid:
                self.conditions_by_point[pid].append(cond)
            for rid in cond.get("rule_ids") or []:
                rid = clean_text(rid)
                if rid:
                    self.conditions_by_rule[rid].append(cond)

        for jm in self.kg.judicial_measures:
            cid = clean_text(jm.get("clause_id"))
            pid = clean_text(jm.get("point_id"))
            if cid:
                self.judicial_measures_by_clause[cid].append(jm)
            if pid:
                self.judicial_measures_by_point[pid].append(jm)

        # Stable ordering
        for d in [
            self.clauses_by_article,
            self.points_by_clause,
            self.crimes_by_article,
            self.pfs_by_clause,
            self.aps_by_clause,
            self.qcs_by_clause,
            self.qcs_by_point,
            self.scs_by_clause,
            self.scs_by_point,
            self.rules_by_clause,
            self.conditions_by_point,
            self.judicial_measures_by_clause,
            self.judicial_measures_by_point,
        ]:
            for key, rows in d.items():
                rows.sort(key=lambda x: (natural_key(x.get("article_no")), natural_key(x.get("clause_no")), clean_text(x.get("point_no")), clean_text(x.get("circumstance_id") or x.get("penalty_id") or x.get("rule_id") or x.get("measure_id") or x.get("point_id"))))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        self._build_article_chunks()
        self._build_clause_chunks()
        self._build_point_chunks()
        if self.include_semantic:
            self._build_semantic_chunks()
        return self.chunks, self.chunk_nodes, self.chunk_edges

    # ------------------------------------------------------------------
    # Chunk creation helpers
    # ------------------------------------------------------------------

    def _add_chunk(self, chunk: Dict[str, Any]) -> None:
        chunk_id = clean_text(chunk.get("chunk_id"))
        if not chunk_id:
            raise ValueError("Chunk missing chunk_id")
        if chunk_id in self.chunk_seen:
            return
        self.chunk_seen.add(chunk_id)

        text = clean_text(chunk.get("text"))
        embedding_text = clean_text(chunk.get("embedding_text")) or text
        chunk["text"] = text
        chunk["embedding_text"] = embedding_text
        chunk["citation_label"] = clean_text(chunk.get("citation_label"))
        chunk.setdefault("metadata", {})
        self.chunks.append(chunk)

        node = {
            "chunk_id": chunk_id,
            "chunk_type": chunk.get("chunk_type"),
            "source_id": chunk.get("source_id"),
            "article_no": chunk.get("article_no"),
            "clause_no": chunk.get("clause_no"),
            "point_no": chunk.get("point_no"),
            "citation_label": chunk.get("citation_label"),
            "text_preview": text_preview(text, self.preview_len),
        }
        self.chunk_nodes.append(node)

    def _add_edge(
        self,
        source_id: str,
        relation_type: str,
        target_id: str,
        target_type: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> None:
        source_id = clean_text(source_id)
        relation_type = clean_text(relation_type)
        target_id = clean_text(target_id)
        target_type = clean_text(target_type)
        if not source_id or not relation_type or not target_id or not target_type:
            return
        key = (source_id, relation_type, target_id, target_type)
        if key in self.edge_seen:
            return
        self.edge_seen.add(key)
        row = {
            "source_id": source_id,
            "source_type": "Chunk",
            "relation_type": relation_type,
            "target_id": target_id,
            "target_type": target_type,
        }
        if properties:
            row["properties"] = properties
        self.chunk_edges.append(row)

    # ------------------------------------------------------------------
    # Text builders
    # ------------------------------------------------------------------

    def _article_title(self, article: Dict[str, Any]) -> str:
        return clean_text(article.get("full_title") or article.get("title") or f"Điều {article.get('article_no')}")

    def _article_citation(self, article: Dict[str, Any]) -> str:
        return clean_text(article.get("citation_label") or f"Điều {article.get('article_no')} Bộ luật Hình sự 2015")

    def _clause_title(self, clause: Dict[str, Any]) -> str:
        return f"Khoản {clean_text(clause.get('clause_no'))} Điều {clean_text(clause.get('article_no'))}"

    def _point_title(self, point: Dict[str, Any]) -> str:
        return f"Điểm {clean_text(point.get('point_no'))} khoản {clean_text(point.get('clause_no'))} Điều {clean_text(point.get('article_no'))}"

    def _crime_names_for_article(self, article_id: str) -> List[str]:
        return dedupe_preserve_order(c.get("name") for c in self.crimes_by_article.get(article_id, []))

    def _build_clause_original_text(self, clause: Dict[str, Any], include_points: bool = True) -> str:
        article_no = clean_text(clause.get("article_no"))
        clause_no = clean_text(clause.get("clause_no"))
        base = clean_text(clause.get("text"))
        prefix = f"Khoản {clause_no} Điều {article_no}."
        parts = [prefix]
        if base:
            parts.append(base)
        if include_points:
            points = self.points_by_clause.get(clean_text(clause.get("clause_id")), [])
            point_texts = []
            for p in points:
                p_text = clean_text(p.get("text"))
                if not p_text:
                    continue
                # Avoid obvious duplication when clause already includes exact point text.
                if p_text in base:
                    continue
                p_no = clean_text(p.get("point_no"))
                point_texts.append(f"{p_no}) {p_text}" if p_no else p_text)
            if point_texts:
                parts.append(" ".join(point_texts))
        return clean_text(" ".join(parts))

    def _build_article_original_text(self, article: Dict[str, Any]) -> str:
        article_id = clean_text(article.get("article_id"))
        parts = [self._article_title(article)]
        for cl in self.clauses_by_article.get(article_id, []):
            parts.append(self._build_clause_original_text(cl, include_points=True))
        return clean_text(" ".join(parts))

    def _semantic_hints_for_clause(self, clause: Dict[str, Any]) -> str:
        clause_id = clean_text(clause.get("clause_id"))
        hints: List[str] = []

        role = clean_text(clause.get("clause_role"))
        if role:
            hints.append(f"Loại nội dung: {role}.")

        pfs = self.pfs_by_clause.get(clause_id, [])
        pf_texts = dedupe_preserve_order(pf.get("penalty_text") for pf in pfs)
        if pf_texts:
            hints.append("Khung hình phạt: " + "; ".join(pf_texts) + ".")

        aps = self.aps_by_clause.get(clause_id, [])
        ap_texts = dedupe_preserve_order(ap.get("penalty_text") for ap in aps)
        if ap_texts:
            hints.append("Hình phạt bổ sung: " + "; ".join(ap_texts) + ".")

        qcs = self.qcs_by_clause.get(clause_id, [])
        qc_names = dedupe_preserve_order(q.get("canonical_name") for q in qcs)
        if qc_names:
            hints.append("Tình tiết định khung: " + "; ".join(qc_names[:20]) + ".")

        scs = self.scs_by_clause.get(clause_id, [])
        sc_names = dedupe_preserve_order(s.get("canonical_name") for s in scs)
        if sc_names:
            hints.append("Tình tiết tăng nặng/giảm nhẹ: " + "; ".join(sc_names[:20]) + ".")

        rules = self.rules_by_clause.get(clause_id, [])
        rule_types = dedupe_preserve_order(r.get("rule_type") for r in rules)
        if rule_types:
            hints.append("Quy tắc pháp lý: " + "; ".join(rule_types) + ".")

        jms = self.judicial_measures_by_clause.get(clause_id, [])
        jm_types = dedupe_preserve_order(jm.get("measure_type") for jm in jms)
        if jm_types:
            hints.append("Biện pháp tư pháp: " + "; ".join(jm_types) + ".")

        return clean_text(" ".join(hints))

    def _semantic_hints_for_point(self, point: Dict[str, Any]) -> str:
        point_id = clean_text(point.get("point_id"))
        hints: List[str] = []
        role = clean_text(point.get("point_role"))
        if role:
            hints.append(f"Vai trò pháp lý: {role}.")

        qcs = self.qcs_by_point.get(point_id, [])
        for q in qcs:
            name = clean_text(q.get("canonical_name") or q.get("normalized_text"))
            if name:
                hints.append(f"Tình tiết định khung: {name}.")

        scs = self.scs_by_point.get(point_id, [])
        for s in scs:
            name = clean_text(s.get("canonical_name") or s.get("normalized_text"))
            ctype = clean_text(s.get("circumstance_type"))
            if name:
                hints.append(f"Tình tiết lượng hình {ctype}: {name}.")

        conds = self.conditions_by_point.get(point_id, [])
        for cond in conds:
            ctext = clean_text(cond.get("text") or cond.get("normalized_text"))
            ctype = clean_text(cond.get("condition_type"))
            if ctext:
                hints.append(f"Điều kiện áp dụng {ctype}: {ctext}.")

        jms = self.judicial_measures_by_point.get(point_id, [])
        for jm in jms:
            jm_text = clean_text(jm.get("text"))
            jm_type = clean_text(jm.get("measure_type"))
            if jm_text:
                hints.append(f"Biện pháp tư pháp {jm_type}: {jm_text}.")

        return clean_text(" ".join(hints))

    # ------------------------------------------------------------------
    # Build Article / Clause / Point chunks
    # ------------------------------------------------------------------

    def _build_article_chunks(self) -> None:
        for article in self.kg.articles:
            article_id = clean_text(article.get("article_id"))
            article_no = clean_text(article.get("article_no"))
            if not article_id or not article_no:
                continue

            chunk_id = f"CHUNK_BLHS_{safe_id_part(article_no)}_ARTICLE"
            title = self._article_title(article)
            citation = self._article_citation(article)
            text = self._build_article_original_text(article)
            crime_names = self._crime_names_for_article(article_id)
            crime_part = "; ".join(crime_names)
            embedding_parts = [citation, title]
            if crime_part:
                embedding_parts.append(f"Tội danh: {crime_part}.")
            embedding_parts.append(f"Nội dung: {text}")
            embedding_text = clean_text(" ".join(embedding_parts))

            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "article",
                "source_id": article_id,
                "represents_type": "LawArticle",
                "article_no": article_no,
                "clause_no": None,
                "point_no": None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": None,
                    "point_no": None,
                    "chunk_type": "article",
                    "article_type": article.get("article_type"),
                    "chapter_no": article.get("chapter_no"),
                    "chapter_title": article.get("chapter_title"),
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", article_id, "LawArticle")
            for crime in self.crimes_by_article.get(article_id, []):
                self._add_edge(chunk_id, "MENTIONS", crime.get("crime_id"), "Crime")

    def _build_clause_chunks(self) -> None:
        for clause in self.kg.clauses:
            clause_id = clean_text(clause.get("clause_id"))
            article_id = clean_text(clause.get("article_id"))
            article_no = clean_text(clause.get("article_no"))
            clause_no = clean_text(clause.get("clause_no"))
            if not clause_id or not article_no or not clause_no:
                continue

            chunk_id = f"CHUNK_BLHS_{safe_id_part(article_no)}_CLAUSE_{safe_id_part(clause_no)}"
            title = self._clause_title(clause)
            citation = clean_text(clause.get("citation_label") or f"Khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            text = self._build_clause_original_text(clause, include_points=True)

            article = self.articles_by_id.get(article_id, {})
            crime_names = self._crime_names_for_article(article_id)
            crime_part = "; ".join(crime_names)
            hints = self._semantic_hints_for_clause(clause)

            embedding_parts = [citation, title]
            if crime_part:
                embedding_parts.append(f"Tội danh: {crime_part}.")
            embedding_parts.append(f"Nội dung: {text}.")
            if hints:
                embedding_parts.append(hints)
            embedding_text = clean_text(" ".join(embedding_parts))

            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "clause",
                "source_id": clause_id,
                "represents_type": "Clause",
                "article_no": article_no,
                "clause_no": clause_no,
                "point_no": None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no,
                    "point_no": None,
                    "chunk_type": "clause",
                    "clause_role": clause.get("clause_role"),
                    "article_title": article.get("full_title") or clause.get("article_title"),
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", clause_id, "Clause")

            for pf in self.pfs_by_clause.get(clause_id, []):
                self._add_edge(chunk_id, "MENTIONS", pf.get("penalty_id"), "PenaltyFrame")
            for ap in self.aps_by_clause.get(clause_id, []):
                self._add_edge(chunk_id, "MENTIONS", ap.get("penalty_id"), "AdditionalPenalty")
            for q in self.qcs_by_clause.get(clause_id, []):
                self._add_edge(chunk_id, "MENTIONS", q.get("circumstance_id"), "QualifyingCircumstance")
            for s in self.scs_by_clause.get(clause_id, []):
                self._add_edge(chunk_id, "MENTIONS", s.get("circumstance_id"), "SentencingCircumstance")
            for r in self.rules_by_clause.get(clause_id, []):
                self._add_edge(chunk_id, "MENTIONS", r.get("rule_id"), "LegalRule")
            for jm in self.judicial_measures_by_clause.get(clause_id, []):
                self._add_edge(chunk_id, "MENTIONS", jm.get("measure_id"), "JudicialMeasure")

    def _build_point_chunks(self) -> None:
        for point in self.kg.points:
            point_id = clean_text(point.get("point_id"))
            clause_id = clean_text(point.get("clause_id"))
            article_no = clean_text(point.get("article_no"))
            clause_no = clean_text(point.get("clause_no"))
            point_no = clean_text(point.get("point_no"))
            if not point_id or not article_no or not clause_no or not point_no:
                continue

            chunk_id = f"CHUNK_BLHS_{safe_id_part(article_no)}_CLAUSE_{safe_id_part(clause_no)}_POINT_{safe_id_part(point_no)}"
            title = self._point_title(point)
            citation = clean_text(point.get("citation_label") or f"Điểm {point_no} khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            raw_text = clean_text(point.get("text"))
            text = clean_text(f"{title}. {raw_text}")

            # Context from article/crime makes short points retrievable.
            article_id = clean_text(point.get("article_id"))
            crime_names = self._crime_names_for_article(article_id)
            crime_part = "; ".join(crime_names)
            hints = self._semantic_hints_for_point(point)
            embedding_parts = [citation, title]
            if crime_part:
                embedding_parts.append(f"Tội danh: {crime_part}.")
            embedding_parts.append(f"Nội dung: {raw_text}.")
            if hints:
                embedding_parts.append(hints)
            embedding_text = clean_text(" ".join(embedding_parts))

            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "point",
                "source_id": point_id,
                "represents_type": "Point",
                "article_no": article_no,
                "clause_no": clause_no,
                "point_no": point_no,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no,
                    "point_no": point_no,
                    "chunk_type": "point",
                    "point_role": point.get("point_role"),
                    "clause_id": clause_id,
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", point_id, "Point")

            for q in self.qcs_by_point.get(point_id, []):
                self._add_edge(chunk_id, "MENTIONS", q.get("circumstance_id"), "QualifyingCircumstance")
            for s in self.scs_by_point.get(point_id, []):
                self._add_edge(chunk_id, "MENTIONS", s.get("circumstance_id"), "SentencingCircumstance")
            for cond in self.conditions_by_point.get(point_id, []):
                self._add_edge(chunk_id, "MENTIONS", cond.get("condition_id"), "Condition")
            for jm in self.judicial_measures_by_point.get(point_id, []):
                self._add_edge(chunk_id, "MENTIONS", jm.get("measure_id"), "JudicialMeasure")

    # ------------------------------------------------------------------
    # Semantic chunks
    # ------------------------------------------------------------------

    def _build_semantic_chunks(self) -> None:
        self._build_semantic_crime_chunks()
        self._build_semantic_penalty_frame_chunks()
        self._build_semantic_additional_penalty_chunks()
        self._build_semantic_qualifying_circumstance_chunks()
        self._build_semantic_sentencing_circumstance_chunks()
        self._build_semantic_legal_rule_chunks()
        self._build_semantic_condition_chunks()
        self._build_semantic_judicial_measure_chunks()

    def _build_semantic_crime_chunks(self) -> None:
        for crime in self.kg.crimes:
            crime_id = clean_text(crime.get("crime_id"))
            article_id = clean_text(crime.get("article_id"))
            article_no = clean_text(crime.get("article_no"))
            name = clean_text(crime.get("name"))
            if not crime_id or not article_no or not name:
                continue

            article = self.articles_by_id.get(article_id, {})
            citation = clean_text(crime.get("citation_label") or article.get("citation_label") or f"Điều {article_no} Bộ luật Hình sự 2015")
            clauses = self.clauses_by_article.get(article_id, [])
            clause_count = len(clauses)
            pf_count = sum(len(self.pfs_by_clause.get(clean_text(cl.get("clause_id")), [])) for cl in clauses)
            qc_count = sum(len(self.qcs_by_clause.get(clean_text(cl.get("clause_id")), [])) for cl in clauses)

            title = name
            text = clean_text(
                f"{name} được quy định tại {citation}. "
                f"Điều luật này gồm {clause_count} khoản, có {pf_count} khung hình phạt chính "
                f"và {qc_count} tình tiết định khung được trích xuất trong KG."
            )
            embedding_text = clean_text(
                f"{name}. {citation}. Hỏi về tội danh, cấu thành tội phạm, hình phạt, "
                f"khung hình phạt, tình tiết định khung, hình phạt bổ sung, điều luật liên quan. {text}"
            )
            chunk_id = f"CHUNK_SEM_CRIME_BLHS_{safe_id_part(article_no)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_crime",
                "source_id": crime_id,
                "represents_type": "Crime",
                "article_no": article_no,
                "clause_no": None,
                "point_no": None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "chunk_type": "semantic_crime",
                    "legal_subject": crime.get("legal_subject"),
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", crime_id, "Crime")
            if article_id:
                self._add_edge(chunk_id, "MENTIONS", article_id, "LawArticle")

    def _build_semantic_penalty_frame_chunks(self) -> None:
        for pf in self.kg.penalty_frames:
            penalty_id = clean_text(pf.get("penalty_id"))
            clause_id = clean_text(pf.get("clause_id"))
            article_no = clean_text(pf.get("article_no"))
            clause_no = clean_text(pf.get("clause_no"))
            if not penalty_id or not article_no or not clause_no:
                continue

            citation = clean_text(pf.get("citation_label") or f"Khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            penalty_text = clean_text(pf.get("penalty_text"))
            qcs = self.qcs_by_clause.get(clause_id, [])
            qc_names = dedupe_preserve_order(q.get("canonical_name") for q in qcs)
            title = f"Khung hình phạt khoản {clause_no} Điều {article_no}"
            text_parts = [f"{citation} quy định khung hình phạt: {penalty_text}."]
            if qc_names:
                text_parts.append("Khung này áp dụng khi có một trong các tình tiết định khung: " + "; ".join(qc_names[:20]) + ".")
            text = clean_text(" ".join(text_parts))
            embedding_text = clean_text(
                f"{title}. {citation}. {penalty_text}. "
                f"Từ khóa: hình phạt, khung hình phạt, phạt tù, phạt tiền, tội phạm, tình tiết định khung. "
                f"{' '.join(qc_names[:20])}"
            )
            chunk_id = f"CHUNK_SEM_PENALTY_FRAME_{safe_id_part(penalty_id)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_penalty_frame",
                "source_id": penalty_id,
                "represents_type": "PenaltyFrame",
                "article_no": article_no,
                "clause_no": clause_no,
                "point_no": None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no,
                    "chunk_type": "semantic_penalty_frame",
                    "penalty_type": pf.get("penalty_type"),
                    "penalty_label": pf.get("penalty_label"),
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", penalty_id, "PenaltyFrame")
            if clause_id:
                self._add_edge(chunk_id, "MENTIONS", clause_id, "Clause")
            for q in qcs:
                self._add_edge(chunk_id, "MENTIONS", q.get("circumstance_id"), "QualifyingCircumstance")

    def _build_semantic_additional_penalty_chunks(self) -> None:
        for ap in self.kg.additional_penalties:
            penalty_id = clean_text(ap.get("penalty_id"))
            clause_id = clean_text(ap.get("clause_id"))
            article_no = clean_text(ap.get("article_no"))
            clause_no = clean_text(ap.get("clause_no"))
            if not penalty_id or not article_no or not clause_no:
                continue
            citation = clean_text(ap.get("citation_label") or f"Khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            penalty_text = clean_text(ap.get("penalty_text"))
            title = f"Hình phạt bổ sung khoản {clause_no} Điều {article_no}"
            text = clean_text(f"{citation} quy định hình phạt bổ sung: {penalty_text}.")
            embedding_text = clean_text(f"{title}. {citation}. {penalty_text}. Từ khóa: hình phạt bổ sung, phạt tiền bổ sung, cấm đảm nhiệm chức vụ, tịch thu tài sản.")
            chunk_id = f"CHUNK_SEM_ADDITIONAL_PENALTY_{safe_id_part(penalty_id)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_additional_penalty",
                "source_id": penalty_id,
                "represents_type": "AdditionalPenalty",
                "article_no": article_no,
                "clause_no": clause_no,
                "point_no": None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no,
                    "chunk_type": "semantic_additional_penalty",
                    "penalty_type": ap.get("penalty_type"),
                    "penalty_label": ap.get("penalty_label"),
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", penalty_id, "AdditionalPenalty")
            if clause_id:
                self._add_edge(chunk_id, "MENTIONS", clause_id, "Clause")

    def _build_semantic_qualifying_circumstance_chunks(self) -> None:
        for q in self.kg.qualifying_circumstances:
            cid = clean_text(q.get("circumstance_id"))
            article_no = clean_text(q.get("article_no"))
            clause_no = clean_text(q.get("clause_no"))
            point_no = clean_text(q.get("point_no"))
            if not cid or not article_no or not clause_no:
                continue
            name = clean_text(q.get("canonical_name") or q.get("normalized_text"))
            citation = clean_text(q.get("citation_label") or f"Điểm {point_no} khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            title = f"Tình tiết định khung {name}" if name else f"Tình tiết định khung Điều {article_no}"
            text = clean_text(f"{citation} quy định tình tiết định khung: {name}.")
            embedding_text = clean_text(
                f"{title}. {citation}. {name}. Từ khóa: tình tiết định khung, khung hình phạt, áp dụng khi, phạm tội thuộc trường hợp."
            )
            chunk_id = f"CHUNK_SEM_QUAL_CIRC_{safe_id_part(cid)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_qualifying_circumstance",
                "source_id": cid,
                "represents_type": "QualifyingCircumstance",
                "article_no": article_no,
                "clause_no": clause_no,
                "point_no": point_no or None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no,
                    "point_no": point_no or None,
                    "chunk_type": "semantic_qualifying_circumstance",
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", cid, "QualifyingCircumstance")
            if clean_text(q.get("point_id") or q.get("source_point_id")):
                self._add_edge(chunk_id, "MENTIONS", clean_text(q.get("point_id") or q.get("source_point_id")), "Point")
            if clean_text(q.get("clause_id")):
                self._add_edge(chunk_id, "MENTIONS", q.get("clause_id"), "Clause")
            for pfid in q.get("penalty_frame_ids") or []:
                self._add_edge(chunk_id, "MENTIONS", pfid, "PenaltyFrame")

    def _build_semantic_sentencing_circumstance_chunks(self) -> None:
        for s in self.kg.sentencing_circumstances:
            cid = clean_text(s.get("circumstance_id"))
            article_no = clean_text(s.get("article_no"))
            clause_no = clean_text(s.get("clause_no"))
            point_no = clean_text(s.get("point_no"))
            if not cid or not article_no:
                continue
            name = clean_text(s.get("canonical_name") or s.get("normalized_text"))
            ctype = clean_text(s.get("circumstance_type"))
            citation = clean_text(s.get("citation_label") or f"Điểm {point_no} khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            vn_type = "giảm nhẹ" if ctype == "mitigating" else "tăng nặng" if ctype == "aggravating" else ctype
            title = f"Tình tiết {vn_type}: {name}" if name else f"Tình tiết lượng hình Điều {article_no}"
            text = clean_text(f"{citation} quy định tình tiết {vn_type}: {name}.")
            embedding_text = clean_text(
                f"{title}. {citation}. {name}. Từ khóa: tình tiết giảm nhẹ, tình tiết tăng nặng, trách nhiệm hình sự, lượng hình, Điều 51, Điều 52."
            )
            chunk_id = f"CHUNK_SEM_SENT_CIRC_{safe_id_part(cid)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_sentencing_circumstance",
                "source_id": cid,
                "represents_type": "SentencingCircumstance",
                "article_no": article_no,
                "clause_no": clause_no or None,
                "point_no": point_no or None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no or None,
                    "point_no": point_no or None,
                    "chunk_type": "semantic_sentencing_circumstance",
                    "circumstance_type": ctype,
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", cid, "SentencingCircumstance")
            if clean_text(s.get("point_id") or s.get("source_point_id")):
                self._add_edge(chunk_id, "MENTIONS", clean_text(s.get("point_id") or s.get("source_point_id")), "Point")
            if clean_text(s.get("clause_id")):
                self._add_edge(chunk_id, "MENTIONS", s.get("clause_id"), "Clause")

    def _build_semantic_legal_rule_chunks(self) -> None:
        for r in self.kg.legal_rules:
            rid = clean_text(r.get("rule_id"))
            article_no = clean_text(r.get("article_no"))
            clause_no = clean_text(r.get("clause_no"))
            if not rid or not article_no:
                continue
            rule_type = clean_text(r.get("rule_type"))
            citation = clean_text(r.get("citation_label") or f"Khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015")
            title = f"Quy tắc pháp lý {rule_type} Điều {article_no}"
            body = clean_text(r.get("text"))
            conds = self.conditions_by_rule.get(rid, [])
            cond_texts = dedupe_preserve_order(c.get("text") or c.get("normalized_text") for c in conds)
            text = clean_text(f"{citation} quy định quy tắc pháp lý {rule_type}: {body}.")
            if cond_texts:
                text = clean_text(text + " Điều kiện áp dụng: " + "; ".join(cond_texts[:10]) + ".")
            embedding_text = clean_text(f"{title}. {citation}. {body}. Từ khóa: quy tắc pháp lý, điều kiện áp dụng, miễn trách nhiệm hình sự, án treo, giảm hình phạt, xóa án tích.")
            chunk_id = f"CHUNK_SEM_LEGAL_RULE_{safe_id_part(rid)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_legal_rule",
                "source_id": rid,
                "represents_type": "LegalRule",
                "article_no": article_no,
                "clause_no": clause_no or None,
                "point_no": None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no,
                    "clause_no": clause_no or None,
                    "chunk_type": "semantic_legal_rule",
                    "rule_type": rule_type,
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", rid, "LegalRule")
            if clean_text(r.get("clause_id")):
                self._add_edge(chunk_id, "MENTIONS", r.get("clause_id"), "Clause")
            for cond in conds:
                self._add_edge(chunk_id, "MENTIONS", cond.get("condition_id"), "Condition")

    def _build_semantic_condition_chunks(self) -> None:
        for cond in self.kg.conditions:
            cond_id = clean_text(cond.get("condition_id"))
            article_no = clean_text(cond.get("article_no"))
            clause_no = clean_text(cond.get("clause_no"))
            point_no = clean_text(cond.get("point_no"))
            if not cond_id:
                continue
            ctype = clean_text(cond.get("condition_type"))
            citation = clean_text(cond.get("citation_label") or "Bộ luật Hình sự 2015")
            body = clean_text(cond.get("text") or cond.get("normalized_text"))
            title = f"Điều kiện áp dụng {ctype}" if ctype else "Điều kiện áp dụng"
            text = clean_text(f"{citation} quy định điều kiện áp dụng {ctype}: {body}.")
            embedding_text = clean_text(f"{title}. {citation}. {body}. Từ khóa: điều kiện áp dụng, trường hợp áp dụng, pháp lý, Bộ luật Hình sự.")
            chunk_id = f"CHUNK_SEM_CONDITION_{safe_id_part(cond_id)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_condition",
                "source_id": cond_id,
                "represents_type": "Condition",
                "article_no": article_no or None,
                "clause_no": clause_no or None,
                "point_no": point_no or None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no or None,
                    "clause_no": clause_no or None,
                    "point_no": point_no or None,
                    "chunk_type": "semantic_condition",
                    "condition_type": ctype,
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", cond_id, "Condition")
            if clean_text(cond.get("point_id")):
                self._add_edge(chunk_id, "MENTIONS", cond.get("point_id"), "Point")

    def _build_semantic_judicial_measure_chunks(self) -> None:
        for jm in self.kg.judicial_measures:
            mid = clean_text(jm.get("measure_id"))
            article_no = clean_text(jm.get("article_no"))
            clause_no = clean_text(jm.get("clause_no"))
            point_no = clean_text(jm.get("point_no"))
            if not mid:
                continue
            mtype = clean_text(jm.get("measure_type"))
            citation = clean_text(jm.get("citation_label") or "Bộ luật Hình sự 2015")
            body = clean_text(jm.get("text"))
            title = f"Biện pháp tư pháp {mtype}" if mtype else "Biện pháp tư pháp"
            text = clean_text(f"{citation} quy định biện pháp tư pháp {mtype}: {body}.")
            embedding_text = clean_text(f"{title}. {citation}. {body}. Từ khóa: biện pháp tư pháp, không phải hình phạt, tịch thu vật chứng, bắt buộc chữa bệnh.")
            chunk_id = f"CHUNK_SEM_JUDICIAL_MEASURE_{safe_id_part(mid)}"
            chunk = {
                "chunk_id": chunk_id,
                "chunk_type": "semantic_judicial_measure",
                "source_id": mid,
                "represents_type": "JudicialMeasure",
                "article_no": article_no or None,
                "clause_no": clause_no or None,
                "point_no": point_no or None,
                "title": title,
                "text": text,
                "embedding_text": embedding_text,
                "citation_label": citation,
                "metadata": {
                    "law_code": "BLHS_2015",
                    "article_no": article_no or None,
                    "clause_no": clause_no or None,
                    "point_no": point_no or None,
                    "chunk_type": "semantic_judicial_measure",
                    "measure_type": mtype,
                },
            }
            self._add_chunk(chunk)
            self._add_edge(chunk_id, "REPRESENTS", mid, "JudicialMeasure")
            if clean_text(jm.get("clause_id")):
                self._add_edge(chunk_id, "MENTIONS", jm.get("clause_id"), "Clause")
            if clean_text(jm.get("point_id")):
                self._add_edge(chunk_id, "MENTIONS", jm.get("point_id"), "Point")


# -----------------------------------------------------------------------------
# Validation / Reporting
# -----------------------------------------------------------------------------


def summarize(chunks: List[Dict[str, Any]], nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_type = defaultdict(int)
    for c in chunks:
        by_type[c.get("chunk_type")] += 1
    edge_by_type = defaultdict(int)
    for e in edges:
        edge_by_type[e.get("relation_type")] += 1
    return {
        "total_chunks": len(chunks),
        "total_chunk_nodes": len(nodes),
        "total_chunk_edges": len(edges),
        "chunks_by_type": dict(sorted(by_type.items(), key=lambda kv: kv[0] or "")),
        "edges_by_type": dict(sorted(edge_by_type.items(), key=lambda kv: kv[0] or "")),
    }


def basic_validate(chunks: List[Dict[str, Any]], nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    chunk_ids = set()
    for c in chunks:
        cid = clean_text(c.get("chunk_id"))
        if not cid:
            errors.append("Chunk without chunk_id")
            continue
        if cid in chunk_ids:
            errors.append(f"Duplicate chunk_id: {cid}")
        chunk_ids.add(cid)
        if not clean_text(c.get("citation_label")):
            errors.append(f"Chunk missing citation_label: {cid}")
        if not clean_text(c.get("text")):
            errors.append(f"Chunk missing full text: {cid}")
        if not clean_text(c.get("embedding_text")):
            errors.append(f"Chunk missing embedding_text: {cid}")

    node_ids = {clean_text(n.get("chunk_id")) for n in nodes}
    missing_nodes = chunk_ids - node_ids
    if missing_nodes:
        errors.append(f"Missing chunk metadata nodes for {len(missing_nodes)} chunks. Sample: {list(sorted(missing_nodes))[:10]}")

    for e in edges:
        sid = clean_text(e.get("source_id"))
        if sid not in chunk_ids:
            errors.append(f"Edge source_id not found in chunks: {sid}")

    return errors


def write_by_type(out_dir: Path, chunks: List[Dict[str, Any]]) -> None:
    by_type_dir = out_dir / "by_type"
    ensure_dir(by_type_dir)
    grouped = defaultdict(list)
    for chunk in chunks:
        grouped[chunk.get("chunk_type") or "unknown"].append(chunk)
    for ctype, rows in grouped.items():
        safe = safe_id_part(ctype).lower()
        write_jsonl(by_type_dir / f"blhs_{safe}_chunks.jsonl", rows)


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build BLHS chunk store JSONL + lightweight Chunk metadata + Chunk-KG edges."
    )
    parser.add_argument("--neo4j-uri", default=os.getenv("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--neo4j-user", default=os.getenv("NEO4J_USER", "neo4j"))
    parser.add_argument("--neo4j-password", default=os.getenv("NEO4J_PASSWORD"))
    parser.add_argument("--neo4j-database", default=os.getenv("NEO4J_DATABASE"))
    parser.add_argument("--out-dir", default="data/processed/chunks")
    parser.add_argument("--preview-len", type=int, default=300)
    parser.add_argument("--include-semantic", action="store_true", help="Create semantic chunks for Crime/Penalty/Circumstance/Rule/etc.")
    parser.add_argument("--no-semantic", action="store_true", help="Disable semantic chunks even if --include-semantic is set.")
    parser.add_argument("--write-by-type", action="store_true", help="Also write chunks separated by chunk_type.")
    parser.add_argument("--summary-file", default="blhs_chunk_build_summary.json")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)

    if not args.neo4j_password:
        print(
            "ERROR: Neo4j password is required. Pass --neo4j-password or set NEO4J_PASSWORD.",
            file=sys.stderr,
        )
        return 2

    out_dir = Path(args.out_dir)
    ensure_dir(out_dir)

    include_semantic = args.include_semantic and not args.no_semantic

    print("=" * 80)
    print("BUILD BLHS CHUNKS")
    print("=" * 80)
    print(f"Neo4j URI     : {args.neo4j_uri}")
    print(f"Neo4j user    : {args.neo4j_user}")
    print(f"Neo4j database: {args.neo4j_database or '(default)'}")
    print(f"Output dir    : {out_dir}")
    print(f"Semantic      : {include_semantic}")
    print()

    exporter = Neo4jExporter(args.neo4j_uri, args.neo4j_user, args.neo4j_password, args.neo4j_database)
    try:
        print("[1/4] Exporting KG data from Neo4j...")
        kg = exporter.export_all()
    finally:
        exporter.close()

    print(f"  LawArticle              : {len(kg.articles)}")
    print(f"  Clause                  : {len(kg.clauses)}")
    print(f"  Point                   : {len(kg.points)}")
    print(f"  Crime                   : {len(kg.crimes)}")
    print(f"  PenaltyFrame            : {len(kg.penalty_frames)}")
    print(f"  AdditionalPenalty       : {len(kg.additional_penalties)}")
    print(f"  QualifyingCircumstance  : {len(kg.qualifying_circumstances)}")
    print(f"  SentencingCircumstance  : {len(kg.sentencing_circumstances)}")
    print(f"  LegalRule               : {len(kg.legal_rules)}")
    print(f"  Condition               : {len(kg.conditions)}")
    print(f"  JudicialMeasure         : {len(kg.judicial_measures)}")
    print()

    print("[2/4] Building chunks + metadata + edges...")
    builder = BLHSChunkBuilder(
        kg=kg,
        preview_len=args.preview_len,
        include_semantic=include_semantic,
    )
    chunks, chunk_nodes, chunk_edges = builder.build()

    errors = basic_validate(chunks, chunk_nodes, chunk_edges)
    if errors:
        print("Validation warnings/errors:")
        for err in errors[:50]:
            print(f"  - {err}")
        if len(errors) > 50:
            print(f"  ... and {len(errors) - 50} more")
        print()

    print("[3/4] Writing output JSONL files...")
    chunks_path = out_dir / "blhs_chunks_all.jsonl"
    nodes_path = out_dir / "blhs_chunk_nodes.jsonl"
    edges_path = out_dir / "blhs_chunk_edges.jsonl"
    summary_path = out_dir / args.summary_file

    chunks_n = write_jsonl(chunks_path, chunks)
    nodes_n = write_jsonl(nodes_path, chunk_nodes)
    edges_n = write_jsonl(edges_path, chunk_edges)
    if args.write_by_type:
        write_by_type(out_dir, chunks)

    summary = summarize(chunks, chunk_nodes, chunk_edges)
    summary["validation_error_count"] = len(errors)
    summary["validation_errors_sample"] = errors[:30]
    summary["paths"] = {
        "chunks_all": str(chunks_path),
        "chunk_nodes": str(nodes_path),
        "chunk_edges": str(edges_path),
    }
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("[4/4] Done.")
    print(f"  Chunks all     : {chunks_path} ({chunks_n})")
    print(f"  Chunk nodes    : {nodes_path} ({nodes_n})")
    print(f"  Chunk edges    : {edges_path} ({edges_n})")
    print(f"  Summary        : {summary_path}")
    if args.write_by_type:
        print(f"  By type        : {out_dir / 'by_type'}")
    print()
    print("Chunk counts by type:")
    for ctype, n in summary["chunks_by_type"].items():
        print(f"  {ctype}: {n}")
    print()
    print("Edge counts by type:")
    for etype, n in summary["edges_by_type"].items():
        print(f"  {etype}: {n}")

    if errors:
        print()
        print(f"Completed with {len(errors)} validation warnings/errors. Check summary JSON.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
