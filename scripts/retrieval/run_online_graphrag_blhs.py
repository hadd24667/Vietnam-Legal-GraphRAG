#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
End-to-end online GraphRAG orchestrator for Vietnamese Criminal Law (BLHS).

This script runs the full online phase:

  1. Hybrid retrieval         BM25 + FAISS
  2. Graph grounding          retrieved chunks -> KG focus / seed nodes
  3. Graph expansion          expand around grounded KG nodes
  4. Collect context          select final evidence chunks
  5. Organize context         group evidence + citation map + prompt_context
  6. Answer generation        Groq / Ollama answer generation

Outputs are saved under:

  data/runtime/{request_id}/
    retrieval.json
    grounding.json
    expansion.json
    context.json
    organized_context.json
    answer.json
    final_response.json

Example:

  python scripts/retrieval/run_online_graphrag_blhs.py ^
    --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" ^
    --provider groq ^
    --model llama-3.3-70b-versatile ^
    --max-chunks 4 ^
    --debug ^
    --output-json data/runtime/test/final_response.json

Notes:
  - This orchestrator intentionally calls existing scripts through subprocess first.
    That keeps the current research pipeline stable and makes it easy to wrap with FastAPI.
  - Later, each script can be refactored into importable functions/services.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------
# UTF-8 console safety for Windows / PowerShell
# ---------------------------------------------------------------------

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent              # scripts/retrieval
PROJECT_ROOT = SCRIPT_DIR.parent.parent                   # project root


def project_path(path: str | Path) -> Path:
    """Resolve a path relative to project root unless it is already absolute."""
    p = Path(path)
    return p if p.is_absolute() else PROJECT_ROOT / p


# ---------------------------------------------------------------------
# Defaults from environment
# ---------------------------------------------------------------------

DEFAULT_CHUNKS = Path(os.getenv("BLHS_CHUNKS_JSONL", "data/processed/chunks/blhs_chunks_all.jsonl"))

DEFAULT_BM25_INDEX = Path(os.getenv("BLHS_BM25_INDEX", "data/indexes/bm25/blhs_bm25.pkl"))
DEFAULT_BM25_MAPPING = Path(os.getenv("BLHS_BM25_MAPPING", "data/indexes/bm25/blhs_bm25_mapping.json"))
DEFAULT_FAISS_INDEX = Path(os.getenv("BLHS_FAISS_INDEX", "data/indexes/faiss/blhs_faiss.index"))
DEFAULT_FAISS_MAPPING = Path(os.getenv("BLHS_FAISS_MAPPING", "data/indexes/faiss/blhs_faiss_mapping.json"))

DEFAULT_PROVIDER = os.getenv("DEFAULT_PROVIDER", "groq")
DEFAULT_MODEL = os.getenv("GROQ_MODEL", os.getenv("DEFAULT_MODEL", "llama-3.3-70b-versatile"))

DEFAULT_MAX_CHUNKS = int(os.getenv("DEFAULT_MAX_CHUNKS", "4"))
DEFAULT_BM25_TOP_N = int(os.getenv("BLHS_BM25_TOP_N", "20"))
DEFAULT_DENSE_TOP_N = int(os.getenv("BLHS_DENSE_TOP_N", "20"))
DEFAULT_FINAL_TOP_K = int(os.getenv("BLHS_FINAL_TOP_K", "10"))
DEFAULT_GROUNDING_TOP_K = int(os.getenv("BLHS_GROUNDING_TOP_K", "10"))
DEFAULT_MAX_HOPS = int(os.getenv("BLHS_MAX_HOPS", "1"))

DEFAULT_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
DEFAULT_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "512"))
DEFAULT_TIMEOUT = int(os.getenv("PIPELINE_STEP_TIMEOUT", "300"))

DEFAULT_NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
DEFAULT_NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
DEFAULT_NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "12345678")
DEFAULT_NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "criminallegalkg")


# ---------------------------------------------------------------------
# IO helpers
# ---------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def generate_request_id(prefix: str = "Q") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_uuid = uuid.uuid4().hex[:8]
    return f"{prefix}_{ts}_{short_uuid}"


