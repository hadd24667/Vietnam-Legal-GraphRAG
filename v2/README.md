# V2 application

[Start the application](../README.md) · [Reproduce this milestone](MILESTONE.md) · [Research findings](../research/TRANSFER_RESULTS.md) · [Edition audit](../research/CORPUS.md)

## Operating the workspace

The tested runtime is Windows x64 with Python 3.10.20 and Node 22.23.1. Run from the repository root. Use a fresh environment with the [Windows wheel lock](requirements-win-py310.lock). It includes the [direct research dependencies](../research/requirements.txt) used for offline replay. Normal V2 service needs neither a Neo4j instance nor Docker.

- `python -m v2 --prepare` verifies the two official PDFs, compiles the named consolidation, downloads the pinned BGE-M3 snapshot and builds or validates the clause matrix. First installation needs network access, several GB of disk and time for CPU encoding. The corpus and vector paths are under ignored `data/runtime/research/`. An unexpected PDF hash stops preparation. A mismatched corpus or matrix stops the corresponding retrieval mode at startup. Restore the pinned data before serving again.
- In `frontend`, run `npm ci` and `npm run build:v2`. On PowerShell use `npm.cmd` if script execution is restricted. The build uses a fresh directory under `.cache` to isolate the export from development builds. A successful export updates the local `.cache/workspace.txt` pointer. Old exports can accumulate. Only the selected output directory is served. The API URL in the export is relative.
- `python -m v2` runs FastAPI and the exported workspace on [loopback](http://127.0.0.1:8102) with [API documentation](http://127.0.0.1:8102/docs). Restart after rebuilding. Use `--api-only` without an export or `--api-port` to change the shared port. Press Ctrl+C in a foreground session to stop it.
- Set `NINE_ROUTER_ENDPOINT`, `NINE_ROUTER_MODEL` and optionally `NINE_ROUTER_API_KEY` in the process environment, a local ignored `.env`, or a file passed via `--env-file`. Environment values take precedence. In a linked worktree with neither file specified nor local `.env`, the launcher reads just the three 9Router settings from the original checkout’s `.env`. An explicit file disables that lookup. The original file is never written. Ollama and Groq remain available through their existing adapters when configured.
- The provider menu includes **Tra cứu tại máy** for source-only use. Provider discovery checks for installed Ollama models, even when a hosted model is selected. A generated answer sends the current question, any resolved article number and selected passages to the chosen provider. A local gateway can forward requests upstream. No prior conversation transcript is sent. Use source-only mode for private queries.
- The workspace is a **single-user local service**. History is unencrypted in `data/runtime/v2/history.sqlite3`. Set `V2_HISTORY_DB` to a separate database path if needed. Anyone with access to this service can see its history. Do not expose it publicly. V2 does not migrate or modify the original chat database.

## Engineering decisions

The active path is [FastAPI](api.py) → [edition-bound retrieval](evidence.py) → [validated rendering](answers.py) → the existing Vietnamese React workspace. The baseline API remains untouched. The assistant stores a question and answer together in a transaction. If the thread changes between lookup and commit, the stale reply is rejected. A follow-up such as “Còn khoản 2?” can inherit one unambiguous article from the last answer in that thread and release. It cannot inherit an arbitrary narrative or a different edition.

**Evidence.** The only serving edition is the [official 135/VBHN-VPQH PDF](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf). Stable paths bind text to a release digest, offsets, page and hash. A matching whole offence name can resolve an article-number request directly. Explicit locations can return the complete article or an exact clause or point, including governing text and shared tails. Repeal notices, unavailable paths and requests for temporal applicability are handled separately. Quotes and exact location lookups bypass generation.

**Retrieval.** Open questions combine Vietnamese lexical matches and exact BGE-M3 cosine search with equal-weight fusion. A recognized title anchors a candidate while preserving alternatives. A shared lock protects the lazily loaded encoder and tokenizer. The first dense request is slower. Use `V2_SEARCH=bm25` for lexical service with the cached tokenizer. The much slower cross-encoder remains an offline control. The [packing experiment](../research/PACKING.md) exposed displacement from shortening lists. V2 keeps complete units and uses 1,024 evidence tokens, allowing 2,048 if mandatory units alone exceed the first cap. If they still do not fit, it asks for a narrower request. Deterministic quotations are outside that model budget. These settings differ from the primary 512-token study.

**References.** In settings or the optional `retrieval` field of `POST /api/chat`, choose a policy.

| Policy | Behaviour on ranked searches |
|---|---|
| `auto` | Use text by default. Activate links for explicit reference-seeking language. |
| `text` | Keep ordinary rank order after the common starting evidence. |
| `links` | Give priority to up to three explicit same-code clause targets from the first seed. Backfill from the same ranking. |

The link map is built in memory from the source. Both endpoints stay within one release. No graph service is needed. For explicit requests to follow references, missing recognized targets or uncovered target units trigger an insufficient-evidence response. A request for an exact extract alone still returns that extract. The legacy `max_chunks` request field is accepted for compatibility. Token and whole-unit rules govern selection. Streaming is unsupported.

**Answers.** A fixed Vietnamese prompt requests claims with numeric evidence IDs or abstention. The shared binder validates the output shape, source identity, ranges, parent clauses and inline markers. V2 additionally checks numeric tokens and explicit article mentions against the cited material. A requested excerpt uses source text even if the model paraphrases it. Visible markers are remapped to their passages and the PDF page. An unavailable provider or invalid output produces a labeled source fallback. A provider abstention is displayed as insufficient evidence. The service does not silently switch providers.

**Inspection.** Send `debug: true` to receive the retrieval arm, seeds, admitted promotions, selected paths and stage times. The history stores this compact trace without model payloads, credentials or prompts. The normal UI focuses on the answer and citations. To inspect the two policies use the same query, release, provider and model, changing only `retrieval`. The [frozen comparison](../research/TRANSFER.md) remains the reproducible study. Do not attribute its numerical results to this product configuration.

## Verification on 13 December 2026

- Prepared the existing cached PDF and vector artifacts, completed a clean npm install and built the production static export. The [application tests](test_app.py) passed with `python -B -m unittest v2.test_app -v`. They cover locators, clarification, limited reference expansion, provider failure, invalid citations, conflict handling, persisted turns and deletion. The 59 existing research checks also passed in the populated development environment.
- The live 9Router alias `cx/gpt-6.1-terra(medium)` returned structured answers to all three workspace examples. The Article 59 follow-up on references supplied and cited both 54/1 and 54/2. These were functional checks.
- With the server running on port 8102, `npm run smoke:v2` from `frontend` uses installed Chrome and the configured default 9Router provider. It makes a live generation request, checks citation text and the PDF destination, follows a clause reference in the same conversation, reloads history, switches to local linked excerpts, checks a 390-pixel viewport and deletes only its own new conversations. Use a dedicated test database if history already contains the example title. The walkthrough passed twice, including after restarting with the default launcher.
- For rollback, stop V2 and use the original checkout's matching backend, frontend, database and graph at `04c48f0`. The experimental snapshot before application integration is `a6a91a4`.

## Limits

The named consolidation does not establish which law applies today or on a particular date. The date and scope filters are heuristic. Ambiguous wording, references crossing paragraphs, relative references, long enumerations, conditionals and incomplete titles remain difficult. Number matching cannot establish that a qualifier, sanction or exception is correctly interpreted. The original transcription and question labels lack independent legal review. This integration added no benchmark or held-out evaluation. No claim of legal accuracy, production security or general graph superiority follows from the application tests. Live Groq and Ollama generation were not retested for V2.
