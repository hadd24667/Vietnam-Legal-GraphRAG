# V2 experimental milestone · 13 December 2026

> **Archived configuration.** This record describes tag [`v2-research-frozen`](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/v2-research-frozen) at `be7ea81`. For the current workspace, see the [main setup](../README.md) and [current answer pipeline](README.md#what-runs-on-main).

This snapshot freezes the application and the evidence behind its design. Use a full Git clone and record the output of `git rev-parse HEAD` when citing it. To return to this exact tree later, use `git switch --detach <recorded-commit>` in a clean clone. The branch name can move.

| Checkpoint | What to use it for |
|---|---|
| [04c48f0](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/04c48f055037ed3b5c3c93f8ba0fc94c4c183f19) | Matching original UI, backend and offline data. The V2 checkout retains the same `backend/`, `scripts/`, `data/` and `ontology.yaml` for the baseline runner. |
| [a6a91a4](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/a6a91a4b03016503ec802cb9b64d6c904aa7e6f6) | Research code and reports before application integration. |
| [edb41b3](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/edb41b339920a170e0560f9da385b5dc07509c34) | V2 implementation. The freeze adds packaging, checkout hygiene and documentation. |

## Recreate the application

Clone the tag in a separate directory, then follow the environment and build steps in the [frozen README](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/blob/be7ea814c741f45db3ba7e50c3cf0614704ca678/README.md). Skip its clone and directory change commands. Use the files from the checked-out tag for all comparisons.

```powershell
git clone --branch v2-research-frozen https://github.com/hadd24667/Vietnam-Legal-GraphRAG.git blhs-frozen
Set-Location blhs-frozen
git rev-parse HEAD
```

For the original system, clone `v1-baseline` into a different directory and follow its own instructions. Both tags identify source snapshots. Runtime databases, downloaded models and raw provider responses are separate.

The [wheel lock](requirements-win-py310.lock) covers 52 distributions including setuptools on CPython 3.10.20, Windows x64. The [direct pins](../research/requirements.txt) match the study environment. Transitive pins capture the clean installation at freeze time. They cannot reconstruct every package present on the original development machine. Use [npm ci](../frontend/README.md) with the committed [npm lock](../frontend/package-lock.json).

The first preparation uses the two [SHA-256 pinned PDFs](../research/sources.py) and BGE-M3 revision `5617a9f61b028005a4858fdac845db406aefb181`. The model cache follows Hugging Face settings. The source cache, compiled spans and local matrix live under `data/runtime/research/`. Keep a private copy of these inputs if future upstream availability is a concern. The [corpus manifest](../research/results/corpora/vbhn-135-2025.json) is the expected release. On a default launch, [health](http://127.0.0.1:8102/api/health) should return the following fields.

```json
{
  "version": "2.0.0",
  "status": "ok",
  "edition": "vbhn-135-2025",
  "release": "8ae66ea9bff9235329e07296e3dff5ac7c4eda4e2637732ffc22be83b0cdf404",
  "channel": "weighted"
}
```

The server runs on loopback with local history. The [frozen operating guide](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/blob/be7ea814c741f45db3ba7e50c3cf0614704ca678/v2/README.md) covers provider configuration, linked-worktree settings, privacy and source-only use. V2 resolves explicit locations first. Open queries use BM25 and BGE-M3 with optional one-hop reference priority. A 1,024-token evidence budget may expand to 2,048 for mandatory text. The cross-encoder is an offline study control. The former graph service is unnecessary for V2.

## Inspect the evidence without rerunning inference

The following checks use Git objects and require no model or external services. The first two commands should exit with code zero and print nothing. The final command should print `7fbc0f12397db19e82483a3c5b9ce471e7db788c` for results and `682687c75f770b31c18c40d5b1fb0cde2d12d681` for fixtures.

```powershell
git diff --exit-code 04c48f0 HEAD -- backend scripts data ontology.yaml
git diff --exit-code a6a91a4 HEAD -- research/results research/fixtures
git rev-parse HEAD:research/results HEAD:research/fixtures
```

All 42 [result files](../research/results/) and four [fixtures](../research/fixtures/) are retained. These include the baseline, release manifests, per-case rankings, selections, packing results, citation diagnostics and replay receipts. LF checkout rules keep V2 and research files consistent across platforms. The [replay receipt](../research/results/transfer/replay.json) records 1,500 repeated selections and 1,800 exploratory packing rows from frozen rankings. Detailed intermediate event logs, raw provider payloads and original external questions are outside Git.

The [study](../research/README.md) compared reranked text with the same ranking plus direct links at 512 tokens. Full evidence coverage went from 23/26 to 26/26 on the initial answerable pilot and from 18/24 to 20/24 on the dependency and control panel. Both latter gains came from reordering candidates already in the top 20. The external article hit count stayed at 128/156 on the **repository edition**. A nested 16-question generation sample went from 12 to 14 complete cited sets. These endpoints differ and the panels overlap. The [transfer report](../research/TRANSFER_RESULTS.md) explains uncertainty and the 55 distinct calls across 64 assignments. These counts do not measure V2 application accuracy.

## Verify the checkout

After preparation, run the following in the repository root. The second command downloads the pinned public development file if missing. It enables the optional external receipt checks and does not call a model provider.

```powershell
.\.venv\Scripts\python.exe -B -m unittest v2.test_app
.\.venv\Scripts\python.exe -B -c "from research.consultations import load; load(fetch=True)"
.\.venv\Scripts\python.exe -B -m unittest discover -s research/tests
```

At freeze time, a clean export of the staged sources passed 5 application and 59 research tests with no skips. A fresh virtual environment passed `pip check`. A separate hash-checked resolver run ignored installed packages. Preparation rebuilt the corpus from cached official PDFs and validated the cached matrix using the pinned model cache. A clean npm install and static build succeeded. A temporary instance served the workspace and returned the expected health record. The verification reused cached external inputs and did not redownload model weights, recompute embeddings, run new benchmarks or call a generation provider. [Earlier live checks](README.md#verification-on-13-december-2026) are recorded separately.

## Boundaries

- The study used development data. There was no sealed evaluation or independent legal adjudication. The parser covers a subset of references. Correct citation IDs do not prove that a generated claim follows from the cited text. Applicability to a date or situation remains unassessed.
- Machine precision, upstream file availability, model serving and timing can vary. The manifest pins source bytes. A local matrix checksum verifies that saved matrix, without guaranteeing identical inference on different hardware.
- The baseline includes historical paths, example Neo4j credentials and a serialized Python index. Use trusted Git objects and isolated baseline infrastructure. Keep real credentials, history, raw questions, caches and local exports out of version control. The old Next.js cache and editor settings remain available in baseline history.