def ensure_runtime_dir(request_id: str) -> Path:
    runtime_dir = project_path("data/runtime") / request_id
    runtime_dir.mkdir(parents=True, exist_ok=True)
    return runtime_dir


def read_json(path: str | Path) -> Dict[str, Any]:
    p = project_path(path)
    if not p.exists():
        raise FileNotFoundError(f"JSON file not found: {p}")
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str | Path, data: Dict[str, Any]) -> None:
    p = project_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def path_for_cli(path: str | Path) -> str:
    """Return a path string usable by subprocess CLI."""
    return str(project_path(path))


def compact_text(text: str, max_len: int = 500) -> str:
    text = " ".join((text or "").split())
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


# ---------------------------------------------------------------------
# Subprocess runner
# ---------------------------------------------------------------------

def run_script(
    script_name: str,
    args: List[str],
    timeout: int = DEFAULT_TIMEOUT,
    live_output: bool = False,
) -> Dict[str, Any]:
    """
    Run one pipeline script under scripts/retrieval.

    Returns:
      {
        success,
        returncode,
        stdout,
        stderr,
        duration_seconds,
        command
      }
    """
    script_path = SCRIPT_DIR / script_name
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    cmd = [sys.executable, str(script_path)] + args

    print("\n" + "=" * 80)
    print(f"Running: {' '.join(cmd)}")
    print("=" * 80)

    start = time.perf_counter()

    try:
        if live_output:
            # Useful for LLM streaming in CLI mode. For FastAPI, use stream=False.
            proc = subprocess.run(
                cmd,
                cwd=str(PROJECT_ROOT),
                timeout=timeout,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            duration = time.perf_counter() - start
            success = proc.returncode == 0
            return {
                "success": success,
                "returncode": proc.returncode,
                "stdout": "",
                "stderr": "",
                "duration_seconds": duration,
                "command": cmd,
            }

        proc = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        duration = time.perf_counter() - start
        success = proc.returncode == 0

        status = "✓ SUCCESS" if success else "✗ FAILED"
        print(f"{status} | returncode={proc.returncode} | duration={duration:.2f}s")

        if proc.stdout:
            print("\nStdout tail:")
            print(proc.stdout[-2500:] if len(proc.stdout) > 2500 else proc.stdout)

        if proc.stderr and not success:
            print("\nStderr tail:")
            print(proc.stderr[-2500:] if len(proc.stderr) > 2500 else proc.stderr)

        return {
            "success": success,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "duration_seconds": duration,
            "command": cmd,
        }

    except subprocess.TimeoutExpired as e:
        duration = time.perf_counter() - start
        print(f"✗ TIMEOUT | timeout={timeout}s | duration={duration:.2f}s")
        return {
            "success": False,
            "returncode": -1,
            "stdout": e.stdout or "",
            "stderr": e.stderr or f"Timed out after {timeout}s",
            "duration_seconds": duration,
            "command": cmd,
        }
    except Exception as e:
        duration = time.perf_counter() - start
        print(f"✗ ERROR | {e}")
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": str(e),
            "duration_seconds": duration,
            "command": cmd,
        }


def assert_step_success(step_name: str, result: Dict[str, Any], expected_output: Path) -> None:
    if not result.get("success"):
        raise RuntimeError(
            f"{step_name} failed. "
            f"returncode={result.get('returncode')}; "
            f"stderr={compact_text(result.get('stderr') or '', 1000)}"
        )
    if not expected_output.exists():
        raise RuntimeError(f"{step_name} succeeded but output file was not created: {expected_output}")


# ---------------------------------------------------------------------
# Neo4j args
# ---------------------------------------------------------------------

def build_neo4j_args(
    neo4j_uri: str,
    neo4j_user: str,
    neo4j_password: str,
    neo4j_database: str,
) -> List[str]:
    return [
        "--neo4j-uri", neo4j_uri,
        "--neo4j-user", neo4j_user,
        "--neo4j-password", neo4j_password,
        "--neo4j-database", neo4j_database,
    ]


# ---------------------------------------------------------------------
# Pipeline steps
# ---------------------------------------------------------------------

