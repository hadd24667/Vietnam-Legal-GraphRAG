"""Replay the pinned application on the original 30 development questions.

The only graph we write to is a new, loopback-only, disposable container.
Run from a clean repository root with python -m research.baseline.
"""

import argparse
import asyncio
import json
import logging
import os
import platform
import re
import secrets
import statistics
import subprocess
import sys
import time
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path

BASE = "04c48f055037ed3b5c3c93f8ba0fc94c4c183f19"
IMAGE = "neo4j@sha256:0b5d3ab6ec1b866890dbfb53bf4fe1cf039f9e03c96165599a403005b7e7bcc3"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
MODEL = "qwen2.5:3b"
MODEL_DIGEST = "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b"
OLLAMA = "http://127.0.0.1:11434"
QUESTIONS = Path("data/eval/retrieval_questions.jsonl")
RUNS = Path("data/runtime/research")


def dump(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def capture(*args):
    return subprocess.check_output(args, text=True).strip()


def check_baseline():
    if Path.cwd().resolve() != Path(__file__).resolve().parents[1]:
        raise ValueError("Run from repository root")
    # Avoid any local overrides, in particular paths to unrelated index files.
    for key in list(os.environ):
        if key.startswith(("BLHS_", "NEO4J_", "LLM_", "PIPELINE_")):
            del os.environ[key]
    os.environ.update(OLLAMA_URL=OLLAMA, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            "--quiet",
            BASE,
            "--",
            "backend",
            "scripts",
            "data",
            "ontology.yaml",
        ],
        check=True,
    )
    if capture(
        "git", "ls-files", "--others", "--exclude-standard", "--", "backend", "scripts"
    ):
        raise ValueError("Untracked files under the original application or scripts")
    from huggingface_hub import snapshot_download

    revision = Path(snapshot_download("BAAI/bge-m3", local_files_only=True)).name
    if revision != REVISION:
        raise ValueError(f"Expected cached BGE-M3 revision {REVISION}, got {revision}")


@contextmanager
def graph(out):
    from neo4j import GraphDatabase

    from scripts.graph.import_kg_to_neo4j import import_kg
    from scripts.retrieval.import_blhs_chunk_metadata_to_neo4j import (
        ChunkMetadataImporter,
        validate_inputs,
    )

    password = secrets.token_hex(16)
    container = subprocess.check_output(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--pull=never",
            "-p",
            "127.0.0.1::7687",
            "-e",
            "NEO4J_AUTH",
            "-e",
            "NEO4J_server_memory_heap_max__size=512m",
            "-e",
            "NEO4J_server_memory_pagecache_size=128m",
            IMAGE,
        ],
        env=dict(os.environ, NEO4J_AUTH="neo4j/" + password),
        text=True,
    ).strip()
    try:
        address = capture("docker", "port", container, "7687/tcp")
        if not re.fullmatch(r"127\.0\.0\.1:\d+", address):
            raise ValueError("Unexpected Docker binding")
        uri = "bolt://" + address
        with GraphDatabase.driver(
            uri, auth=("neo4j", password), connection_timeout=2
        ) as driver:
            for trial in range(60):
                try:
                    driver.verify_connectivity()
                    break
                except Exception:
                    if (
                        trial == 59
                        or capture(
                            "docker", "inspect", "-f", "{{.State.Running}}", container
                        )
                        != "true"
                    ):
                        raise
                    time.sleep(1)
        report = import_kg(
            argparse.Namespace(
                nodes="data/kg/kg_nodes.jsonl",
                edges="data/kg/kg_edges.jsonl",
                report=out / "import.json",
                uri=uri,
                user="neo4j",
                password=password,
                database="neo4j",
                clear=False,
                batch_size=1000,
                dry_run=False,
            )
        )
        counts = report["database_counts"]
        if (counts["node_count"], counts["relationship_count"]) != (9195, 16074):
            raise ValueError("Base graph count mismatch")
        chunks = Path("data/processed/chunks")
        nodes, edges, errors = validate_inputs(
            read_rows(chunks / "blhs_chunk_nodes.jsonl"),
            read_rows(chunks / "blhs_chunk_edges.jsonl"),
        )
        if errors:
            raise ValueError(errors[:3])
        importer = ChunkMetadataImporter(uri, "neo4j", password, "neo4j")
        try:
            importer.create_constraints_and_indexes()
            importer.import_nodes(nodes, batch_size=1000)
            importer.import_edges(edges, batch_size=1000)
            stats = importer.validation_summary()
            actual = {
                r["relation_type"]: r["total"] for r in stats["chunk_edges_by_type"]
            }
            if (
                actual != {"REPRESENTS": 9137, "MENTIONS": 17938}
                or stats["all_chunks_without_represents"]
            ):
                raise ValueError(stats)
            dump(out / "chunk-import.json", stats)
        finally:
            importer.close()
        from app.services.graph_service import GraphService

        service = GraphService(
            uri=uri, user="neo4j", password=password, database="neo4j"
        )
        try:
            yield service
        finally:
            service.close()
    finally:
        subprocess.run(["docker", "stop", container], check=True)


