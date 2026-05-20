# -*- coding: utf-8 -*-
"""
Persistent hybrid retrieval service for BLHS GraphRAG.

This wraps the existing hybrid_retrieve_blhs.py logic without invoking the CLI.
Indexes, mappings, chunk metadata, and the embedding model are loaded once and
then reused by FastAPI requests.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.config import settings
from app.utils.paths import project_path


class RetrievalService:
    """In-memory BM25 + FAISS retrieval service."""

    def __init__(
        self,
        chunks_jsonl: Path | None = None,
        bm25_index: Path | None = None,
        bm25_mapping: Path | None = None,
        faiss_index: Path | None = None,
        faiss_mapping: Path | None = None,
        device: str = "cpu",
        max_seq_length: int = 512,
        cache_size: int = 128,
    ) -> None:
        self.chunks_jsonl = project_path(chunks_jsonl or settings.CHUNKS_JSONL)
        self.bm25_index_path = project_path(bm25_index or settings.BM25_INDEX)
        self.bm25_mapping_path = project_path(bm25_mapping or settings.BM25_MAPPING)
        self.faiss_index_path = project_path(faiss_index or settings.FAISS_INDEX)
        self.faiss_mapping_path = project_path(faiss_mapping or settings.FAISS_MAPPING)
        self.device = device
        self.max_seq_length = max_seq_length
        self.cache_size = cache_size
        self._cache: OrderedDict[Tuple[Any, ...], Dict[str, Any]] = OrderedDict()

        from sentence_transformers import SentenceTransformer
        from scripts.retrieval import collect_context_blhs as context_mod
        from scripts.retrieval import hybrid_retrieve_blhs as hybrid_mod

        self.hybrid_mod = hybrid_mod
        self.chunk_metadata = context_mod.load_chunk_store(self.chunks_jsonl)
        self.bm25 = hybrid_mod.load_bm25(self.bm25_index_path)
        self.bm25_docs = hybrid_mod.load_bm25_docs(self.bm25_mapping_path)
        self.faiss_index, self.faiss_docs, self.faiss_payload = hybrid_mod.load_faiss_and_docs(
            self.faiss_index_path,
            self.faiss_mapping_path,
        )

        if self.faiss_index.ntotal != len(self.faiss_docs):
            raise ValueError(
                f"FAISS ntotal {self.faiss_index.ntotal} != FAISS mapping docs {len(self.faiss_docs)}"
            )

        self.embedding_model_name = self.faiss_payload.get("model_name")
        if not self.embedding_model_name:
            raise ValueError("Embedding model name not found in FAISS mapping.")

        self.embedding_model = SentenceTransformer(self.embedding_model_name, device=self.device)
        self.embedding_model.max_seq_length = self.max_seq_length

    def search_bm25(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        return self.hybrid_mod.retrieve_bm25(self.bm25, self.bm25_docs, query, top_k)

    def search_dense(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        return self.search_dense_batch([query], top_k=top_k)[0]

    def search_dense_batch(self, queries: List[str], top_k: int = 10) -> List[List[Dict[str, Any]]]:
        """Batch embedding + FAISS search for one or more queries."""
        import numpy as np

        if not queries:
            return []

        top_k = min(top_k, len(self.faiss_docs))
        formatted = [
            self.hybrid_mod.format_query_for_model(query, self.embedding_model_name)
            for query in queries
        ]
        embeddings = self.embedding_model.encode(
            formatted,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32")

        scores, ids = self.faiss_index.search(np.asarray(embeddings), top_k)
        batch_results: List[List[Dict[str, Any]]] = []
        for row_scores, row_ids in zip(scores, ids):
            results: List[Dict[str, Any]] = []
            for rank, (vector_id, score) in enumerate(zip(row_ids, row_scores), start=1):
                if vector_id < 0:
                    continue
                doc = self.faiss_docs[int(vector_id)]
                chunk_id = doc.get("chunk_id")
                if chunk_id:
                    results.append(
                        {
                            "chunk_id": chunk_id,
                            "rank": rank,
                            "score": float(score),
                            "doc": doc,
                        }
                    )
            batch_results.append(results)
        return batch_results

    def reciprocal_rank_fusion(
        self,
        bm25_results: List[Dict[str, Any]],
        dense_results: List[Dict[str, Any]],
        rrf_k: int = 60,
        bm25_weight: float = 1.0,
        dense_weight: float = 1.0,
    ) -> List[Dict[str, Any]]:
        return self.hybrid_mod.rrf_fusion(
            bm25_results=bm25_results,
            dense_results=dense_results,
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
        )

    def retrieve(
        self,
        query: str,
        top_k: int = 10,
        bm25_top_n: int | None = None,
        dense_top_n: int | None = None,
        rrf_k: int = 60,
        bm25_weight: float = 1.0,
        dense_weight: float = 1.0,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        bm25_top_n = bm25_top_n or settings.DEFAULT_BM25_TOP_N
        dense_top_n = dense_top_n or settings.DEFAULT_DENSE_TOP_N
        cache_key = (query, top_k, bm25_top_n, dense_top_n, rrf_k, bm25_weight, dense_weight)

        if use_cache and cache_key in self._cache:
            cached = dict(self._cache[cache_key])
            cached["cache_hit"] = True
            self._cache.move_to_end(cache_key)
            return cached

        timing: Dict[str, float] = {}

        t = time.perf_counter()
        bm25_results = self.search_bm25(query, bm25_top_n)
        timing["bm25_seconds"] = round(time.perf_counter() - t, 4)

        t = time.perf_counter()
        dense_results = self.search_dense(query, dense_top_n)
        timing["dense_seconds"] = round(time.perf_counter() - t, 4)

        t = time.perf_counter()
        fused = self.reciprocal_rank_fusion(
            bm25_results=bm25_results,
            dense_results=dense_results,
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
        )
        final_results = self.hybrid_mod.enrich_results(fused, self.chunk_metadata, top_k)
        timing["rrf_seconds"] = round(time.perf_counter() - t, 4)

        payload = {
            "query": query,
            "config": {
                "bm25_top_n": bm25_top_n,
                "dense_top_n": dense_top_n,
                "rrf_k": rrf_k,
                "bm25_weight": bm25_weight,
                "dense_weight": dense_weight,
                "final_top_k": top_k,
                "model_name": self.embedding_model_name,
            },
            "results": final_results,
            "timing": timing,
            "cache_hit": False,
        }

        if use_cache:
            self._cache[cache_key] = payload
            self._cache.move_to_end(cache_key)
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)

        return payload


_retrieval_service: RetrievalService | None = None


def get_retrieval_service() -> RetrievalService:
    global _retrieval_service
    if _retrieval_service is None:
        _retrieval_service = RetrievalService()
    return _retrieval_service