def step_hybrid_retrieval(
    query: str,
    runtime_dir: Path,
    chunks_jsonl: Path,
    bm25_index: Path,
    bm25_mapping: Path,
    faiss_index: Path,
    faiss_mapping: Path,
    bm25_top_n: int,
    dense_top_n: int,
    final_top_k: int,
    debug: bool,
) -> Tuple[Path, Dict[str, Any]]:
    output_json = runtime_dir / "retrieval.json"

    args = [
        "--query", query,
        "--chunks", str(chunks_jsonl),
        "--bm25-index", str(bm25_index),
        "--bm25-mapping", str(bm25_mapping),
        "--faiss-index", str(faiss_index),
        "--faiss-mapping", str(faiss_mapping),
        "--bm25-top-n", str(bm25_top_n),
        "--dense-top-n", str(dense_top_n),
        "--final-top-k", str(final_top_k),
        "--output-json", str(output_json),
    ]

    if debug:
        args.append("--show-intermediate")

    result = run_script("hybrid_retrieve_blhs.py", args)
    assert_step_success("Hybrid retrieval", result, output_json)
    return output_json, result


def step_graph_grounding(
    retrieval_json: Path,
    runtime_dir: Path,
    grounding_top_k: int,
    neo4j_args: List[str],
    pass_neo4j_args: bool,
) -> Tuple[Path, Dict[str, Any]]:
    output_json = runtime_dir / "grounding.json"

    args = [
        "--hybrid-json", str(retrieval_json),
        "--top-k", str(grounding_top_k),
        "--output-json", str(output_json),
    ]

    if pass_neo4j_args:
        args.extend(neo4j_args)

    result = run_script("graph_grounding_blhs.py", args)
    assert_step_success("Graph grounding", result, output_json)
    return output_json, result


def step_graph_expansion(
    grounding_json: Path,
    runtime_dir: Path,
    max_hops: int,
    neo4j_args: List[str],
    pass_neo4j_args: bool,
) -> Tuple[Path, Dict[str, Any]]:
    output_json = runtime_dir / "expansion.json"

    args = [
        "--grounding-json", str(grounding_json),
        "--max-hops", str(max_hops),
        "--output-json", str(output_json),
    ]

    if pass_neo4j_args:
        args.extend(neo4j_args)

    result = run_script("graph_expansion_blhs.py", args)
    assert_step_success("Graph expansion", result, output_json)
    return output_json, result


def step_collect_context(
    query: str,
    expansion_json: Path,
    runtime_dir: Path,
    chunks_jsonl: Path,
    max_chunks: int,
) -> Tuple[Path, Dict[str, Any]]:
    output_json = runtime_dir / "context.json"

    args = [
        "--query", query,
        "--expansion-json", str(expansion_json),
        "--chunks-jsonl", str(chunks_jsonl),
        "--max-chunks", str(max_chunks),
        "--output-json", str(output_json),
    ]

    result = run_script("collect_context_blhs.py", args)
    assert_step_success("Collect context", result, output_json)
    return output_json, result


def step_organize_context(
    context_json: Path,
    runtime_dir: Path,
) -> Tuple[Path, Dict[str, Any]]:
    output_json = runtime_dir / "organized_context.json"

    args = [
        "--input-json", str(context_json),
        "--output-json", str(output_json),
    ]

    result = run_script("organize_context_blhs.py", args)
    assert_step_success("Organize context", result, output_json)
    return output_json, result


