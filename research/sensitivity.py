"""Post-hoc Q003 source ambiguity probe. Do not overwrite the frozen label."""

import argparse
import json
import sys
from pathlib import Path

from research.baseline import RUNS
from research.receipt import sha
from research.release import Release
from research.router import (
    SYSTEM,
    call,
    configuration,
    evaluate,
    request_text,
    safe_model,
)
from research.rubric import load_cases

EXTRA = ["173/4", "173/4/b", "173/1", "173/1/a", "173/1/b", "173/1/c", "173/1/d"]


def sensitivity(env, run_id):
    case = next(c for c in load_cases("legacy") if c["id"] == "Q003")
    case["issues"].append(
        {"claim": "khoảng trùng và điều kiện kèm theo", "any_of": [EXTRA]}
    )
    release = Release(case["edition"])
    paths = ["173#heading", "173/3", "173/3/a", *EXTRA]
    prompt = request_text(case, release, paths)
    model = configuration(env)
    sys.path.insert(0, "backend")
    out = RUNS / "router" / run_id
    out.mkdir(exist_ok=False, parents=True)
    answer, stats = call(model, SYSTEM, prompt)
    result = {
        "id": "Q003",
        "arm": "expanded_gold",
        "release": release.release,
        "paths": paths,
        "prompt_sha256": sha(SYSTEM + "\0" + prompt),
        "answer_sha256": sha(answer),
        "requested_model": safe_model(model),
        **stats,
        **(
            evaluate(answer, case, release, paths)
            if answer
            else {"status": "provider_failure"}
        ),
    }
    (out / "Q003-expanded_gold.txt").write_bytes(answer.encode())
    (out / "diagnostics.jsonl").write_bytes(
        (json.dumps(result, ensure_ascii=False) + "\n").encode()
    )
    print(result["status"], result.get("complete_cited_set"), result.get("tokens"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not args.run_id.isalnum():
        parser.error("Use a fresh alphanumeric name")
    sensitivity(args.env_file, args.run_id)
