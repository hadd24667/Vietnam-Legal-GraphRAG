# Vietnamese Legal GraphRAG experiment

**[Read the transfer study](TRANSFER_RESULTS.md)** · [Packing experiment](PACKING.md) · [Initial pilot](RESULTS.md) · [Live 9Router tests](LIVE.md) · [Source checks](CORPUS.md) · [Comparison design](PILOT.md)

This is the isolated research branch. The unchanged application and its tracked data at `04c48f0` supply the baseline. The central comparison is a strong text retriever versus the same retriever with explicit cross-provision links. See the [evaluation protocol](PROTOCOL.md) for the hypotheses, labeling rubric, decision rule and limitations. Results here describe development data.

## Source releases and fixtures

The [corpus audit](CORPUS.md) documents the two rebuild commands, coverage, source exceptions, amendment cross-checks and 39 development fixtures. Neither release establishes legal applicability.

## Controlled development runs

The [pilot design and commands](PILOT.md) cover retrieval, reference traversal, the unrelated control, and the extractive CLI and HTTP interface.

## Reproduce the baseline

Use a trusted checkout at the repository root. The original retriever loads a pickled BM25 index. The direct package versions in [requirements.txt](requirements.txt) describe the tested Python 3.10.20 CPU environment. The runner checks the original Git paths, uses local model files and rejects a different cached revision. Use an isolated dependency environment.

```sh
python -m pip install -r research/requirements.txt
docker pull neo4j@sha256:0b5d3ab6ec1b866890dbfb53bf4fe1cf039f9e03c96165599a403005b7e7bcc3
python -c "from huggingface_hub import snapshot_download as get; from research.baseline import REVISION; get('BAAI/bge-m3', revision=REVISION)"
python -B -m research.baseline replay01
python -B -m research.receipt replay01 data/runtime/research/receipt01
```

The original service requests BGE-M3 by name. Its local Hugging Face `main` cache reference must resolve to the pinned commit. With a fresh cache, download the default snapshot too if it resolves to that revision. Use a dedicated cache if the upstream reference changes. The runner fails on a mismatch. Docker must be running locally. Each replay starts and removes a unique loopback-only Neo4j instance with no bind mounts. The program does not connect to the application database or use private chat history.

To repeat the local answer probe, serve the exact [recorded model digest](results/baseline/manifest.json) through Ollama at `127.0.0.1:11434`. Then run the following commands with fresh names.

```sh
python -B -m research.baseline answers01 --answers
python -B -m research.receipt answers01 data/runtime/research/answers-receipt01 --compare replay01
python -B -m unittest research.tests.test_baseline -v
```

Generated outputs, prompts, import reports, full contexts and timings stay under ignored `data/runtime/research/<run_id>`. The portable [baseline receipt](results/baseline/manifest.json) includes Git input identifiers, model and environment versions, counts and summaries. [Rankings](results/baseline/rankings.jsonl) and [answer diagnostics](results/baseline/answer-diagnostics.jsonl) expose per-case evidence without publishing generated legal claims. Use the original [questions](../data/eval/retrieval_questions.jsonl) for queries and labels.

## Baseline observations · 13 December 2026

The service replay imported 9,195 original nodes and 16,074 relations. It added 9,137 chunks and validated 9,137 REPRESENTS and 17,938 MENTIONS links. No chunk lacked a represented node. The replay uses 20 candidates per text channel, the service's five fused seeds, one graph hop and up to four selected passages. The 50/50 fusion control calls the repository evaluation helper.

| Legacy chunk criterion | Any hit out of 30 | Mean labeled-ID recall | MRR |
|---|---:|---:|---:|
| BM25, first five | 11 | .194 | .262 |
| BGE-M3, first five | 26 | .382 | .678 |
| Weighted fusion, first five | 26 | .367 | .512 |
| Service RRF, first five | 24 | .332 | .466 |
| First four RRF seeds | 20 | .249 | .439 |
| Selected graph context, up to four | 21 | .514 | .550 |

A second import in another fresh container reproduced the rankings and organized contexts for 30/30 cases. Context hashes omit the machine-specific source filename. Generation ran once.

The selected context gained Q009, Q014, Q020 and Q023 and lost Q003, Q008 and Q013 versus the four-seed prefix. Graph grounding, expansion, focus selection and packing changed together. Two fewer passages than the maximum of 120 were selected across all cases. No token matching was imposed on A0. The result cannot isolate traversal. The 30 prompts cover 11 articles, with 25 targeting seven property offenses. Deduplicating citation labels within question reduces 99 chunk assignments to 47. A repeated or incomplete citation can still count as a hit.

For the separate answer probe, the unmodified chat service used local Qwen2.5 3B, nonstreaming, temperature 0 and at most 512 generated tokens. All 30 calls stopped normally. The citation order matched the first replay on every case. Five responses had no bracketed numeric marker. No numeric marker fell outside the citation list. These are syntax diagnostics. The provider reported 58,949 prompt tokens and 5,158 output tokens. Median total time was 18.106 s and nearest-rank p95 was 27.156 s. The CPU retriever took 0.223 s at median. Generation dominated. This single local timing series includes the first generation, concurrent source inspection and provider-managed caches. It cannot establish production latency or parity with a hosted model.

### Observed failures against the frozen questions

| Case | Expected by the existing question and source | Selected context and observed answer |
|---|---|---|
| Q003 | 173/3/a with 173/3 | The selected context emphasized 173/4 and the answer assigned the interval to clause 4. |
| Q013 | 168/4/c with 168/4 | The first seed was in 168. Every selected ID came from 171. The answer cited 171/4/c. |
| Q030 | 59, with 54/1 and 54/2 for the referenced conditions | The only indexed chunk for 59 was its heading. The selected context and answer relied on 62. |

These spot checks compare emitted claims to the repository snapshot. No accuracy score has been assigned to the other responses. The data do not support choosing graph or text retrieval yet.
