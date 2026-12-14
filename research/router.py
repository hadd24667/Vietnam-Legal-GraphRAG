"""Bounded live 9Router diagnostics on public, frozen fixtures only."""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests
from dotenv import dotenv_values

from research.baseline import RUNS
from research.receipt import sha
from research.release import Release
from research.rubric import load_cases, score, validate_cases

PICKS = {"legacy": ["Q003", "Q013", "Q030"], "pilot": ["D019", "D020", "D021", "D022"]}
ARMS = ("text", "links", "gold")
SYSTEM = """Bạn là trợ lý tra cứu một phiên bản Bộ luật Hình sự Việt Nam dùng trong nghiên cứu.
Chỉ dựa vào các đoạn được cung cấp. Không suy đoán điều luật áp dụng hiện nay.
Nếu thiếu điều kiện, khoản hoặc điểm cần thiết, trả về {"status":"insufficient","claims":[]}.
Nếu đủ, trả về duy nhất một đối tượng JSON theo mẫu {"status":"answer","claims":[{"text":"...","citations":[1,2]}]}.
Viết các nhận định bằng tiếng Việt, đầy đủ nhưng ngắn gọn. Mỗi nhận định phải chứa các số tham chiếu trong trường citations trỏ tới chính xác các đoạn hỗ trợ. Với điểm, dẫn cả câu dẫn của khoản. Giữ nguyên các mốc, từ chỉ điều kiện, từ nối và ngoại lệ. Không diễn giải nội dung mà dẫn chiếu tới nếu thiếu đoạn đích. Không thêm tư vấn cá nhân hay văn bản ngoài tài liệu."""
DIR = Path("research/results")


def configuration(path):
    values = dotenv_values(path, interpolate=False) if path else os.environ
    for key in ("NINE_ROUTER_ENDPOINT", "NINE_ROUTER_MODEL", "NINE_ROUTER_API_KEY"):
        os.environ[key] = (values.get(key) or "").strip()
    url = urlsplit(os.environ["NINE_ROUTER_ENDPOINT"])
    model = os.environ["NINE_ROUTER_MODEL"]
    if (
        url.scheme not in ("http", "https")
        or url.hostname not in ("localhost", "127.0.0.1", "::1")
        or url.username
        or url.query
    ):
        raise ValueError("Requires configured local 9Router")
    if not model or model == os.environ["NINE_ROUTER_API_KEY"]:
        raise ValueError("Missing model")
    return model


def safe_model(text):
    if (
        isinstance(text, str)
        and re.fullmatch(r"[\w./():+-]{1,80}", text)
        and not re.search(r"sk-|[a-zA-Z\d]{28,}", text)
    ):
        return text
    return None


def original_context(folder, qid):
    raw = json.loads((folder / f"{qid}.json").read_text("utf-8"))
    clean = {k: v for k, v in raw.items() if k != "source_chunks_jsonl"}
    h = sha(json.dumps(clean, sort_keys=True, ensure_ascii=False))
    expected = json.loads((DIR / "baseline/manifest.json").read_text("utf-8"))[
        "context_sha256"
    ][qid]
    if h != expected:
        raise ValueError("Legacy context differs from frozen replay")
    return clean


def gold(case, r):
    # One reviewed set per claim would suffice. These development cases each
    # have only one listed alternative. Include headings for readability.
    paths = []
    for issue in case["issues"]:
        for key in issue["any_of"][0]:
            paths.extend([key.split("/")[0] + "#heading", key])
    return list(dict.fromkeys(paths))


def request_text(case, r, paths):
    lines = [r.edition]
    for n, p in enumerate(paths, 1):
        lines.append(f"[{n}] {p} | {r.citation(p)['text']}")
    return (
        "Câu hỏi: "
        + case["query"]
        + "\nKý hiệu vị trí: điều/khoản/điểm. #heading là tiêu đề.\nNguồn:\n"
        + "\n".join(lines)
    )


