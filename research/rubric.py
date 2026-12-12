"""Evidence sufficiency and disposition checks. No inference about answer semantics."""

import json
from pathlib import Path

from .release import pin

FIXTURES = Path(__file__).parent / "fixtures"
DISPOSITIONS = {"answer", "repeal", "unavailable", "clarify", "out_of_scope"}


def load_cases(name):
    panel = json.loads((FIXTURES / (name + ".json")).read_text("utf-8"))
    if panel["release"] != pin(panel["edition"]):
        raise ValueError("Fixture release differs from pinned edition")
    cases = panel["cases"]
    if len({x["id"] for x in cases}) != len(cases):
        raise ValueError("Duplicate case")
    for case in cases:
        case["release"] = panel["release"]
        case["edition"] = panel["edition"]
        if case["disposition"] not in DISPOSITIONS:
            raise ValueError("Unknown disposition")
        if bool(case["issues"]) != (case["disposition"] in {"answer", "repeal"}):
            raise ValueError("Inconsistent evidence requirement for " + case["id"])
        for issue in case["issues"]:
            if (
                not issue["claim"]
                or not issue["any_of"]
                or any(not ids or len(ids) != len(set(ids)) for ids in issue["any_of"])
            ):
                raise ValueError("Empty or duplicated evidence in " + case["id"])
    return cases


def validate_cases(release, cases):
    for case in cases:
        if (release.edition, release.release) != (case["edition"], case["release"]):
            raise ValueError("Wrong edition")
        for issue in case["issues"]:
            for group in issue["any_of"]:
                for path in group:
                    row = release.spans[path]
                    if row["kind"] in ("attestation", "structure"):
                        raise ValueError("Non-article in support set")
                    if case["disposition"] == "answer" and row.get("repeal_marker"):
                        raise ValueError(
                            "Repeal marker cannot support an operative rule"
                        )
                    if not release.verify(release.citation(path)):
                        raise ValueError("Broken citation")


def score(case, release, citations, disposition):
    """Score the evidence actually supplied. Wrong versions invalidate the context."""
    if (release.edition, release.release) != (case["edition"], case["release"]):
        raise ValueError("Wrong release for evaluation")
    valid = [c for c in citations if release.verify(c)]
    paths = {c["id"].partition(":")[2] for c in valid}
    complete = [
        any(set(group) <= paths for group in issue["any_of"])
        for issue in case["issues"]
    ]
    invalid = len(citations) - len(valid)
    return {
        "id": case["id"],
        "family": case["family"],
        "issues_met": sum(complete),
        "issues_required": len(complete),
        "invalid_citations": invalid,
        "complete_evidence": (all(complete) and not invalid) if complete else None,
        "right_disposition": case["disposition"] == disposition,
    }
