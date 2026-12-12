"""One searchable document per clause or unnumbered rule, with its visible context."""

import argparse
import json
import os
import time

import numpy as np

from .baseline import REVISION
from .release import Release
from .sources import REPO, ROOT, VN, digest, normalize

MODEL = "BAAI/bge-m3"
LIMIT = 2048


def documents(r):
    docs = {}
    for key, row in r.spans.items():
        kind = row["kind"]
        if kind not in ("clause", "body", "point", "tail") or row.get("repeal_marker"):
            continue
        unit = key.rsplit("/", 1)[0] if kind == "point" else key.split("#")[0]
        article = unit.split("/")[0]
        if unit not in docs:
            docs[unit] = [article + "#heading"]
            if r.spans.get(article, {}).get("kind") == "lead":
                docs[unit].append(article)
        docs[unit].append(key)
    return docs


def passage(r, paths):
    return "\n".join(r.citation(p)["text"] for p in paths)


def texts_and_pin(r, docs):
    texts = [passage(r, paths) for paths in docs.values()]
    fingerprint = digest(
        json.dumps(list(zip(docs, texts)), ensure_ascii=False).encode()
    )
    return texts, {
        "revision": REVISION,
        "release": r.release,
        "inputs": fingerprint,
        "max_tokens": LIMIT,
        "documents": len(texts),
        "model": MODEL,
    }


def local_model():
    from huggingface_hub import snapshot_download

    return snapshot_download(MODEL, revision=REVISION, local_files_only=True)


def tokenizer():
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(local_model(), local_files_only=True)


class Encoder:
    def __init__(self):
        import torch
        from sentence_transformers import SentenceTransformer

        torch.set_num_threads(6)
        self.model = SentenceTransformer(local_model(), device="cpu")
        self.model.max_seq_length = LIMIT

    def encode(self, texts, batch_size=8):
        texts = [normalize(t) for t in texts]
        lengths = [
            len(x) for x in self.model.tokenizer(texts, verbose=False)["input_ids"]
        ]
        if not lengths or max(lengths) > LIMIT:
            raise ValueError("Empty input or encoder would truncate the text")
        return self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            batch_size=batch_size,
            show_progress_bar=False,
        ).astype("float32")


def directory(info):
    return ROOT / "vectors" / info["release"] / info["inputs"] / REVISION


def load_vectors(info):
    target = directory(info)
    record = json.loads((target / "manifest.json").read_text("utf-8"))
    file = target / "vectors.npy"
    if record["input"] != info or record["sha256"] != digest(file.read_bytes()):
        raise ValueError("Unexpected embedding index")
    matrix = np.load(file, allow_pickle=False)
    if matrix.shape != (info["documents"], 1024) or not np.allclose(
        np.linalg.norm(matrix, axis=1), 1, atol=1e-5
    ):
        raise ValueError("Invalid vector count, dimension or normalization")
    return matrix


def build(edition):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    started = time.perf_counter()
    r = Release(edition)
    texts, info = texts_and_pin(r, documents(r))
    target = directory(info)
    target.mkdir(exist_ok=True, parents=True)
    if (target / "manifest.json").exists():
        load_vectors(info)
        print("Validated", target)
        return
    model = Encoder()
    lengths = [
        len(t)
        for t in model.model.tokenizer([normalize(t) for t in texts], verbose=False)[
            "input_ids"
        ]
    ]
    if max(lengths) > LIMIT:
        raise ValueError("Oversized source unit")
    # Length buckets bound padding on the CPU. Restore the original stable order.
    order = sorted(range(len(texts)), key=lengths.__getitem__, reverse=True)
    matrix = np.empty((len(texts), 1024), dtype="float32")
    print(edition, len(texts), "max", max(lengths), flush=True)
    for begin in range(0, len(order), 64):
        group = order[begin : begin + 64]
        batch_size = 2 if lengths[group[0]] > 512 else 8
        matrix[group] = model.encode([texts[i] for i in group], batch_size=batch_size)
        print(
            edition,
            begin + len(group),
            round(time.perf_counter() - started, 1),
            flush=True,
        )
    file = target / "vectors.npy"
    np.save(file, matrix, allow_pickle=False)
    info = {
        "input": info,
        "max_observed": max(lengths),
        "device": "cpu",
        "threads": 6,
        "seconds": round(time.perf_counter() - started, 3),
        "sha256": digest(file.read_bytes()),
    }
    (target / "manifest.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf-8"
    )
    load_vectors(info["input"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", choices=[VN, REPO])
    build(parser.parse_args().edition)
