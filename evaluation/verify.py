"""Check raw hashes, complete panels and reproducibility of offline analyses."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .score import ROOT, digest, read, rows


def verify(run):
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
    if len(qa) != 32 or len({(x["arm"], x["id"]) for x in qa}) != 32:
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
