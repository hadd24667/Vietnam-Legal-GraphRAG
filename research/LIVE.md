# Reproducing the local 9Router experiment

This procedure makes live LLM calls. It is separate from the offline tests. The model sees only a frozen public Vietnamese question, instructions and the selected statute excerpts. This implementation never reads application chat history. The local gateway may route requests to an upstream provider.

## Prerequisites

- Install the [research requirements](requirements.txt) and rebuild the [two source releases](CORPUS.md). The cross-encoder evidence is already recorded. Reproducing generation from the recorded inputs does not require rerunning the embedding jobs.
- Configure the existing loopback 9Router gateway through the environment variables `NINE_ROUTER_ENDPOINT`, `NINE_ROUTER_MODEL` and, if required, `NINE_ROUTER_API_KEY`. An existing local file can be specified by appending `--env-file` and its path to a command. Keep credentials outside the branch. The runner reads those three settings, passes them to the existing adapter and excludes endpoint and credentials from receipts.
- Use fresh local names. The runner checks that the input release and per-case evidence file match the portable receipt. It will not overwrite earlier results.

## Controlled prompts

```sh
python -B -m research.router pilot research/results/evidence/pilot vn-live
python -B -m research.router legacy research/results/evidence/legacy snapshot-live
python -B -m research.router repeat research/results/evidence/legacy repeat-live
python -B -m research.sensitivity expandedlive
```

The first two commands use the matched 512-token, cross-encoder contexts and public fixture sets. They interleave the text, linked and minimal sources. Byte-identical prompts within a run share one completion, recorded by `reused_from`. The third command deliberately sends four fresh requests to investigate Q030 variation. The last is a separate post-hoc Q003 probe, using the same prompt contract with extra reference conditions.

The prompt requests JSON with either an insufficient-evidence decision or a list of Vietnamese claims with numeric citations. The parser rejects malformed structures and invalid markers. A set-level pass requires the cited spans to cover at least one complete support set for each issue. It does not establish per-claim entailment. The code rejects missing evidence when **scoring**. A mechanically valid output may still contain an error and must not be served as reviewed legal advice.

## Paired follow-up

The [dependency study](TRANSFER_RESULTS.md#3-live-9router-generation) uses 16 additional authored prompts and four conditions. It reuses the same system prompt and provider adapter. To replay the live calls directly from the portable selections, rebuild the named consolidation and use a fresh local name.

```sh
python -B -m research.router dependencies research/results/transfer/dependencies paired-live
```

The local run `deps01` produced 64 assignments from 55 distinct prompts. See [the study instructions](TRANSFER.md#reproduce-the-study) for the combined worksheet. The local `review02` packet contains 74 unique prompt records across the controlled pilot, legacy and dependency runs. It excludes repeats, the original product and the exploratory ambiguity probe. Response texts and the shuffle key stay local.

## Answer and interface audit · 13 December 2026

[This replay](results/router/dependencies/mapping.json) checks all 64 assignments recorded locally under `deps01`. It validates the saved prompt and answer against the original hashes. It then parses the structured reply without access to the annotations and compacts the cited IDs in order of first use. Each numeric marker maps to exactly one source span. The [bridge](bridge.py) validates the payload against the unchanged [Python response model](../backend/app/schemas.py) and exercises the real [TypeScript client](../frontend/src/services/api.ts) using an in-memory replacement for fetch. The client consumes the full research payload. Serializing through the original Python response model alone would omit the extra source URL and release fields. The replay covers the two contracts separately. It does not connect the application to a new server.

The 52 answers and 12 abstentions produced 170 per-response citation records and 183 inline markers. The counts include repeated assignments sharing a completion. All markers resolved. The [offline tests](tests/test_bridge.py) also inject a timeout and a provider error, check that upstream details stay private and reject fabricated IDs, changed spans, wrong versions, repeated inputs, inline markers and points cited without their introduction. Tests send overlapping follow-ups to the stateless research route. Missing context, mismatched release IDs and invalid previous questions cannot establish a new anchor. These are regression cases, with no guarantee of complete temporal intent detection.

### Literal excerpts

I found that M016 asked for an excerpt while the text and fixture-minimal responses rewrote the requested paragraph. Both had passed the citation-set check. I then screened **all nine questions containing the word trích**, a post-hoc diagnostic. Require every annotated support span for each issue to appear verbatim after NFC and whitespace normalization. This deliberately strict check may penalize a useful summary or a missing label. It does not assign legal correctness.

Across 36 assignments there were eight abstentions. **Only 12 of the other 28** contained all the literal spans. I replayed the same 28 outputs through a deterministic excerpt view. It orders the model's cited spans as in the source, retrieves their verified text and warns that other material may be omitted. All 28 contained the required spans, with 98 markers mapped to 98 citations. The outcome follows from copying those spans once they were correctly selected. It measures quote fidelity by construction. It gives no evidence of a semantic benefit, shorter responses or better selection. Use deterministic extraction for a literal quotation request and keep generated explanations separate.

Run with the original local responses and a Node runtime supporting TypeScript stripping (tested with 22.23.1). A new provider run may produce different hashes. The replay intentionally rejects such substitutions. Neither command contacts a model.

```sh
python -B -m research.bridge data/runtime/research/router/deps01
python -B -m unittest research.tests.test_bridge -v
```

## Original-service comparison

After following the [baseline replay instructions](README.md#reproduce-the-baseline), use the run directory containing the original organized contexts. The checker removes a machine-specific filename before matching each hash to the pinned replay.

```sh
python -B -m research.router baseline data/runtime/research/replay01 original-live
```

This mode calls the original generation service on Q003, Q013 and Q030 using its own prompt, 512 output tokens, temperature zero and nonstreaming 9Router. It does not rerun the old retrieval pipeline inside the provider call. The paired experiment uses a different fixed prompt, 1,024 output tokens and the same alias across arms. These are diagnostic runs on exposed cases. Comparing the old service directly with the new answers changes more than one variable.

## Inspecting a run

The local folder `data/runtime/research/router/<run>` contains raw answers and compact diagnostics. [Checked-in receipts](results/router) omit raw answers, provider payloads, credentials and local endpoints. For this experiment the local run names were `baseline01`, `legacy01`, `pilot01`, `repeat01` and `ambiguity02`. The first Q030 connectivity check is separate in `data/runtime/research/router-probe01.json`. The original three cases, seven controlled questions, four repeats and one expanded reference test used 27 calls after exact prompt deduplication. The connectivity check adds one more call. Model aliases and upstream behavior can drift, so compare inputs and reported model as well as hashes.

Run the offline checks from the root. The full suite requires both pinned releases and the tokenizer. It makes no 9Router calls.

```sh
python -B -m unittest discover -s research/tests -v
python -B -m research.coverage
```

## Local review packet

The following offline command takes the local output directories of the two controlled runs. It verifies the response hashes, shuffles the unique prompts and produces a Vietnamese Markdown worksheet with input evidence, model outputs and an independent grading checklist. Keep the separate `key.json` away from reviewers. The run here produced 19 entries under `data/runtime/research/review01`. No completed reviews are implied.

```sh
python -B -m research.review_packet data/runtime/research/router/vn-live data/runtime/research/router/snapshot-live data/runtime/research/review-new
```
