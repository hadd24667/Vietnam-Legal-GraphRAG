"""Product comparison on local consultation questions. No answer generation."""

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path

from .baseline import (
    BASE,
    IMAGE,
    REVISION,
    RUNS,
    capture,
    check_baseline,
    dump,
    graph,
    read_rows,
)
from .consultations import SHA, load

CHUNKS = Path("data/processed/chunks/blhs_chunks_all.jsonl")


def run(questions, db, out):
    from app.services.context_service import ContextService
    from app.services.retrieval_service import RetrievalService

    retriever = RetrievalService()
    ctx = ContextService(retriever.chunk_metadata)
    known = {x["chunk_id"] for x in read_rows(CHUNKS)}
    with (out / "product.jsonl").open("x", encoding="utf-8", newline="\n") as f:
        for i, q in enumerate(questions, 1):
            start = time.perf_counter()
            result = retriever.retrieve(q.query, top_k=5, use_cache=False)
            initial = [x["chunk_id"] for x in result["results"]]
            grounded = db.ground_chunks(initial)
            if grounded["missing_chunks"]:
                raise ValueError("Missing baseline graph grounding")
            expansion = db.expand(grounding=grounded, max_hops=1)
            context = ctx.collect_context(q.query, expansion, 4)
            organized = ctx.organize_context(context)
            final = [x["chunk_id"] for x in context["selected_chunks"]]
            if (
                final != [x["chunk_id"] for x in organized["citation_map"]]
                or not set(initial + final) <= known
            ):
                raise ValueError("Inconsistent product evidence")
            row = {
                "id": q.id,
                "initial": initial,
                "final": final,
                "service_ms": round((time.perf_counter() - start) * 1000, 3),
            }
            print(json.dumps(row), file=f, flush=True)
            if i % 20 == 0 or i == len(questions):
                print(i, "of", len(questions), flush=True)


def main(run_id):
    check_baseline()
    questions, _ = load()
    out = RUNS / "rankings" / run_id
    out.mkdir(parents=True, exist_ok=False)
    logging.getLogger("neo4j").setLevel(logging.ERROR)
    sys.path[:0] = ["backend", "scripts/evaluation"]
    import torch

    torch.set_num_threads(4)
    with graph(out) as db:
        run(questions, db, out)
    dump(
        out / "input.json",
        {
            "base": BASE,
            "image": IMAGE,
            "encoder": REVISION,
            "source_sha256": SHA,
            "questions": len(questions),
            "code": capture("git", "rev-parse", "HEAD"),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Use a fresh run name")
    main(args.run_id)