def inspect_claims(answer, paths):
    try:
        parsed = json.loads(answer)
    except (json.JSONDecodeError, TypeError):
        return {"status": "invalid_json"}
    if (
        not isinstance(parsed, dict)
        or set(parsed) != {"status", "claims"}
        or not isinstance(parsed["claims"], list)
    ):
        return {"status": "invalid_shape"}
    if parsed["status"] == "insufficient" and not parsed["claims"]:
        return {"status": "insufficient"}
    if parsed["status"] != "answer" or not parsed["claims"]:
        return {"status": "invalid_shape"}
    used = set()
    groups = []
    for claim in parsed["claims"]:
        if (
            not isinstance(claim, dict)
            or set(claim) != {"text", "citations"}
            or not isinstance(claim["text"], str)
            or not claim["text"].strip()
        ):
            return {"status": "invalid_claim"}
        indices = claim["citations"]
        if (
            not isinstance(indices, list)
            or not indices
            or not all(type(i) is int and 1 <= i <= len(paths) for i in indices)
        ):
            return {"status": "invalid_citation"}
        used.update(indices)
        groups.append(indices)
    chosen = [paths[i - 1] for i in sorted(used)]
    return {
        "status": "answer",
        "claims": len(parsed["claims"]),
        "cited_paths": chosen,
        "claim_citations": groups,
        "missing_parent_claims": missing_parents(paths, groups),
    }


def evaluate(answer, case, r, paths):
    result = inspect_claims(answer, paths)
    if result["status"] == "answer":
        cites = [r.citation(p) for p in result["cited_paths"]]
        result["complete_cited_set"] = score(case, r, cites, "answer")[
            "complete_evidence"
        ]
    return result


def missing_parents(paths, groups):
    """Find point markers missing their clause lead in the same claim."""
    missing = []
    for i, indices in enumerate(groups, 1):
        cited = {paths[j - 1] for j in indices}
        if any(p.count("/") == 2 and p.rsplit("/", 1)[0] not in cited for p in cited):
            missing.append(i)
    return missing


def call(model, system, prompt, legacy=None):
    # Never log provider error bodies, headers, paths, keys, or hidden reasoning.
    from app.services.llm_service import LLMService, answer_mod

    config = os.environ
    key = config.get("NINE_ROUTER_API_KEY", "")
    if (key and key in system + prompt) or re.search(r"[A-Z]:[\\/]", prompt):
        raise ValueError("Unsafe prompt")
    start = time.perf_counter()
    try:
        if legacy is not None:
            data = LLMService().generate(
                legacy,
                "9router",
                model,
                temperature=0,
                max_tokens=512,
                timeout=120,
                stream=False,
            )
            raw = data["raw_response"]
            text = raw["choices"][0]["message"]["content"].strip()
        else:
            url = (
                config["NINE_ROUTER_ENDPOINT"]
                .rstrip("/")
                .removesuffix("/chat/completions")
            )
            text, raw = answer_mod.call_openai_chat(
                prompt=prompt,
                system_prompt=system,
                model=model,
                api_key=key,
                endpoint=url + "/chat/completions",
                temperature=0.0,
                max_tokens=1024,
                timeout=120,
                provider_name="9Router",
                stream=False,
            )
        if not text or (key and key in text):
            return "", {"error": "empty_or_rejected"}
        usage = raw.get("usage") or {}
        return text, {
            "seconds": round(time.perf_counter() - start, 3),
            "served_model": safe_model(raw.get("model")),
            "finish": raw["choices"][0].get("finish_reason"),
            "tokens": {
                k: usage[k]
                for k in ["prompt_tokens", "completion_tokens", "total_tokens"]
                if type(usage.get(k)) is int
            },
        }
    except (
        requests.RequestException,
        RuntimeError,
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        TypeError,
    ) as exc:
        error = {
            "error": type(exc).__name__,
            "seconds": round(time.perf_counter() - start, 3),
        }
        status = re.search(r"API error (\d{3})", str(exc))
        if status:
            error["http_status"] = int(status[1])
        return "", error


def family_first(cases):
    chosen = {}
    for case in cases:
        chosen.setdefault(case["family"], case["pair"])
    panel = [case for case in cases if case["pair"] == chosen[case["family"]]]
    if len(chosen) != 8 or len(panel) != 16:
        raise ValueError("Expected one pair from each of eight provision families")
    return panel


def dependency_trials(source):
    from .controls import expand_units
    from .index import documents
    from .rubric import FIXTURES
    from .sources import VN
    from .transfer_scores import read_run

    meta, _, rows = read_run(source)
    spec = meta["spec"]
    if (
        spec["panel"] != "dependencies"
        or spec["edition"] != VN
        or spec["source_sha256"]
        != sha((FIXTURES / "dependencies.json").read_text("utf-8"))
    ):
        raise ValueError("Only the authored Vietnamese dependency panel is allowed")
    r = Release(VN)
    cases = load_cases("dependencies")
    validate_cases(r, cases)
    docs = documents(r)
    matched = [
        row
        for row in rows
        if (row["mode"], row["method"], row["cap"]) == ("natural", "cross", 512)
    ]
    if spec["release"] != r.release or [x["id"] for x in matched] != [
        x["id"] for x in cases
    ]:
        raise ValueError("Wrong corpus or case order")
    by_id = {row["id"]: row["units"] for row in matched}
    arms = ("text", "feedback", "links", "gold")
    for i, case in enumerate(family_first(cases)):
        units = by_id[case["id"]]
        j = i % len(arms)
        for arm in arms[j:] + arms[:j]:
            paths = gold(case, r) if arm == "gold" else expand_units(docs, units[arm])
            yield (case, r, arm, paths, SYSTEM, request_text(case, r, paths), None)


