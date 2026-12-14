# V2 application

[Start the application](../README.md) · [Reproduce the frozen V2 experiment](MILESTONE.md) · [Research findings](../research/TRANSFER_RESULTS.md) · [Edition audit](../research/CORPUS.md)

## Operating the workspace

The tested runtime is Windows x64 with Python 3.10.20 and Node 22.23.1. Run from the repository root. Use a fresh environment with the [Windows wheel lock](requirements-win-py310.lock). It includes the [direct research dependencies](../research/requirements.txt) used for offline replay. Normal V2 service needs neither a Neo4j instance nor Docker.

- `python -m v2 --prepare` verifies the two official PDFs, compiles the named consolidation, downloads the pinned BGE-M3 snapshot and builds or validates the clause matrix. First installation needs network access, several GB of disk and time for CPU encoding. The corpus and vector paths are under ignored `data/runtime/research/`. An unexpected PDF hash stops preparation. A mismatched corpus or matrix stops the corresponding retrieval mode at startup. Restore the pinned data before serving again.
- In `frontend`, run `npm ci` and `npm run build:v2`. On PowerShell use `npm.cmd` if script execution is restricted. The build uses a fresh directory under `.cache` to isolate the export from development builds. A successful export updates the local `.cache/workspace.txt` pointer. Old exports can accumulate. Only the selected output directory is served. The API URL in the export is relative.
- `python -m v2` runs FastAPI and the exported workspace on [loopback](http://127.0.0.1:8102) with [API documentation](http://127.0.0.1:8102/docs). Restart after rebuilding. Use `--api-only` without an export or `--api-port` to change the shared port. Press Ctrl+C in a foreground session to stop it.
- Set `NINE_ROUTER_ENDPOINT`, `NINE_ROUTER_MODEL` and optionally `NINE_ROUTER_API_KEY` in the process environment, a local ignored `.env`, or a file passed via `--env-file`. Environment values take precedence. In a linked worktree with neither file specified nor local `.env`, the launcher reads just the three 9Router settings from the original checkout’s `.env`. An explicit file disables that lookup. The original file is never written. Ollama and Groq remain available through their existing adapters when configured.
- The provider menu includes **Tra cứu tại máy** for source-only use. Provider discovery checks for installed Ollama models, even when a hosted model is selected. A generated answer sends the current question, any resolved article number and selected passages to the chosen provider. A local gateway can forward requests upstream. No prior conversation transcript is sent. Use source-only mode for private queries.
- The workspace is a **single-user local service**. History is unencrypted in `data/runtime/v2/history.sqlite3`. Set `V2_HISTORY_DB` to a separate database path if needed. Anyone with access to this service can see its history. Do not expose it publicly. V2 does not migrate or modify the original chat database.

## What runs on main

1. [The Vietnamese workspace](../frontend/src/app/page.tsx) serves a searchable codebook and a question composer. [The reference inspector](../frontend/src/components/chat/ReferenceAtlas.tsx) explores indexed links independently of the answer. Its optional second visual step does not imply two-hop retrieval.
2. [FastAPI](api.py) validates the request, selects a configured provider and recovers a previous article only when it is unambiguous and from the same release.
3. [Evidence selection](evidence.py) routes exact requests, checks scope and chooses complete source units for ranked requests. The application imports the frozen ranking primitives from [research/search.py](../research/search.py).
4. [Provider dispatch](answers.py) and [claim composition](composition.py) use the shared [citation binder](../research/bridge.py). The V2 service owns section labels, tables, excerpts and marker numbering. The [answer panel](../frontend/src/components/chat/AnswerPanel.tsx) renders Markdown with inline source buttons and a grouped index below the text.
5. A successful turn is saved in one SQLite transaction. Reopening history restores the saved answer and its original citation map without calling a model.

## Engineering decisions

If the thread changes between lookup and commit, the stale reply is rejected. A follow-up such as “Còn khoản 2?” can inherit one unambiguous article from the last answer in that thread and release. It cannot inherit an arbitrary narrative or a different edition.

**Evidence.** The only serving edition is the [official 135/VBHN-VPQH PDF](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf). Stable paths bind text to a release digest, offsets, page and hash. A matching whole offence name can resolve an article-number request directly. Explicit locations can return the complete article or an exact clause or point, including governing text and shared tails. Repeal notices, unavailable paths and requests for temporal applicability are handled separately. Quotes and exact location lookups bypass generation.

**Retrieval.** Open questions combine Vietnamese lexical matches and exact BGE-M3 cosine search with equal-weight fusion. The shared lock protects the lazily loaded encoder and tokenizer. The first dense request is slower. Use `V2_SEARCH=bm25` for lexical service with the cached tokenizer. The cross-encoder remains an offline control.

For explicitly named articles and recognized offence titles, the product keeps relevant whole units from the requested subjects. For broad comparisons and explanations it also prioritizes their opening provisions, unless the question focuses on supplementary penalties or aggravating or mitigating factors. It interleaves the remaining clauses across named articles. Explicit clause or point requests retain the governing text and shared tails. Unscoped questions still use global ranking. The evidence budget starts at 1,024 tokenizer units, grows to 2,048 for broader named questions or large mandatory or linked evidence, and is 3,072 for comparisons. If mandatory units cannot fit, narrow the question. Exact lookups bypass that budget.

**References.** In settings or the optional `retrieval` field of `POST /api/chat`, choose a policy.

| Policy | Behaviour on ranked searches |
|---|---|
| `auto` | Prioritize direct targets for reference requests and for explanatory or comparative questions when the starting material contains a recognized link. |
| `text` | Use text selection only, without promoting linked targets. |
| `links` | Prioritize direct same-code clause targets from starting units before optional context. |

The link map is built in memory from the source. It covers recognized explicit references within one release. For explicit link requests with traversal enabled, missing or unresolved targets and uncovered target units trigger an insufficient-evidence response. Expansion is one hop. The legacy `max_chunks` field is accepted for compatibility. Streaming is unsupported.

**Answers.** The app distinguishes an exact lookup such as `Điều 173` from an explanation such as `Điều 173 quy định gì?`. Vietnamese intent cues select a direct, explanatory, comparison or reference guide. The browser leaves the output budget to the server. The default ceilings are 1,024, 2,304, 3,072 and 2,304 generation tokens respectively. Explicit API limits between 100 and 4,096 take precedence. These are ceilings only. Detection is heuristic and context from earlier turns is limited to unambiguous location follow-ups.

The model returns JSON claims with source indexes and optional section labels from a fixed vocabulary. The product strips the labels for the existing research binder, which verifies source identity, citation range, parent clauses and marker ownership. Checks then cover substantive passages, numbers, common units, explicit locators, quoted phrases and coverage of requested comparison subjects and required references. Only validated claims receive server-generated headings, emphasis, inline markers, lists or comparison tables. Mixed explanation and excerpt requests append the original cited passages in source order. The source index appears below the text. Saved responses retain their original wording and citation maps.

Validation cannot establish semantic entailment or ensure all applicable conditions were retrieved. Review the cited passages and original PDF. Local mode intentionally returns source excerpts. Provider errors and rejected output have labeled fallback excerpts, while an explicit model abstention produces an insufficient-evidence response. No automatic provider switch occurs.

**Inspection.** Send `debug: true` to receive the response intent, retrieval arm, seeds, admitted promotions, selected paths and stage times. The history stores this compact trace without model payloads, credentials or prompts. The normal UI focuses on the answer and citations. To inspect the two policies use the same query, release, provider and model, changing only `retrieval`. The [frozen comparison](../research/TRANSFER.md) remains the reproducible study. Do not attribute its numerical results to this product configuration.

## Release verification on 14 December 2026

The application tree from `50511e7` passed 10 V2 tests, a clean npm install and the static build. Preparation revalidated cached PDFs and the existing vector matrix. All 59 research tests ran in the populated research environment, including rescoring from the hash-checked public development input. These checks verify the existing results without adding a benchmark.

Chrome ran the application smoke test in source-only and live 9Router modes against a dedicated history database. Additional live comparison, linked explanation and mixed quotation requests returned bound citations and retained their citation maps in history. These checks concern application behavior. They do not measure legal accuracy.

## Verification on 13 December 2026

- Prepared the existing cached PDF and vector artifacts, completed a clean npm install and built the production static export. The [application tests](test_app.py) passed with `python -B -m unittest v2.test_app -v`. They cover locators, clarification, limited reference expansion, provider failure, invalid citations, conflict handling, persisted turns and deletion. The 59 research checks also passed in the populated development environment.
- The live 9Router alias `cx/gpt-6.1-terra(medium)` returned structured answers to all three workspace examples. The Article 59 follow-up on references supplied and cited both 54/1 and 54/2. These were functional checks.
- With the server running on port 8102, `npm run smoke:v2` from `frontend` uses installed Chrome and the configured default 9Router provider. It makes a live generation request, checks citation text and the PDF destination, follows a clause reference in the same conversation, reloads history, switches to local linked excerpts, checks a 390-pixel viewport and deletes only its own new conversations. Use a dedicated test database if history already contains the example title. The walkthrough passed twice, including after restarting with the default launcher.
- For rollback, stop V2 and use the matching code at tag `v1-baseline` (commit `04c48f0`) with a separate V1 database and graph. The experimental snapshot before application integration is `a6a91a4`.

## Limits

The named consolidation does not establish which law applies today or on a particular date. The date and scope filters are heuristic. Ambiguous wording, references crossing paragraphs, relative references, long enumerations, conditionals and incomplete titles remain difficult. Number matching cannot establish that a qualifier, sanction or exception is correctly interpreted. The original transcription and question labels lack independent legal review. This integration added no benchmark or held-out evaluation. No claim of legal accuracy, production security or general graph superiority follows from the application tests. Live Groq and Ollama generation were not retested for V2.
