"""Run native QA on the new audit only. Record the provider boundary before validation."""
import asyncio
import sys
import time
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import requests

from .runtime import CONFIG, QUESTIONS, baseline, emit, services


def main(out):
    options = CONFIG["qa"]
    info = requests.get(baseline.OLLAMA + "/api/tags", timeout=5).json()
    model = next(m for m in info["models"] if m["name"] == options["model"])
    if model["digest"] != baseline.MODEL_DIGEST:
        raise ValueError("Wrong Ollama model")
    with services(out, __file__) as (chat, library, meta):
        from app.services.llm_service import answer_mod
        from v2.answers import answer
        from v2.api import Request

        meta.update(model=model, server=requests.get(baseline.OLLAMA + "/api/version", timeout=5).json())
        generate = answer_mod.call_ollama_generate

        def record(**kwargs):
            raw.update(prompt=kwargs["prompt"], system=kwargs["system_prompt"], timeout=kwargs["timeout"])
            text, data = generate(**kwargs)
            raw.update(text=text, **{k: v for k, v in data.items() if k not in ("context", "response")})
            return text, data

        with (out / "answers.jsonl").open("x", encoding="utf8") as f, patch.object(
            answer_mod, "call_ollama_generate", record
        ):
            for i, case in enumerate(baseline.read_rows(QUESTIONS)):
                for arm in (["v1", "v21"] if i % 2 == 0 else ["v21", "v1"]):
                    raw = {}
                    query = case["query"]
                    start = time.perf_counter()
                    if arm == "v1":
                        r = asyncio.run(chat.run_chat(query=query, **options))
                        result = dict(status="answer" if r.success else "error", text=r.answer,
                                      citations=[c.model_dump() for c in r.citations],
                                      error=r.error, timing=r.timing)
                    else:
                        evidence = library.lookup(query)
                        result = dict(asdict(answer(library, evidence, Request(query=query, **options))),
                                      evidence=asdict(evidence))
                    seconds = round(time.perf_counter() - start, 4)
                    emit(f, dict(id=case["id"], arm=arm, seconds=seconds, raw=raw, **result))
                    print(case["id"], arm, seconds, result["status"], flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