def trials(mode, source):
    if mode == "dependencies":
        yield from dependency_trials(source)
        return

    from app.services.llm_service import answer_mod

    panel = "legacy" if mode in ("baseline", "repeat") else mode
    cases = [c for c in load_cases(panel) if c["id"] in PICKS[panel]]
    r = Release(cases[0]["edition"])
    validate_cases(r, cases)
    if mode == "baseline":
        for case in cases:
            orig = original_context(source, case["id"])
            yield (
                case,
                r,
                "A0",
                [],
                answer_mod.build_system_prompt(),
                answer_mod.build_user_prompt(orig),
                orig,
            )
        return
    report = json.loads((source / "report.json").read_text("utf-8"))
    if report["panel"] != panel or report["release"] != r.release:
        raise ValueError("Unexpected retrieval experiment")
    data = (source / "cases.jsonl").read_text("utf-8")
    if sha(data) != report["evidence_results_sha256"]:
        raise ValueError("Mismatched candidate records")
    matched = {
        (row["id"], row["arm"]): row
        for row in map(json.loads, data.splitlines())
        if row["channel"] == "cross" and row["budget"] == 512
    }
    for i, case in enumerate(cases):
        sequence = ARMS[i % 3 :] + ARMS[: i % 3]
        if mode == "repeat":
            if case["id"] != "Q030":
                continue
            sequence = ("links-2", "gold-2", "gold-3", "links-3")
        for arm in sequence:
            source_arm = arm.split("-")[0]
            paths = (
                gold(case, r)
                if source_arm == "gold"
                else matched[case["id"], source_arm]["paths"]
            )
            yield (case, r, arm, paths, SYSTEM, request_text(case, r, paths), None)


def run(mode, source, run_id, env):
    model = configuration(env)
    sys.path.insert(0, "backend")
    out = RUNS / "router" / run_id
    jobs = list(trials(mode, source))
    out.mkdir(parents=True, exist_ok=False)
    meta = {
        "provider": "9router",
        "requested_model": safe_model(model),
        "mode": mode,
        "temperature": 0,
        "max_tokens": 512 if mode == "baseline" else 1024,
        "stream": False,
        "trials": len(jobs),
        "selection": "A0" if mode == "baseline" else "cross-512 and fixture support",
        "at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if mode == "dependencies":
        meta.update(
            selection="first pair per family, natural cross-512 with feedback and fixture support",
            manifest_sha256=sha((source / "manifest.json").read_text("utf-8")),
        )
    (out / "info.json").write_bytes((json.dumps(meta, indent=2) + "\n").encode())
    cache = {}
    with (out / "diagnostics.jsonl").open("x", encoding="utf-8", newline="\n") as log:
        for case, r, arm, paths, system, prompt, legacy in jobs:
            item = case["id"] + "-" + arm
            h = sha(system + "\0" + prompt)
            row = {
                "id": case["id"],
                "arm": arm,
                "release": r.release,
                "prompt_sha256": h,
                "paths": paths,
            }
            if mode != "repeat" and h in cache:
                text, original = cache[h]
                row["reused_from"] = original
            else:
                text, details = call(model, system, prompt, legacy)
                row.update(details)
                if text:
                    cache[h] = text, item
            row["answer_sha256"] = sha(text)
            if legacy is None:
                row["context_complete"] = score(
                    case, r, [r.citation(k) for k in paths], "answer"
                )["complete_evidence"]
                row.update(
                    evaluate(text, case, r, paths)
                    if text
                    else {"status": "provider_failure"}
                )
            else:
                row["status"] = "response" if text else "provider_failure"
                row["markers"] = sorted(
                    {int(i) for i in re.findall(r"\[(\d+)\]", text)}
                )
            (out / f"{item}.txt").write_bytes(text.encode())
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
            print(
                item,
                row["status"],
                row.get("complete_cited_set"),
                row.get("seconds", "paired"),
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=["baseline", "legacy", "pilot", "repeat", "dependencies"]
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("--env-file", type=Path)
    options = parser.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+", options.run_id):
        parser.error("Use an unused local run name")
    run(options.mode, options.source, options.run_id, options.env_file)
