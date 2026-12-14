"""Pinned service setup shared only by the two snapshot adapters."""
import hashlib
import json
import logging
import platform
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from research import baseline

BASE = Path(__file__).parent
CONFIG = json.loads((BASE / "protocol.json").read_text("utf8"))
QUESTIONS = BASE / "bench/qa-v1.jsonl"


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def dump(path, obj):
    with path.open("x", encoding="utf8") as f:
        print(json.dumps(obj, ensure_ascii=False, indent=2), file=f)


def emit(f, obj):
    print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), file=f, flush=True)


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def services(out, script):
    start = time.perf_counter()
    out.mkdir(parents=True, exist_ok=False)
    baseline.check_baseline()
    assert baseline.BASE == CONFIG["v1"]
    subprocess.run(["git", "diff", "--quiet", CONFIG["v21"], "--", "research", "v2"], check=True)
    sys.path[:0] = ["backend", "scripts/evaluation"]
    logging.getLogger("neo4j").setLevel(logging.ERROR)
    import torch
    from app.services.chat_service import ChatService
    from app.services.retrieval_service import RetrievalService
    from v2.evidence import Library

    torch.set_num_threads(4)
    meta = dict(start=now(), config=CONFIG, python=platform.python_version(),
                os=platform.platform(), cpu=platform.processor(), image=baseline.IMAGE,
                bge=baseline.REVISION, packages={k: version(k) for k in
                ("torch", "faiss-cpu", "sentence-transformers", "transformers",
                 "rank-bm25", "neo4j", "numpy", "pydantic", "requests")},
                files={p.name: sha(p) for p in [Path(script), Path(__file__), QUESTIONS, BASE / "protocol.json"]})
    with baseline.graph(out) as graph:
        meta["setup_to_graph_s"] = time.perf_counter() - start
        chat = ChatService(retrieval_service=RetrievalService(), graph_service=graph)
        library = Library()
        library.lookup("Hình phạt tiền được tính ra sao?")
        torch.set_num_threads(4)
        meta.update(release=library.source.release, setup_s=time.perf_counter() - start)
        print("Ready", meta["setup_s"], flush=True)
        yield chat, library, meta
    dump(out / "metadata.json", dict(meta, end=now()))
