"""Check raw hashes, complete panels and reproducibility of offline analyses."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .score import BENCH, ROOT, digest, read, rows


def verify_foundation(run):
    # Anchor the published run even if an archived manifest entry is removed.
    pins = {
        BENCH: "64a898d9b8e5f9efcfb3f433bf7dded8ae20c99a0967a261e04e5fdce520b9c8",
        ROOT / "PROTOCOL.md": "50b143e24f0f7fc5de57e940a5d80aa16c54fe662739d16dc30b2cde029986f5",
        ROOT / "protocol.json": "868ea11066f5466d2fead4d04eea4416dfada75421983400fd588018b30a77eb",
        run / "manifest.json": "cc42248c207ea540b541fa3f6f1d2ddd196411aa498a07276d2b2568cf6feb15",
    }
    for path, expected in pins.items():
        if digest(path) != expected:
            raise ValueError(f"Evaluation v1.0 fingerprint mismatch for {path.name}")


def verify(run):
    verify_foundation(run)
    for name, value in read(run / "manifest.json").items():
        if digest(run / name) != value:
            raise ValueError("Digest mismatch for " + name)
    for stage in ("qa", "ir"):
        meta = read(run / stage / "metadata.json")
        for name, value in meta["files"].items():
            path = ROOT / "bench" / name if name.endswith(".jsonl") else ROOT / name
            if digest(path) != value:
                raise ValueError("Adapter or input drift in " + name)
    qa = rows(run / "qa/answers.jsonl")
    expected = {(arm, q["id"]) for q in read(BENCH)["cases"] if q["panel"] == "audit"
                for arm in ("v1", "v21")}
    if len(qa) != len(expected) or {(x["arm"], x["id"]) for x in qa} != expected:
        raise ValueError("Incomplete audit")
    for row in rows(run / "ir/retrieval.jsonl"):
        if "_" in row["arm"] and row["arm"].split("_")[-1].isdigit():
            if row["packed"] > int(row["arm"].split("_")[-1]):
                raise ValueError("Budget violation")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "qa").mkdir()
        (root / "ir").mkdir()
        for name in ["qa/answers.jsonl", "qa/review.json", "ir/catalog.json"]:
            shutil.copyfile(run / name, root / name)
        for cmd in [["score", root / "scores", run / "ir"], ["audit", root / "qa"], ["diagnose", root]]:
            subprocess.run([sys.executable, "-B", "-m", "evaluation." + cmd[0], *cmd[1:]],
                           check=True, stdout=subprocess.DEVNULL)
        for name in ["scores/summary.json", "scores/cases.jsonl", "scores/inputs.json",
                     "qa/audit.json", "scores/diagnosis.json"]:
            if digest(root / name) != digest(run / name):
                raise ValueError("Replay mismatch for " + name)
    print("Verified manifest, budgets, pair coverage and regenerated scores.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