def step_answer_generation(
    organized_context_json: Path,
    runtime_dir: Path,
    provider: str,
    model: str,
    stream: bool,
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> Tuple[Path, Dict[str, Any]]:
    output_json = runtime_dir / "answer.json"

    args = [
        "--input-json", str(organized_context_json),
        "--output-json", str(output_json),
        "--provider", provider,
        "--model", model,
        "--temperature", str(temperature),
        "--max-tokens", str(max_tokens),
        "--timeout", str(timeout),
    ]

    if stream:
        args.append("--stream")

    # For CLI demos we can show streaming from the child process.
    # For FastAPI usage, call this orchestrator with stream=False.
    result = run_script(
        "answer_generation_blhs.py",
        args,
        timeout=timeout + 30,
        live_output=stream,
    )
    assert_step_success("Answer generation", result, output_json)
    return output_json, result


# ---------------------------------------------------------------------
# Final response builder
# ---------------------------------------------------------------------

def citation_is_used(answer: str, citation_id: Optional[str]) -> bool:
    return bool(citation_id and citation_id in (answer or ""))


def build_citations(answer_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    answer_generation_blhs.py outputs citation_map as a list.
    Convert it into a frontend-friendly citations list.
    """
    answer = answer_data.get("answer", "") or ""
    citation_map = answer_data.get("citation_map") or []

    citations: List[Dict[str, Any]] = []
    for item in citation_map:
        cid = item.get("citation_id")
        citations.append({
            "citation_id": cid,
            "chunk_id": item.get("chunk_id"),
            "role": item.get("role"),
            "citation_label": item.get("citation_label"),
            "source_id": item.get("source_id"),
            "article_no": item.get("article_no"),
            "clause_no": item.get("clause_no"),
            "point_no": item.get("point_no"),
            "text": item.get("text"),
            "text_preview": item.get("text_preview"),
            "used_in_answer": citation_is_used(answer, cid),
        })

    return citations


def build_focus_summary(context_data: Dict[str, Any], answer_data: Dict[str, Any]) -> Dict[str, Any]:
    # Prefer answer focus_summary from organized context. Fall back to context focus.
    if isinstance(answer_data.get("focus_summary"), dict):
        return answer_data["focus_summary"]

    focus = context_data.get("focus") or {}
    article_no = focus.get("article_no")
    clause_no = focus.get("clause_no")
    point_no = focus.get("point_no")
    legal_focus_label = None

    if article_no:
        legal_focus_label = f"Điều {article_no}"
        if clause_no:
            legal_focus_label += f" khoản {clause_no}"
        if point_no:
            legal_focus_label += f" điểm {point_no}"

    return {
        "article_no": article_no,
        "clause_no": clause_no,
        "point_no": point_no,
        "circumstance": focus.get("circumstance"),
        "circumstance_id": focus.get("circumstance_id"),
        "circumstance_citation": focus.get("circumstance_citation"),
        "legal_focus_label": legal_focus_label,
    }


def compact_selected_chunks(selected_chunks: List[Dict[str, Any]], limit: int = 10) -> List[Dict[str, Any]]:
    output = []
    for ch in selected_chunks[:limit]:
        output.append({
            "chunk_id": ch.get("chunk_id"),
            "role": ch.get("role"),
            "chunk_type": ch.get("chunk_type"),
            "citation_label": ch.get("citation_label"),
            "article_no": ch.get("article_no"),
            "clause_no": ch.get("clause_no"),
            "point_no": ch.get("point_no"),
            "selection_reason": ch.get("selection_reason"),
            "score": ch.get("score"),
            "adjusted_score": ch.get("adjusted_score"),
            "text": ch.get("text") or "",
            "text_preview": ch.get("text_preview") or compact_text(ch.get("text") or "", 450),
        })
    return output


def build_final_response(
    query: str,
    provider: str,
    model: str,
    request_id: str,
    runtime_dir: Path,
    answer_json: Path,
    context_json: Path,
    organized_context_json: Path,
    timings: Dict[str, float],
    debug: bool,
    artifact_paths: Dict[str, str],
) -> Dict[str, Any]:
    answer_data = read_json(answer_json)
    context_data = read_json(context_json)
    organized_data = read_json(organized_context_json)

    answer_text = answer_data.get("answer", "") or ""
    citations = build_citations(answer_data)
    focus_summary = build_focus_summary(context_data, answer_data)

    selected_chunks = context_data.get("selected_chunks") or []

    response: Dict[str, Any] = {
        "success": True,
        "query": query,
        "answer": answer_text,
        "citations": citations,
        "focus_summary": focus_summary,
        "provider": provider,
        "model": model,
        "request_id": request_id,
        "timestamp": now_iso(),
        "timing": timings,
        "citation_sanity_check": answer_data.get("citation_sanity_check"),
        "usage": answer_data.get("usage"),
        "artifact_paths": artifact_paths,
    }

    # Always include compact evidence for frontend citation/debug cards.
    response["selected_chunks"] = compact_selected_chunks(selected_chunks)

    # Keep main response relatively light. Full debug is useful for research UI.
    if debug:
        response["organized_context"] = organized_data.get("organized_context", {})
        response["prompt_context"] = organized_data.get("prompt_context")
        response["answer_guidelines"] = organized_data.get("answer_guidelines")
        response["raw_answer_result"] = answer_data
        response["raw_context_stats"] = context_data.get("stats")
    else:
        response["organized_group_counts"] = (organized_data.get("stats") or {}).get("group_counts")
        response["prompt_context_preview"] = compact_text(organized_data.get("prompt_context") or "", 1200)

    return response


def build_error_response(
    query: str,
    request_id: str,
    runtime_dir: Path,
    provider: str,
    model: str,
    failed_stage: str,
    error: str,
    timings: Dict[str, float],
    artifact_paths: Dict[str, str],
) -> Dict[str, Any]:
    return {
        "success": False,
        "query": query,
        "answer": "",
        "citations": [],
        "focus_summary": None,
        "provider": provider,
        "model": model,
        "request_id": request_id,
        "timestamp": now_iso(),
        "failed_stage": failed_stage,
        "error": error,
        "timing": timings,
        "artifact_paths": artifact_paths,
    }


# ---------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------

def run_online_graphrag(
    query: str,
    provider: str = DEFAULT_PROVIDER,
    model: str = DEFAULT_MODEL,
    max_chunks: int = DEFAULT_MAX_CHUNKS,
    stream: bool = False,
    debug: bool = False,
    request_id: Optional[str] = None,
    chunks_jsonl: Path = DEFAULT_CHUNKS,
    bm25_index: Path = DEFAULT_BM25_INDEX,
    bm25_mapping: Path = DEFAULT_BM25_MAPPING,
    faiss_index: Path = DEFAULT_FAISS_INDEX,
    faiss_mapping: Path = DEFAULT_FAISS_MAPPING,
    bm25_top_n: int = DEFAULT_BM25_TOP_N,
    dense_top_n: int = DEFAULT_DENSE_TOP_N,
    final_top_k: int = DEFAULT_FINAL_TOP_K,
    grounding_top_k: int = DEFAULT_GROUNDING_TOP_K,
    max_hops: int = DEFAULT_MAX_HOPS,
    neo4j_uri: str = DEFAULT_NEO4J_URI,
    neo4j_user: str = DEFAULT_NEO4J_USER,
    neo4j_password: str = DEFAULT_NEO4J_PASSWORD,
    neo4j_database: str = DEFAULT_NEO4J_DATABASE,
    pass_neo4j_args: bool = True,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: int = DEFAULT_TIMEOUT,
) -> Dict[str, Any]:
    request_id = request_id or generate_request_id()
    runtime_dir = ensure_runtime_dir(request_id)

    chunks_jsonl = project_path(chunks_jsonl)
    bm25_index = project_path(bm25_index)
    bm25_mapping = project_path(bm25_mapping)
    faiss_index = project_path(faiss_index)
    faiss_mapping = project_path(faiss_mapping)

    artifact_paths: Dict[str, str] = {
        "runtime_dir": str(runtime_dir),
        "retrieval_json": str(runtime_dir / "retrieval.json"),
        "grounding_json": str(runtime_dir / "grounding.json"),
        "expansion_json": str(runtime_dir / "expansion.json"),
        "context_json": str(runtime_dir / "context.json"),
        "organized_context_json": str(runtime_dir / "organized_context.json"),
        "answer_json": str(runtime_dir / "answer.json"),
        "final_response_json": str(runtime_dir / "final_response.json"),
    }

    print("\n" + "=" * 80)
    print("VIETNAMESE CRIMINAL LAW GRAPHRAG - ONLINE PIPELINE")
    print("=" * 80)
    print(f"Request ID : {request_id}")
    print(f"Query      : {query}")
    print(f"Provider   : {provider}")
    print(f"Model      : {model}")
    print(f"Max chunks : {max_chunks}")
    print(f"Stream     : {stream}")
    print(f"Debug      : {debug}")
    print(f"Runtime dir: {runtime_dir}")
    print("=" * 80)

    timings: Dict[str, float] = {}
    pipeline_start = time.perf_counter()
    failed_stage = "unknown"

    neo4j_args = build_neo4j_args(
        neo4j_uri=neo4j_uri,
        neo4j_user=neo4j_user,
        neo4j_password=neo4j_password,
        neo4j_database=neo4j_database,
    )

    try:
        failed_stage = "hybrid_retrieval"
        t = time.perf_counter()
        retrieval_json, _ = step_hybrid_retrieval(
            query=query,
            runtime_dir=runtime_dir,
            chunks_jsonl=chunks_jsonl,
            bm25_index=bm25_index,
            bm25_mapping=bm25_mapping,
            faiss_index=faiss_index,
            faiss_mapping=faiss_mapping,
            bm25_top_n=bm25_top_n,
            dense_top_n=dense_top_n,
            final_top_k=final_top_k,
            debug=debug,
        )
        timings["retrieval_seconds"] = round(time.perf_counter() - t, 4)

        failed_stage = "graph_grounding"
        t = time.perf_counter()
        grounding_json, _ = step_graph_grounding(
            retrieval_json=retrieval_json,
            runtime_dir=runtime_dir,
            grounding_top_k=grounding_top_k,
            neo4j_args=neo4j_args,
            pass_neo4j_args=pass_neo4j_args,
        )
        timings["grounding_seconds"] = round(time.perf_counter() - t, 4)

        failed_stage = "graph_expansion"
        t = time.perf_counter()
        expansion_json, _ = step_graph_expansion(
            grounding_json=grounding_json,
            runtime_dir=runtime_dir,
            max_hops=max_hops,
            neo4j_args=neo4j_args,
            pass_neo4j_args=pass_neo4j_args,
        )
        timings["expansion_seconds"] = round(time.perf_counter() - t, 4)

        failed_stage = "collect_context"
        t = time.perf_counter()
        context_json, _ = step_collect_context(
            query=query,
            expansion_json=expansion_json,
            runtime_dir=runtime_dir,
            chunks_jsonl=chunks_jsonl,
            max_chunks=max_chunks,
        )
        timings["collect_context_seconds"] = round(time.perf_counter() - t, 4)

        failed_stage = "organize_context"
        t = time.perf_counter()
        organized_context_json, _ = step_organize_context(
            context_json=context_json,
            runtime_dir=runtime_dir,
        )
        timings["organize_context_seconds"] = round(time.perf_counter() - t, 4)

        failed_stage = "answer_generation"
        t = time.perf_counter()
        answer_json, _ = step_answer_generation(
            organized_context_json=organized_context_json,
            runtime_dir=runtime_dir,
            provider=provider,
            model=model,
            stream=stream,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        timings["answer_generation_seconds"] = round(time.perf_counter() - t, 4)

        timings["total_seconds"] = round(time.perf_counter() - pipeline_start, 4)

        final_response = build_final_response(
            query=query,
            provider=provider,
            model=model,
            request_id=request_id,
            runtime_dir=runtime_dir,
            answer_json=answer_json,
            context_json=context_json,
            organized_context_json=organized_context_json,
            timings=timings,
            debug=debug,
            artifact_paths=artifact_paths,
        )

        final_path = runtime_dir / "final_response.json"
        write_json(final_path, final_response)

        print("\n" + "=" * 80)
        print("PIPELINE COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print(f"Final response: {final_path}")
        print(f"Total time    : {timings['total_seconds']:.2f}s")
        print("=" * 80)

        return final_response

    except Exception as e:
        timings["total_seconds"] = round(time.perf_counter() - pipeline_start, 4)
        error_response = build_error_response(
            query=query,
            request_id=request_id,
            runtime_dir=runtime_dir,
            provider=provider,
            model=model,
            failed_stage=failed_stage,
            error=str(e),
            timings=timings,
            artifact_paths=artifact_paths,
        )

        final_path = runtime_dir / "final_response.json"
        write_json(final_path, error_response)

        print("\n" + "=" * 80)
        print("PIPELINE FAILED")
        print("=" * 80)
        print(f"Failed stage  : {failed_stage}")
        print(f"Error         : {e}")
        print(f"Error response: {final_path}")
        print("=" * 80)

        return error_response


# ---------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="End-to-end online GraphRAG orchestrator for Vietnamese Criminal Law."
    )

    parser.add_argument("--query", required=True, help="Vietnamese legal question.")
    parser.add_argument("--provider", choices=["groq", "ollama"], default=DEFAULT_PROVIDER)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-chunks", type=int, default=DEFAULT_MAX_CHUNKS)
    parser.add_argument("--stream", action="store_true", help="Stream answer generation output.")
    parser.add_argument("--debug", action="store_true", help="Include full debug context in final response.")
    parser.add_argument("--request-id", default=None, help="Optional fixed request id.")
    parser.add_argument("--output-json", type=Path, default=None, help="Optional extra output path for final response.")

    parser.add_argument("--chunks-jsonl", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--bm25-index", type=Path, default=DEFAULT_BM25_INDEX)
    parser.add_argument("--bm25-mapping", type=Path, default=DEFAULT_BM25_MAPPING)
    parser.add_argument("--faiss-index", type=Path, default=DEFAULT_FAISS_INDEX)
    parser.add_argument("--faiss-mapping", type=Path, default=DEFAULT_FAISS_MAPPING)

    parser.add_argument("--bm25-top-n", type=int, default=DEFAULT_BM25_TOP_N)
    parser.add_argument("--dense-top-n", type=int, default=DEFAULT_DENSE_TOP_N)
    parser.add_argument("--final-top-k", type=int, default=DEFAULT_FINAL_TOP_K)
    parser.add_argument("--grounding-top-k", type=int, default=DEFAULT_GROUNDING_TOP_K)
    parser.add_argument("--max-hops", type=int, default=DEFAULT_MAX_HOPS)

    parser.add_argument("--neo4j-uri", default=DEFAULT_NEO4J_URI)
    parser.add_argument("--neo4j-user", default=DEFAULT_NEO4J_USER)
    parser.add_argument("--neo4j-password", default=DEFAULT_NEO4J_PASSWORD)
    parser.add_argument("--neo4j-database", default=DEFAULT_NEO4J_DATABASE)
    parser.add_argument(
        "--no-neo4j-args",
        action="store_true",
        help="Do not pass Neo4j CLI args to grounding/expansion scripts. Use only if those scripts do not accept them.",
    )

    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    final_response = run_online_graphrag(
        query=args.query,
        provider=args.provider,
        model=args.model,
        max_chunks=args.max_chunks,
        stream=args.stream,
        debug=args.debug,
        request_id=args.request_id,
        chunks_jsonl=args.chunks_jsonl,
        bm25_index=args.bm25_index,
        bm25_mapping=args.bm25_mapping,
        faiss_index=args.faiss_index,
        faiss_mapping=args.faiss_mapping,
        bm25_top_n=args.bm25_top_n,
        dense_top_n=args.dense_top_n,
        final_top_k=args.final_top_k,
        grounding_top_k=args.grounding_top_k,
        max_hops=args.max_hops,
        neo4j_uri=args.neo4j_uri,
        neo4j_user=args.neo4j_user,
        neo4j_password=args.neo4j_password,
        neo4j_database=args.neo4j_database,
        pass_neo4j_args=not args.no_neo4j_args,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
    )

    if args.output_json:
        write_json(args.output_json, final_response)
        print(f"\nAlso saved final response to: {project_path(args.output_json)}")

    print("\n" + "=" * 80)
    print("FINAL ANSWER")
    print("=" * 80)
    print(final_response.get("answer") or "")

    if not final_response.get("success"):
        print("\nERROR:")
        print(final_response.get("error"))
        print(f"Failed stage: {final_response.get('failed_stage')}")

    citations = final_response.get("citations") or []
    if citations:
        print("\nCITATIONS:")
        for cit in citations:
            used = "used" if cit.get("used_in_answer") else "not-used"
            print(f"  {cit.get('citation_id')} {cit.get('citation_label')} ({used})")

    print("\nTIMING:")
    for key, value in (final_response.get("timing") or {}).items():
        try:
            print(f"  {key}: {float(value):.2f}s")
        except Exception:
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
