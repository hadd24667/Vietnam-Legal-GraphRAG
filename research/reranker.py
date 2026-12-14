"""Optional pinned local cross-encoder. Only --fetch contacts the model host."""

import argparse
import hashlib

from .sources import ROOT, normalize

NAME = "BAAI/bge-reranker-v2-m3"
REV = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
FOLDER = ROOT / "models" / REV
HASHES = {
    "config.json": "13dcd6c31d9fec9d1d8e158702072f62d7fa7d312a64b9fe057bec9a08cfe41a",
    "special_tokens_map.json": "8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835",
    "tokenizer_config.json": "7e4c1cc848840aeccdd763458c18dd525eb0f795c992e00ebe9c28554e7db2d4",
    "tokenizer.json": "69564b696052886ed0ac63fa393e928384e0f8caada38c1f4864a9bfbf379c15",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
    "model.safetensors": "d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286",
}


def checksum(path):
    sha = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(4 * 1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def verify(download=False):
    for name, expected in HASHES.items():
        path = FOLDER / name
        if download and not path.exists():
            import requests

            path.parent.mkdir(exist_ok=True, parents=True)
            temp = path.with_suffix(".partial")
            with requests.get(
                f"https://huggingface.co/{NAME}/resolve/{REV}/{name}?download=true",
                stream=True,
                timeout=(12, 75),
            ) as response:
                response.raise_for_status()
                with temp.open("wb") as out:
                    for n, block in enumerate(
                        response.iter_content(4 * 1024 * 1024), 1
                    ):
                        out.write(block)
                        if n % 50 == 0:
                            print(name, out.tell(), flush=True)
            if checksum(temp) != expected:
                raise ValueError(f"Wrong digest for {name}")
            temp.replace(path)
        if not path.exists() or checksum(path) != expected:
            raise ValueError(
                "Missing or changed local model. Use python -m research.reranker --fetch"
            )
    return FOLDER


class Reranker:
    def __init__(self, threads=4):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        folder = verify()
        torch.set_num_threads(threads)
        self.tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            folder, local_files_only=True, use_safetensors=True
        ).eval()

    def score(self, query, texts):
        import torch

        tokens = self.tokenizer(
            [normalize(query)] * len(texts),
            [normalize(t) for t in texts],
            truncation=False,
            verbose=False,
        )["input_ids"]
        if max(map(len, tokens)) > 2048:
            raise ValueError("Reranker would truncate a passage")
        indices = sorted(range(len(tokens)), key=lambda i: len(tokens[i]))
        scores = [None] * len(tokens)
        with torch.inference_mode():
            for start in range(0, len(indices), 4):
                group = indices[start : start + 4]
                batch = self.tokenizer.pad(
                    {"input_ids": [tokens[i] for i in group]},
                    padding=True,
                    return_tensors="pt",
                )
                logits = self.model(**batch).logits.view(-1).tolist()
                for i, v in zip(group, logits):
                    scores[i] = v
        return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    print(verify(parser.parse_args().fetch))
