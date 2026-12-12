# Vietnamese Legal GraphRAG experiment

**Application update.** The [V2 workspace](../v2/README.md) now uses this library. This report records the experimental snapshot at `a6a91a4`, before workspace integration. The original backend, graph and corpus remain available for replay.

**[Read the transfer study](TRANSFER_RESULTS.md)** · [Packing experiment](PACKING.md) · [Initial pilot](RESULTS.md) · [Live 9Router tests](LIVE.md) · [Source checks](CORPUS.md) · [Comparison design](PILOT.md)

The original application and tracked data at `04c48f0` supply the baseline. For the current application, see the [V2 milestone and dependency lock](../v2/MILESTONE.md). The central comparison is a strong text retriever versus the same retriever with explicit cross-provision links. See the [evaluation protocol](PROTOCOL.md) for the hypotheses, labeling rubric, decision rule and limitations. Results here describe development data.

## Decision · 13 December 2026

**Use text retrieval by default. Keep direct legal citations as an optional way to reorder evidence.** At the research checkpoint `a6a91a4`, changes were confined to `research/`. V2 later integrated the pipeline into the frontend while retaining the baseline backend, scripts, data and ontology. The reviewer-led sealed evaluation was removed from this run by request. All reported results are development observations. Nothing has been deployed or promoted as a legally validated answer system.

| Matched comparison at 512 tokens | Reranked text | Same ranking with direct links | What was counted |
|---|---:|---:|---|
| [Initial author pilot](RESULTS.md) | 23/26 | 26/26 | All required evidence on answerable cases |
| [Implicit dependencies and paired controls](TRANSFER_RESULTS.md#2-questions-that-may-need-another-provision) | 18/24 | 20/24 | All required evidence without explicit article numbers |
| [External development questions](TRANSFER_RESULTS.md#1-independent-questions-with-article-labels) | 128/156 | 128/156 | Presence of a matching article number |
| [Live 9Router subset](TRANSFER_RESULTS.md#3-live-9router-generation) | 12/16 | 14/16 | Every required span cited at least once |

The live subset is drawn from the 24 paired prompts. Do not pool the rows. On the twelve implicit dependency questions the change was 6 to 8 complete contexts. On the twelve paired controls it was 12 to 12. Both gains came from promoting existing candidates, and the family interval includes zero. The external data offers a test of locator transfer with few opportunities for one-hop expansion. It cannot settle multi-provision QA quality.

**Architecture.** Bind citations to one immutable release. Resolve exact locations and requests needing clarification before ranking. For open questions, compare Vietnamese BM25, BGE-M3, RRF and equal-weight fusion. Keep the multilingual cross-encoder as the strongest offline control on the external article metric. It added a median 11.5 seconds per question on the tested CPU. Equal-weight fusion is the practical dense alternative here. Neither needs a graph database. The optional one-hop rule can parse a source span on demand or read its saved targets. Both produced identical ordered contexts in all 1,500 matched selections. The [scope audit](CORPUS.md#direct-reference-audit) documents the parser's narrow coverage.

**Answer policy.** Render literal quotations from verified spans. The [live replay](LIVE.md#literal-excerpts) found full literal text in only 12 of 28 non-abstaining assignments requesting excerpts despite complete citation sets. The research interface shows numbered source passages. At the research checkpoint, free-form generation ran only in the controlled 9Router experiment. The integrated application also supports optional generation. The system does not determine which edition applies to a particular case. The [point fallback](PACKING.md) remains experimental because it sometimes displaced a necessary clause.

## Run or inspect the experiment

After [installing the dependencies and model](#reproduce-the-baseline), [building the two releases](CORPUS.md) and [building the indexes](PILOT.md#reproduction), use the following commands from the worktree root.

```sh
python -B -m research.query vbhn-135-2025 "Điểm đ khoản 2 Điều 174 ghi gì?"
python -B -m research.query vbhn-135-2025 "Điều 59 và hai khoản được dẫn chiếu" --channel weighted --arm links
python -B -m research.query vbhn-135-2025 --serve 8107 --dense
```

The server binds to loopback. Its endpoint is `POST /research/evidence`. The default channel is BM25 so lexical-only use needs no vector index. Request `weighted` with `--dense` enabled for the CPU hybrid. The service displays anchors and retained linked excerpts. Controlled model experiments use the full packed evidence including backfill. The unchanged application remains available in the original checkout.

- [Source checks and limitations](CORPUS.md) cover two reproducible editions, all 56 previously omitted passages, the two amendment alignments and the reference audit.
- [Transfer protocol and commands](TRANSFER.md#reproduce-the-study) explain how to obtain the public development file locally, rescore the receipts or reproduce inference. External consultation text and model answers stay outside Git.
- [Live generation and replay](LIVE.md) describe which commands make real requests through 9Router. The [response bridge](bridge.py) checks the existing backend schema and TypeScript client without connecting the product to a new provider.
- [Study boundaries](PROTOCOL.md) distinguish mechanical checks, author labels, public locator transfer and a future independent evaluation. No sealed dataset or production chat history was used.

## Verification

On 13 December 2026, all 59 research tests passed on the documented CPU environment with both sources, the tokenizer, Node 22.23.1 and the public development file available. Lint and formatting checks passed. A new loopback process answered six HTTP probes with 24 mapped citations, including weighted fusion with and without direct links. The CLI and HTTP adapter returned the same quotation and marker bindings for a point lookup. A subsequent follow-up without previous context asked for clarification. The temporary server and baseline database were closed.

A second [offline replay](results/transfer/replay.json) matched 1,500 selection rows and their detailed packing traces, plus 1,800 exploratory fallback rows, byte for byte. Both panels' scores regenerated exactly. These repeats reuse the frozen initial ranking and do not imply reproducible generation. The separate earlier A0 database replays matched on all 30 contexts. Live model outputs may vary even at temperature zero.

```sh
python -B -m unittest discover -s research/tests -v
python -B -m research.coverage --audit
```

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

These spot checks compare emitted claims to the repository snapshot. No accuracy score has been assigned to the other responses. Those 30 questions alone cannot select a retrieval method. See the [controlled follow-up](TRANSFER_RESULTS.md) for the recommendation.
