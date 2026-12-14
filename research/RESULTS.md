# Evidence pilot · 13 December 2026

**Keep the text control. Continue testing a small, optional reference resolver.** The observed benefit came entirely from requests for explicitly linked clauses. There is no evidence here for making broad traversal the default or for requiring a graph database. The local graph stage uses a map from source span to target clause. Both endpoints remain bound to the same release.

[Protocol](PROTOCOL.md) · [Source audit](CORPUS.md) · [Pilot settings](PILOT.md) · [Live reproduction](LIVE.md)

## What changed

The baseline remains at `04c48f0`. The [first live replay](results/baseline/manifest.json) and a second fresh database returned identical rankings and contexts for all 30 legacy questions. Replacing four RRF seeds with up to four selected graph passages gained four labeled hits and lost three. The labels measure aliases, and several retrieval decisions changed together. See [the baseline observations](README.md#baseline-observations--13-december-2026).

The challenger repaired text coverage and introduced edition-bound spans before changing retrieval. Never attribute the 56 restored article bodies and introductions to a graph effect. The new comparison uses the same clause documents, exact anchors, token accounting, candidate ranking, disposition logic and source hashes on both sides. The 36-case [public development panel](fixtures/pilot.json) concerns one named consolidation. The three [legacy probes](fixtures/legacy.json) use the older snapshot independently.

## Primary diagnostic at 512 tokens

Each cell counts how many of 26 answer requests received a full supporting set for every required issue in the **packed evidence**. A packed hit does not grade the final answer. The unrelated control inserts length-matched passages from other articles. There were 15 exact anchors, five cases specifying an article and six open descriptions. All five text systems covered all six open descriptions. Those six offer no discrimination here.

| Ranker | Text | Direct links | Unrelated | Gained by direct links | Lost |
|---|---:|---:|---:|---|---:|
| BM25 | 20 | 24 | 20 | D019–D022 | 0 |
| BGE-M3 | 18 | 21 | 17 | D019, D020, D022 | 0 |
| Reciprocal rank fusion | 21 | 25 | 21 | D019–D022 | 0 |
| Equal-weight fusion | 21 | 25 | 21 | D019–D022 | 0 |
| RRF plus cross-encoder | 23 | 26 | 22 | D019, D020, D022 | 0 |

The cross-encoder text arm already found the complete evidence for D021. Its unrelated control lost that case by displacing one clause under the same limit. Mean evidence sizes for the last row were 499.23, 497.88 and 499.23 tokens respectively. Token counts use the BGE tokenizer. The remaining ten cases exercised clarification, unavailable paths, out-of-scope requests and repeal notices. All matched the expected disposition, including both repeal locators. These are deterministic regression fixtures used while developing the resolver.

Changing the cap changes the comparison. The cross-encoder covered 19 versus 21 with links at 256 tokens, and 23 versus 26 at 1,024. At 256 tokens weighted fusion plus links reached 23. Across all budgets, channels and arms there are 1,620 pilot records and 135 legacy records, with 39 distinct cases. Never use repeated measurements as independent questions. [All pilot scores](results/evidence/pilot/report.json) · [Case-level receipts](results/evidence/pilot/cases.jsonl) · [Legacy scores](results/evidence/legacy/report.json).

### How narrow is the graph?

The [coverage audit](results/evidence/coverage.json) found 34 distinct resolved clause edges from 20 spans in 19 of the 1,364 consolidation documents. A broader syntax screen without the explicit same-code suffix found 139 candidate pairs. Of the 105 additional candidates, 104 came from lists under 389/1 and one from 14/1. Another pattern located 145 spans containing a relative clause reference. These figures describe parser coverage. Neither screen is an independent legal annotation or a measurement of how often users need those links. Some links target a whole clause even when the text also names a point.

Four of the six dependency cases explicitly request referenced material. Two comparisons name both provisions and have no need for traversal. The three gains over the reranker represent three exposed questions. They provide a useful mechanism check but no credible estimate of population benefit. No confidence interval, significance test or promotion verdict is warranted.

## What the live model changed

The configured local 9Router gateway accepted the requested alias `cx/gpt-6.1-terra(medium)`. The completion responses reported `gpt-6.1-terra(medium)`. This records the gateway report, without independent verification of upstream weights or decoding. The [controlled pilot](results/router/pilot/diagnostics.jsonl) used the same structured prompt, nonstreaming, requested temperature zero, output cap of 1,024 and the cross-encoder shortlist. Each question was tested with packed text, packed linked evidence and a minimal fixture set.

| Case | Text | Direct links | Minimal fixture |
|---|---|---|---|
| D019 · two clauses cited from 59 | Abstained | Complete cited set | Complete cited set |
| D020 · cases cited from 68/1 | Abstained | Complete cited set | Complete cited set |
| D021 · time limits cited from 75/1/d | Complete cited set | Complete cited set | Complete cited set |
| D022 · exception cited from 383/1 | Abstained | Complete cited set | Complete cited set |

A complete cited set means the union of valid citations covers the required spans. This test cannot establish the truth of each claim, the accuracy of legal interpretation or the absence of unsupported statements. In particular, every question in this four-case slice explicitly asks for a reference. The result is **1/4 versus 4/4 on that selected diagnostic**, with no blinded adjudication.

### Three failures from the older snapshot

The [A0 replay](results/router/baseline/diagnostics.jsonl) used the original application generation service with its original prompt and frozen contexts. The [controlled replay](results/router/legacy/diagnostics.jsonl) used the new contract. The contracts and inputs differ. Only the matched text/links variants isolate changes in supplied evidence.

- **Q003 exposed a label defect.** The unverified repository text contains the same amount interval in 173/3/a and a conditional rule in 173/4/b. The original label requires only the first. The legacy 9Router answer qualified the second and missed the first. The new text and linked contexts were identical and supported both paths. A separate [post-hoc sensitivity run](results/router/sensitivity/diagnostics.jsonl) supplied the additional points of 173/1. The model distinguished the two paths but did not cite the underlying conditions separately. The original label remains frozen. Exclude this case from any single-answer accuracy claim pending adjudication.
- **Q013 primarily needed better initial evidence.** The original selected passages came from 171 even though the first retrieved ID came from 168. The model followed 171. The reranked text context included 168/4/c and its lead-in. The text and linked prompts were identical. No graph gain can be claimed.
- **Q030 separated evidence from behavior.** Both original-service 9Router calls followed 62. On the repaired snapshot the text arm found 59 and lacked the two referenced clauses, and the model abstained. The linked arm supplied both clauses with extra material, and the model initially abstained there too. The minimal five-span prompt elicited an answer. In two additional calls per matched prompt the model answered both. Across the initial and [repeat runs](results/router/repeat/diagnostics.jsonl), the linked context yielded complete cited sets in 2/3 calls and the minimal set in 3/3. The short evidence was an exact prefix of the longer evidence. This observation motivates a packing test. It does not identify the cause of variation.

## Cost and reproducibility

The consolidation vector build took 516 s on local CPU and the snapshot took 451 s. No input exceeded the new 2,048-token encoder limit. Fourteen documents across both sources would exceed 512. The reranker scored 522 distinct within-query pairs for the 26 answer requests. Median per-query reranking time after the first case was 13.48 s. The indexing jobs and some other diagnostics overlapped with that run, so the timing cannot establish production latency.

The 27 logged 9Router calls used 28,311 provider-reported tokens and 186.7 s of summed request time. Two identical legacy inputs reused outputs. A separate connectivity probe used another 2,217 tokens. There were no provider failures in the logged comparisons. An early local keyword-argument error in the sensitivity harness was corrected before it sent a request. No prices or upstream model guarantees are inferred.

The [retrieval design](PILOT.md) was recorded at `286051c` before the lexical smoke test. The optional reranker was added after that check. Both final panels ran on clean `87d296c`. The tests reconstruct the serialized contexts from source offsets, recompute evidence outcomes, and verify prompt hashes for the live trials. Raw model answers stay in the ignored run directories. Portable receipts retain hashes, paths, decisions, token counts and timings.

## Next decisions

The [follow-up study](TRANSFER_RESULTS.md) tests implicit dependencies, unrelated references, lexical feedback, CPU cost and transfer to 156 external questions. These initial recommendations describe the earlier milestone.

1. Require an independent review of the signed-page transcription, point-list attachments, version boundaries and alternative sufficient evidence sets. Keep the older file explicitly unauthenticated. Current-law and transitional applicability remain unresolved.
2. Expand the development set with implicit dependencies and distracting citations. Compare simple reference following to a text retriever that can issue a second query under the same resource budget. Test narrower evidence packing on identical prompts and measure citation support claim by claim.
3. Recheck the cross-encoder with isolated CPU measurements. Fusion with direct links was one case behind the reranker with links. The extra compute needs better justification on a broader sample.
4. Keep the held-out set unbuilt and unexposed until reviewers, family partitions and sample size are settled. No changes to the baseline application, production chat route, history, database or deployment are necessary to repeat this work.
