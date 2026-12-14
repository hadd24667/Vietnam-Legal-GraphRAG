"""Product adapters plus matched component runs. Only identifiers and prompts enter ranking."""
import json
import sys
import time
from pathlib import Path

from research.release import Release, REPO
from research.search import Search
from .benchmark import build
from .runtime import BASE, CONFIG, dump, emit, services, sha


def original(chat, query):
    r = chat.retrieval_service.retrieve(query, top_k=5, use_cache=False)
    ids = [x["chunk_id"] for x in r["results"]]
    grounded = chat.graph_service.ground_chunks(ids)
    if grounded["missing_chunks"]:
        raise ValueError("Missing seeds")
    expansion = chat.graph_service.expand(grounding=grounded, max_hops=1)
    try:
        ctx = chat.context_service.collect_context(query, expansion, 4)
    except ValueError as exc:
        if not str(exc).startswith("No candidate chunks"):
            raise
        ctx = dict(selected_chunks=[], stats=dict(candidate_count=0), error=str(exc))
    if ctx["selected_chunks"]:
        chat.context_service.organize_context(ctx)
    else:
        ctx.setdefault("error", "No selected_chunks found in context payload.")
    return ids, ctx


def run(chat, library, older, queries, f, catalog):
    engine = library.search
    for i, (key, query) in enumerate(queries.items()):
        def save(arm, items, status="search", **extra):
            tokens = engine.count("\n".join(catalog[x]["text"] for x in items))
            emit(f, dict(id=key, arm=arm, items=items, status=status, tokens=tokens, **extra))

        def paths(source, selected):
            ids = []
            for path in selected:
                name = source.edition + ":" + path
                if name not in catalog:
                    catalog[name] = dict(article=path.split("#")[0].split("/")[0],
                                         path=path, text=source.citation(path)["text"])
                ids.append(name)
            return ids

        for product in (["v1", "v21"] if i % 2 == 0 else ["v21", "v1"]):
            t = time.perf_counter()
            if product == "v1":
                seeds, ctx = original(chat, query)
                ms = round(1000 * (time.perf_counter() - t), 3)
                selected = [x["chunk_id"] for x in ctx["selected_chunks"]]
                for name in seeds + selected:
                    chunk = chat.retrieval_service.chunk_metadata[name]
                    catalog[name] = dict(article=str(chunk["article_no"]), text=chunk["text"],
                                         label=chunk["citation_label"], kind=chunk["chunk_type"])
                assert all(catalog[x["chunk_id"]]["text"] == x["text"] for x in ctx["selected_chunks"])
                save("v1", selected, "error" if "error" in ctx else "search", ms=ms,
                     seeds=seeds, candidates=ctx["stats"]["candidate_count"], error=ctx.get("error"))
                save("seeds", seeds[:4])
            else:
                e = library.lookup(query)
                ms = round(1000 * (time.perf_counter() - t), 3)
                save("v21", paths(library.source, e.paths), e.status, ms=ms, mode=e.mode,
                     promoted=e.promoted, seeds=e.seeds, packed=e.tokens, purpose=e.purpose)
        e = library.lookup(query, mode="text")
        save("native_text", paths(library.source, e.paths), e.status, seeds=e.seeds, packed=e.tokens)
        vec = engine.encoder.encode([query])[0]
        for search in [engine, older]:
            scores = search.scores(query, vector=vec)
            methods = [(c, "text") for c in CONFIG["channels"]]
            methods.extend(("weighted", a) for a in CONFIG["alternatives"])
            if search is older:
                methods = [("weighted", "text")]
            for channel, arm in methods:
                for cap in CONFIG["caps"]:
                    result = search.evidence(query, channel=channel, arm=arm, budget=cap, scores=scores)
                    prefix = "repo" if search is older else channel if arm == "text" else arm
                    ids = [c["id"].split(":")[1] for c in result["citations"]]
                    trace = dict(seeds=result["seeds"], packed=result["tokens"])
                    if cap == CONFIG["caps"][0] and arm == "text":
                        trace["rank"] = [r["unit"] for r in result["ranking"]]
                    if arm != "text":
                        trace["insertions"] = [x for x in result["packing"] if x["via"] == arm]
                    save(f"{prefix}_{cap}", paths(search.release, ids), result["status"], **trace)
        print(i + 1, key, flush=True)


def main(out):
    bench, queries = build()
    path = BASE / "bench/v1.json"
    if json.loads(path.read_text("utf8")) != bench:
        raise ValueError("Benchmark changed")
    catalog = {}
    with services(out, __file__) as (chat, library, meta):
        older = Search(Release(REPO), dense=True)
        meta.update(benchmark=sha(path), older=older.release.release,
                    indexes=[s.info for s in (library.search, older)])
        original(chat, "Hình phạt tiền được tính ra sao?")
        with (out / "retrieval.jsonl").open("x", encoding="utf8") as f:
            run(chat, library, older, queries, f, catalog)
        dump(out / "catalog.json", catalog)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