def read_rows(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def summarize(rows):
    summary = {}
    for method in rows[0]["rankings"]:
        ranks = [row["rankings"][method] for row in rows]
        gold = [set(row["gold"]) for row in rows]
        pairs = list(zip(ranks, gold))
        hits = [
            next((i for i, cid in enumerate(ids, 1) if cid in labels), 0)
            for ids, labels in pairs
        ]
        summary[method] = {
            "hits": sum(r > 0 for r in hits),
            "mean_recall": round(
                statistics.mean(
                    len(set(ids) & labels) / len(labels) for ids, labels in pairs
                ),
                6,
            ),
            "mrr": round(statistics.mean(1 / r if r else 0 for r in hits), 6),
        }
    return summary


def retrieve(retriever, graph_service, out, questions):
    from app.services.context_service import ContextService
    from compare_fusion_methods import weighted_sum_fusion

    def ids(items):
        return [r["chunk_id"] for r in items[:5]]

    ctx = ContextService(retriever.chunk_metadata)
    rows = []
    for q in questions:
        query = q["query"]
        result = retriever.retrieve(query, top_k=5, use_cache=False)
        seeds = ids(result["results"])
        bm = retriever.search_bm25(query, 20)
        dense = retriever.search_dense(query, 20)
        if ids(retriever.reciprocal_rank_fusion(bm, dense)) != seeds:
            raise ValueError("Service and channel replays diverged")
        grounding = graph_service.ground_chunks(seeds)
        if grounding["missing_chunks"]:
            raise ValueError(grounding["missing_chunks"])
        expansion = graph_service.expand(grounding=grounding, max_hops=1)
        context = ctx.collect_context(query, expansion, 4)
        organized = ctx.organize_context(context)
        dump(out / (q["id"] + ".json"), organized)
        row = {
            "id": q["id"],
            "gold": q["relevant_chunk_ids"],
            "rankings": {
                "rrf5": seeds,
                "rrf4": seeds[:4],
                "bm25": ids(bm),
                "dense": ids(dense),
                "weighted": ids(weighted_sum_fusion(bm, dense, 0.5, 0.5)),
                "graph4": ids(context["selected_chunks"]),
            },
            "focus": organized["focus_summary"]["legal_focus_label"],
            "candidates": context["stats"]["candidate_count"],
        }
        rows.append(row)
        print(q["id"], row["focus"], flush=True)
    return rows


def answer(out, chat, questions):
    """Exercise unmodified ChatService, including retrieval and the local generator."""
    import requests

    response = requests.get(OLLAMA + "/api/tags", timeout=5)
    response.raise_for_status()
    digest = next(m["digest"] for m in response.json()["models"] if m["name"] == MODEL)
    if digest != MODEL_DIGEST:
        raise ValueError(f"Expected local {MODEL} digest {MODEL_DIGEST}, got {digest}")
    dump(
        out / "generator.json",
        {
            "model": MODEL,
            "digest": digest,
            "server": requests.get(OLLAMA + "/api/version", timeout=5).json(),
            "max_tokens": 512,
            "temperature": 0,
            "max_chunks": 4,
            "stream": False,
        },
    )
    with (out / "answers.jsonl").open("x", encoding="utf-8") as f:
        for q in questions:
            result = asyncio.run(
                chat.run_chat(
                    query=q["query"],
                    provider="ollama",
                    model=MODEL,
                    max_chunks=4,
                    stream=False,
                    debug=True,
                    temperature=0.0,
                    max_tokens=512,
                )
            )
            raw = result.raw_answer_result or {}
            row = {
                "id": q["id"],
                "success": result.success,
                "failed_stage": result.failed_stage,
                "error": result.error,
                "answer": result.answer,
                "timing": result.timing,
                "ids": [c.chunk_id for c in result.citations],
                "usage": raw.get("usage"),
                "done_reason": (raw.get("raw_response") or {}).get("done_reason"),
            }
            print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
            print(
                q["id"],
                result.success,
                row["done_reason"],
                result.timing.get("total_seconds"),
                flush=True,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", type=str)
    parser.add_argument(
        "--answers", action="store_true", help="Also run all 30 through local Ollama"
    )
    args = parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Use a fresh run name with letters, digits, dash or underscore")
    check_baseline()
    out = RUNS / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    logging.getLogger("neo4j").setLevel(logging.ERROR)
    sys.path[:0] = ["backend", "scripts/evaluation"]
    import torch
    from app.services.chat_service import ChatService
    from app.services.retrieval_service import RetrievalService

    torch.set_num_threads(4)
    questions = read_rows(QUESTIONS)
    if len({q["id"] for q in questions}) != len(questions) or len(questions) != 30:
        raise ValueError("Expected all 30 baseline cases")
    info = {
        "base": BASE,
        "neo4j": IMAGE,
        "embedding": REVISION,
        "python": platform.python_version(),
        "packages": {
            k: version(k)
            for k in (
                "neo4j",
                "torch",
                "transformers",
                "numpy",
                "sentence-transformers",
                "rank-bm25",
                "faiss-cpu",
                "pydantic",
            )
        },
    }
    with graph(out) as db:
        retriever = RetrievalService()
        rows = retrieve(retriever, db, out, questions)
        summary = summarize(rows)
        dump(out / "baseline.json", {"info": info, "summary": summary, "rows": rows})
        print(summary, flush=True)
        if args.answers:
            answer(
                out,
                ChatService(retrieval_service=retriever, graph_service=db),
                questions,
            )


if __name__ == "__main__":
    main()
