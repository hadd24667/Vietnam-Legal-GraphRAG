# Vietnam Legal GraphRAG • What reached the reader?

**Paired development study, 14 December 2026**

V1 Original GraphRAG `04c48f0` and V2.1 Legal Atlas `f8e7bca` • [Interactive edition](report.html) • [Frozen plan](PROTOCOL.md) • [Related work and references](REVIEW.md) • [Reproduction guide](README.md)

**Legal Atlas delivered the tagged article more often, but the initial V1 search remained competitive.** On 156 Vietnamese consultation prompts Atlas found 116 tagged articles versus 94 for V1 after selection, a paired gain of 14.1 percentage points. V1's first four search results already contained 130. Atlas returned more text and typically completed retrieval sooner. The largest complete-evidence gains occur on authored tasks whose required content is sometimes missing from the V1 index.

**Direct links helped a narrow task.** They rescued four of twelve implicit dependency cases under a controlled 1,024-token budget, one under the product's auto policy, and no external article hits. On the new answer audit Atlas passed 7 of 14 answerable requests versus 0 for V1 under the strict rubric. Six Atlas passes were quotations or fallback excerpts. The small audit supports using Atlas for source inspection. It offers little assurance about free-form reasoning. All outcomes below are development observations.

## 1. Objectives and related work

We ask whether the newer service supplies the source material a reader needs, whether that advantage survives generation, which requests regress, whether direct statutory links help beyond text search, and what the user pays in delay and evidence volume. The unit is one Vietnamese prompt without prior conversation. The estimands are paired changes within each named panel, never a combined accuracy across tasks.

The [review](REVIEW.md) precedes implementation in commit `66fff9b`. Three methodological choices follow from it. First, a consultation's tagged article is informative for retrieval transfer but too coarse to validate advice. Following [LegalBench-RAG](https://arxiv.org/abs/2408.10343) and [HotpotQA](https://aclanthology.org/D18-1259/), a second endpoint requires a complete set of passages. Second, the release contrast changes too many factors to identify graph effects. Following [Han et al.](https://arxiv.org/abs/2502.11371), a matched intervention changes only the extra candidate priority. Third, [ALCE](https://aclanthology.org/2023.emnlp-main.398/) motivates checking the support relationship separately from marker syntax. Without a calibrated Vietnamese entailment judge, we use a transparent single-evaluator reading of presented answers. No aggregate is an estimate of professional legal correctness.

## 2. Systems, benchmark and controls

### One branch, two verified code paths

The branch starts at the requested main commit. [Runtime checks](runtime.py) compare all V1 backend, scripts, ontology and tracked data with the full baseline object. V2.1 research and application paths are checked against the main object. The study imports services without the web server, history database or UI. It never calls a simulated graph. The [Neo4j receipt](runs/dec14/ir/import.json) records 9,195 nodes and 16,074 edges before [chunk import](runs/dec14/ir/chunk-import.json). The adapter uses fresh graph instances for QA and retrieval. No V2.0 score is carried forward.

| Dimension | V1 | V2.1 |
|---|---|---|
| Source | Repository text and 9,137 heterogeneous chunks. Old headings can lack operative text in the index | [135/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf), versioned spans with PDF pages |
| Retrieval | BM25 and FAISS dense top 20, reciprocal rank fusion, five seeds, Neo4j grounding and one hop, focus and selection up to four chunks | Resolve locations and intent first. Weighted BM25 and BGE-M3 on 1,364 clause or body documents for ranked questions, titles, optional one-hop promotion |
| Evidence | Article, clause, point and semantic chunks can repeat the same information. Measure selected items before prompt formatting | Point with lead, headings and tails. Adaptive 1,024 or 2,048 serialized BGE tokens and 3,072 for comparisons. Exact quotes can bypass packing |
| Presentation | Native free-form prompt and returned citation list | Native structured claims, validation, direct text, fallback or notice |

The [source manifests](../research/results/corpora/) identify 426 headings and 4,900 addressable spans in the repository release, 410 and 4,710 in the named consolidation. The addressable historical reconstruction is distinct from V1's actual chunk store. Its 1,442 offline documents let us change the corpus while holding the newer search implementation fixed. The [existing source audit](../research/CORPUS.md) documents lost introductions, omitted bodies and amendments. Even equal wording cannot certify the old edition. No test here establishes which text applies at an incident date.

### Five panels and two target types

| Panel | Inputs | What counts |
|---|---:|---|
| External | 156 | [ViLegalExpert](https://arxiv.org/abs/2609.39189) single-context dev rows, instrument 100/2015/QH13, valid article label. Only the question goes to retrieval. 32 also have a clause label. No generation |
| Legacy | 30 | All earlier retrieval questions. First structural label projected to article, preserving old aliases outside this score |
| Pilot | 34 | 25 answerable, 9 notice or scope cases. Excluded D031 and D032 before running because they need prior turns |
| Dependency pairs | 24 | Twelve implicit dependency prompts, twelve same-topic controls. Family clustering also joins related pairs |
| New audit | 16 | Four quotes, four open questions, two comparisons, two references, two edition probes and two limits. 14 answerable |

The [portable benchmark](bench/v1.json) contains 260 distinct prompt hashes, 98 distinct required target spans, their old counterparts when present, and explicit issue sets. External prompts are omitted from published files. Use the row ID after removing its leading V with the [pinned development file](../research/consultations.py). We never accessed the test split. The 16 [new prompts](bench/qa-v1.jsonl) were written against the source before seeing responses. Some themes recur in development materials, notably articles 15–16 and 59. Distinct strings cannot rule out conceptual leakage, training exposure or contamination. No panel is sealed. Earlier work exposed even the external development panel.

### Scoring and reproducibility

[Adapter](retrieve.py) → immutable selected item IDs and [catalog](runs/dec14/ir/catalog.json) → [independent scorer](score.py) → [per-question outcomes](runs/dec14/scores/cases.jsonl) → [summary and discordant IDs](runs/dec14/scores/summary.json). The ranker receives only the ID and query stream. The scorer joins judgments later. One row per arm and ID is required. A future adapter can be any executable that writes the same files.

- **Article hit** equals one if the tagged number appears in any delivered item's metadata. Collapse repeats preserving the first occurrence. Also report first-four hits and mean reciprocal position, assigning zero on a miss. These are positions in selection order, not the original search ranking. Headings qualify here alone.
- **Full evidence** requires every issue. An issue passes if every member of one allowable set occurs as literal text inside a same-article item. NFC, whitespace collapse and spaces before punctuation are normalized. Preserve case, diacritics and numbers. Overlapping chunks can contain multiple spans. Mean issue coverage gives partial credit. Near-paraphrases can fail and repeated text can produce false matches. A full-text check can penalize earlier preprocessing by design. Compare both identical text at paths and an exploratory ceiling using all actual V1 chunks.
- **Uncertainty** uses 5,000 paired family draws with replacement, seed 1352025, retaining each selected family's cases and recomputing the case-weighted difference. Report empirical 2.5th and 97.5th percentiles as sensitivity to family composition. Families are article numbers for the locator tasks, existing fixture clusters for pilot and dependency work, and single prompts for the audit. Variants, caps and arms are never additional samples. Intervals do not correct selection bias or multiple comparisons.
- **Operational costs** use one warmed pass in alternating order, retrieval through selection and V1 organization, without generator or diagnostic runs in the timers. BGE counts in the tables tokenize newline-joined selected bodies without special tokens. The separate packed field includes the offline serialization overhead. Prompt and completion tokens in QA use Ollama's own accounting. Timing does not include HTTP routing, database persistence or browser rendering.

## 3. Product results

| Panel | V1 | V2.1 | Δ pp | Gained / lost | Families | 95% range, pp |
| --- | --- | --- | --- | --- | --- | --- |
| external | 94/156 (60.3%) | 116/156 (74.4%) | +14.1 | 37 / 15 | 98 | +4.8 to +24.1 |
| legacy | 26/30 (86.7%) | 30/30 (100.0%) | +13.3 | 4 / 0 | 11 | +3.3 to +26.1 |
| pilot | 6/25 (24.0%) | 24/25 (96.0%) | +72.0 | 18 / 0 | 14 | +50.0 to +95.0 |
| dependencies | 1/24 (4.2%) | 17/24 (70.8%) | +66.7 | 16 / 0 | 8 | +53.8 to +83.3 |
| audit | 4/14 (28.6%) | 13/14 (92.9%) | +64.3 | 10 / 1 | 14 | +28.6 to +92.9 |

Each row comes from the corresponding key in [summary.json](runs/dec14/scores/summary.json), pair v1→v21. A gain is a V1 miss and V2.1 hit on the same ID. The external labels span 98 articles and no prompts match the explicit article-number expression. On the legacy set 25 of 30 focus on articles 168, 170–175. Treat high scores there as regression behavior.

### When more evidence helps and when it obscures ranking

| External selection | First article | First four distinct | Any | Mean reciprocal position | Beyond heading | Tagged clause / 32 |
|---|---:|---:|---:|---:|---:|---:|
| V1 seeds, four chunks | 108 | 130 | 130 | .754 | 111 | 18 |
| V1 final | 94 | 94 | 94 | .603 | 94 | 11 |
| V2.1 final | 99 | 115 | 116 | .682 | 116 | 22 |

The last two columns are exploratory [locator checks](runs/dec14/scores/diagnosis.json). Beyond heading excludes V1 article chunks and Atlas heading spans. Semantic paraphrases still qualify. Tagged clause compares metadata on the 32 externally labeled rows and cannot certify the rule's content. The entire product advantage shrinks to five hits if only the first article counts. It is larger when several articles are acceptable in the response. V1 seeds are ahead on any match and behind Atlas when heading-only hits are removed. On the legacy panel first-four counts are 26 and 30, with reciprocal positions .867 and .967 respectively.

V1's initial four seeds contained 130 external labels. Its final selection lost 36 and gained none. All 156 final external contexts concentrate on a single article. The [selector](../scripts/retrieval/collect_context_blhs.py) rewards a shared article and filters other articles after focus inference. On V183 the seeds include 260, but V1 keeps only 267. Atlas retains 260 behind 27. On V17850 V1 loses 110 to 369, while Atlas retains 110. This sequence exposes a selection problem. It cannot establish that graph edges alone caused the losses. The seed comparison gives no credit for choosing the right paragraph, and the seed sets include many headings.

Atlas has **15 external regressions** against the final V1 context. Ten coincide with requests for clarification or out-of-scope routing. These are locator misses under the fixed denominator even when declining may be prudent. The other five are V2789, V5469, V12117, V16227 and V18317. On V2789 the product keeps only 127 while the matched 1,024-token weighted search also finds the tagged 70. V5469 and V12117 both target 51. The product's focused selection gives 196 and 123 respectively, while weighted search includes 51. On V18317 the older reconstructed corpus finds 105, absent from the newer weighted selection. These are diagnostics of possible routing or corpus effects, not proof that every tagged article is sufficient. Filter the explorer to external losses to see every case.

### Can V1 physically deliver the target?

| Answerable panel | Same wording at path | Hits V1 / Atlas within same wording | Recoverable in V1 index | Hits V1 / Atlas within recoverable |
|---|---:|---:|---:|---:|
| Pilot | 21/25 | 6 / 21 | 14/25 | 6 / 14 |
| Dependency pairs | 12/24 | 1 / 9 | 8/24 | 1 / 5 |
| New audit | 12/14 | 4 / 11 | 9/14 | 4 / 8 |

These filters ask different questions. Shared wording compares same-path source text across releases. Recoverable means a sweep of all original indexed chunks could satisfy every issue using the same-article literal rule. The [diagnostic file](runs/dec14/scores/diagnosis.json) lists eligible IDs, absent spans and error types. The sweep was added after inspecting V1's omissions. Neither filter randomizes document availability, and a V1 failure outside its ceiling is not evidence of bad ranking.

| Subset | V1 | V2.1 | Native Atlas text |
| --- | --- | --- | --- |
| dependencies/dependency | 0/12 | 6/12 | 5/12 |
| dependencies/distractor | 1/12 | 11/12 | 11/12 |
| pilot/lookup | 2/6 | 6/6 | 6/6 |
| pilot/everyday | 1/6 | 6/6 | 6/6 |
| pilot/boundary | 3/6 | 6/6 | 6/6 |
| pilot/dependency | 0/6 | 5/6 | 2/6 |
| pilot/version | 0/1 | 1/1 | 1/1 |
| audit/quote | 4/4 | 3/4 | 3/4 |
| audit/open | 0/4 | 4/4 | 4/4 |
| audit/compare | 0/2 | 2/2 | 2/2 |
| audit/linked | 0/2 | 2/2 | 0/2 |
| audit/edition | 0/2 | 2/2 | 2/2 |

Mean issue coverage increased from 27.3% to 98.0% on the pilot, 19.4% to 78.5% on dependency pairs and 38.1% to 92.9% on the new audit. On the consolidation arms that returned paths, exact-path and literal full-set decisions agreed. The old release illustrates why matching path strings across editions would be unsafe, including N13 and N14. Atlas's native statuses matched all nine pilot notices (two repeal, two unavailable, four clarify and one out of scope). V1 has no equivalent pre-generation status contract. Its selection step returned no chunks for D004, D006, D018, D019, D023, D024, D027, N10 and N12. Those failures remain in the appropriate denominators. N04 is the sole new full-evidence regression.

## 4. What did the graph add?

There are 18 selections per question. Four record the V1 final context, V1 first four seeds, native Atlas auto and native Atlas text. The other 14 cross two caps with seven offline conditions. Search uses the same query vector, release-specific term scores and deterministic order within each channel. BM25 uses folded unigrams and bigrams. RRF adds reciprocal ranks with offset 60 and weighted fusion adds half of each channel's min–max normalized top-20 score. The direct arm promotes up to three distinct resolved targets from the first seed before ranked backfill. The unrelated arm uses other articles of similar serialized length. Seeds that do not fit cause an empty selection. The historical cross-encoder is absent from both products and outside this fixed-channel intervention. No claim against the strongest possible ranker follows.

| Panel · cap | Older weighted | BM25 | Dense | RRF | Weighted | Direct | Unrelated |
| --- | --- | --- | --- | --- | --- | --- | --- |
| external · 512 (n=156) | 111 | 105 | 104 | 105 | 109 | 109 | 109 |
| external · 1024 (n=156) | 123 | 118 | 121 | 119 | 121 | 121 | 121 |
| legacy · 512 (n=30) | 30 | 30 | 28 | 29 | 30 | 30 | 30 |
| legacy · 1024 (n=30) | 30 | 30 | 30 | 30 | 30 | 30 | 30 |
| pilot · 512 (n=25) | 17 | 19 | 17 | 20 | 20 | 24 | 20 |
| pilot · 1024 (n=25) | 18 | 20 | 17 | 21 | 21 | 24 | 20 |
| dependency · 512 (n=12) | 2 | 4 | 6 | 4 | 5 | 7 | 5 |
| dependency · 1024 (n=12) | 3 | 7 | 8 | 7 | 6 | 10 | 6 |
| distractor · 512 (n=12) | 7 | 11 | 12 | 12 | 12 | 12 | 12 |
| distractor · 1024 (n=12) | 7 | 12 | 11 | 12 | 12 | 12 | 12 |
| audit · 512 (n=14) | 11 | 11 | 11 | 13 | 13 | 13 | 11 |
| audit · 1024 (n=14) | 11 | 11 | 11 | 13 | 13 | 13 | 13 |

Cells are numbers of hits, using article labels only for external and legacy. The older weighted column holds retrieval code and cap constant but changes both content and document inventory. On the external panel, switching the weighted source from older to newer costs two hits at either cap. Doubling the newer weighted budget adds twelve. Dense ties weighted at 1,024. This argues against treating the newer corpus or fusion as universally better. No external selection changed under fixed one-hop promotion. In native auto mode one external context changed (V6502), with no change to the hit count.

**Matched link effect.** On the twelve implicit requests, 512 tokens yielded two wins (M003 and M011), zero losses and a +16.7 point change with family resampling range 0 to +40.0. At 1,024 tokens M017 and M021 also improved, for +33.3 points, range +10.0 to +53.8 across eight families. Dense text alone got eight at this cap, so the descriptive margin over the strongest tabulated text result is two cases. Direct promotion preserved all twelve paired controls at both caps. Mean body tokens on the implicit subset were 411.8 / 405.1 / 417.2 for text / links / unrelated at 512 and 829.2 / 819.1 / 833.8 at 1,024. More context alone cannot explain those rescues.

[Insertion traces](runs/dec14/scores/diagnosis.json) show the new required units in all four 1,024-token rescues already ranked within the top 20. Examples include 27/3 at position 12 for M003, 40/3 at 18 for M011, 51/1 at 7 for M017 and 353/3 at 10 for M021. This is prioritization under a cap. In contrast, on explicit pilot D019 both promoted destination clauses lay outside the top 20. Pilot links improved four cases at 512 and three at 1,024. An unrelated insertion can also harm selection, as seen on the audit at 512.

**Why the product gained less.** Native auto changed seven of the 24 dependency selections relative to native text. Only M003 became complete, a +4.2 point change on the full paired panel with a 0 to +15.0 range. The product starts M011 in article 379, seeks M021 from 353/1 and requests clarification on M017. A link cannot help when its origin never enters the context. For D022 the phrasing “viện dẫn” gets direct intent and text mode, leaving the requested 19/2 behind despite selecting 383/1. The fixed link arm supplies it. Native gains elsewhere are D019–D021 and N11–N12. The effect changes with routing, corpus, objective and packing. It provides no evidence that a graph database itself is necessary.

## 5. Native QA and failure analysis

Both applications answered the same 16 new prompts, alternating which ran first. [Raw responses](runs/dec14/qa/answers.jsonl) include the provider transcript, presented text, citations, timing, failures and Atlas evidence. [Configuration](runs/dec14/qa/metadata.json) records Qwen2.5 3B Q4_K_M via Ollama 0.40.11, temperature zero, a 512-token output ceiling and nonstreaming requests. Inputs are the products' own prompts, with their own instruction overhead, timeouts, selection and validation. This answers a product question under a small local model. It cannot isolate prompt quality or predict a larger hosted model.

The [single-evaluator notes](runs/dec14/qa/review.json) are tied to the answer file hash. Flags are in order of correctness, completeness, support and usefulness. Read a correct partial answer as one with accurate substantive content even when something is missing. Support requires an attached citation for the material propositions considered across the response, including the provision's applicability to the subject and edition. A notice alone cannot satisfy an answerable case. Literal requests require the specified statutory numbering. Usefulness requires finishing the requested task without a reader supplying a missing comparison or synthesis. These choices are judgment calls. [Mechanical and reviewed results](runs/dec14/qa/audit.json) remain separate.

| Outcome | V1 | V2.1 |
|---|---:|---:|
| Materially correct supplied content / 14 | 4 | 12 |
| Complete requested substance / 14 | 0 | 9 |
| Substantive support / 14 | 4 | 12 |
| Usable without repair / 14 | 0 | 7 |
| All four / 14 | 0 | 7 |
| At least one marker / 14 | 12 | 13 |
| All required text in marked items / 14 | 4 | 13 |
| Invalid numeric markers / occurrences across 16 | 0 / 22 | 0 / 40 |
| Appropriate restraint / 2 | 1 | 2 |

**The apparent QA gain depends on the delivery path.** Atlas passed N01–03 and N14 by direct quotation, N05 and N13 by falling back to text, and N08 by generated prose. Of nine actual Atlas model calls, five ended in excerpts. Only one of four accepted generated answers passed the full rubric. V1 failed before generation on N10 and N12. Across the answerable cases that generated anything, the subsets differ by design, so the acceptance fraction is diagnostic only. Correctness and support happened to agree on this audit. They are distinct questions and do not constitute two independent confirmations.

- **Quotation sensitivity.** V1 N03 gives the correct sentence but drops its leading number. Relaxing that one requirement would make this response usable for a content lookup. V2.1 N04 rejects a fully specified request with two mentions of the clause. V1 retrieves both pieces but misreads a limitation period as imprisonment ([article 27, p. 10](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf#page=10)). Even the high-precision lookup path can be brittle.
- **Right evidence, wrong answer.** On N07 Atlas attached the correct unexpected-event passage yet introduced a category about foreseeing without desiring the result. It missed the requested consequence. The actual distinction concerns inability versus lack of obligation to foresee ([article 20, p. 8](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf#page=8)). V1 returned a negligence provision. N06 is subtler. Atlas supplies the correct monetary floor but omits the requested factors. Both would be over-rewarded by counting markers alone.
- **Useful rejection and lost synthesis.** The withheld N05 draft imports early-release conditions, while the displayed excerpt contains the complete requested exclusion. N09's rejected draft gives the wrong arithmetic difference. The displayed clauses have the right inputs, but no computed comparison. The study does not infer that the validator understood the underlying legal or arithmetic error. N11 and N12 deliver all elements as quotations, leaving readers to do the requested reasoning. Counting those as usable would raise Atlas from 7 to 9 strict passes. Such sensitivity matters more here than an extra decimal point.
- **Version intrusion and scope.** V1 N13 attributes an old penalty to the named consolidation, and N14 imports an older point under an unchanged locator. Compare [p. 240](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf#page=240) and [p. 14](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf#page=14). These are source discrepancies. The experiment makes no ruling about real cases. N15 uses an unrelated criminal provision to invent a residential land threshold in V1. Atlas declines. Both avoid fabricating a missing clause on N16.

### Trace checks and deterministic presentation

The [supplementary replay](runs/dec14/qa/replay.json) matched all 41 V1 returned citation texts to stored chunks and verified all 40 Atlas citation records against the pinned release. It matched the V1 citation ID sets and Atlas ordered evidence paths to the second retrieval pass on all 16 prompts per arm, including empty outputs. Reapplying composition to the nine Atlas drafts reproduced four accepted outputs by status. N05 had invalid JSON, N09 an unverified claim, N11 and N13 missing parent support and N12 an invalid citation. All 23 provider calls reported a normal stop. A stop signal says nothing about meaning.

With the [same selections rendered as local excerpts](replay.py), 12 of 14 Atlas auto responses contain the complete target versus 10 of 14 with native text. N11 and N12 account for both differences. The local renderer uses seeds and actual promotions, so N06 loses its target even though the broader packed context contained it. This retrospective intervention scores passage availability only. It does not assess the quality of a freshly generated text-only answer.

In the [joint diagnostic](runs/dec14/scores/diagnosis.json), Atlas had six strict failures despite complete evidence and one failure without it. V1 failed all four with complete evidence as well as ten without. On this sample, improving retrieval alone would leave visible downstream errors.

## 6. Time, volume and operational trade-offs

These [paired selection timings](runs/dec14/ir/metadata.json) use the same Windows CPU host, four PyTorch threads and CPU BGE-M3. Pilot and audit rows here include only answerable cases, as in the [score tables](runs/dec14/scores/summary.json). On the external set Atlas used about 74% more body tokens with roughly 30% lower median latency. Its 12 empty scope or clarification paths also avoid ranking work. Both products ran with shared hardware and caches, with offline control computations between pairs.

| Panel | V1 ms median / p95 | V2.1 ms median / p95 | Mean evidence tokens V1 / V2.1 |
| --- | --- | --- | --- |
| external | 281.8 / 388.4 | 197.1 / 274.0 | 367.3 / 638.5 |
| legacy | 250.8 / 307.0 | 173.0 / 237.1 | 323.3 / 460.8 |
| pilot | 249.8 / 323.0 | 177.3 / 228.2 | 184.0 / 325.4 |
| dependencies | 375.3 / 467.0 | 265.4 / 387.8 | 283.9 / 823.4 |
| audit | 288.7 / 433.0 | 203.0 / 266.0 | 203.7 / 254.6 |

| QA, all 16 including notices and errors | V1 | V2.1 |
|---|---:|---:|
| Calls reaching local model | 14 | 9 |
| Total service seconds | 247.31 | 110.55 |
| Median / p95 seconds | 15.06 / 29.91 | 7.49 / 19.40 |
| Median seconds among actual calls | 16.31 | 11.16 |
| Reported prompt / output tokens | 24,156 / 2,385 | 10,662 / 1,092 |

The [QA audit totals](runs/dec14/qa/audit.json) include the first model load and provider caching. On 16 requests nearest-rank p95 is the maximum. Short responses and bypasses lower latency, including unhelpful ones. The first QA graph import and setup to graph readiness took 71.82 s of 91.07 s to combined readiness, including Python imports and startup ([metadata](runs/dec14/qa/metadata.json)). This is an experiment setup cost, not a charge per request. V1 requires Neo4j for this path. Atlas uses in-process links, but retains a dense model, document matrix and PDF preparation. Existing model and vector caches were reused and checked. The measurements cannot estimate full rebuild time, throughput under concurrent load, peak memory, energy or hosted API spending.

## 7. Why the releases differ

The size of the gap depends on what has to reach the reader. A heading can earn an external article hit. A question about an exception may require the introduction, the exception itself and another provision it invokes. An accurate answer requires a further step, using those passages correctly. The following retrospective breakdown joins the [archived selections](runs/dec14/scores/cases.jsonl) to the [availability checks](runs/dec14/scores/diagnosis.json). Run `python -B -m evaluation.attribution` for the case IDs. It leaves the pre-run endpoints and scores intact.

### Source coverage and indexing granularity

For each case where Atlas alone delivered the full required text, first check whether the target could be assembled from **any** V1 chunks. For cases where it could not, check whether a sufficient set nevertheless has identical normalized wording at the same paths in the older source. Each gain goes into exactly one column.

| Atlas-only full evidence | Different or absent source text, unavailable in V1 chunks | Same source wording, unavailable in V1 chunks | Available in V1 chunks but missed | Total gains |
|---|---:|---:|---:|---:|
| Pilot | 3 | 7 | 8 | 18 |
| Dependency pairs | 8 | 4 | 4 | 16 |
| New audit | 2 | 3 | 5 | 10 |

**Corpus completeness.** In the dependency panel, 12 of the 16 gains involve text the V1 chunk inventory could never supply under the frozen rule. Eight of those gains also fail the older same-path wording test. D003 requires 256a/2, which has no corresponding old path. N13 and N14 retain a locator across editions while the required wording changes. A perfect ranker over the available V1 text could still fail. The first column also admits extraction, numbering and formatting differences, so its count cannot be attributed entirely to legislative change.

**Indexing granularity.** The other four of those twelve dependency gains concern text present in the older release but absent from eligible chunks. V1 has many units because it indexes overlapping headings, clauses, points and derived descriptions. Atlas groups clauses or standalone rules with the relevant introductory material. More units do not guarantee better coverage. In N10 the first four V1 hits include the headings for both articles 15 and 16, whose bodies exist in the old source. Neither body is recoverable from the original chunk store. Rebuilding the older text into clause and body documents with the offline weighted method at 1,024 tokens recovers both. This shows that changing editions was unnecessary for that recovery. The reconstruction also changes ranking and packing, so it cannot isolate a numerical chunking effect.

### Retrieval, evidence selection and the budget

**Retrieval.** Among the 37 external questions gained by Atlas, the target had already appeared in V1's first four chunks on **29**. A retrospective check of the [actual five seeds](runs/dec14/ir/retrieval.jsonl) finds four more at position five (V8143, V14256, V16771 and V18354). Thus **33 of 37** gains involved an article V1 supplied to graph grounding. On only four was that article absent from all five. This extra check concerns the original input to grounding. The predeclared four-chunk baseline remains unchanged. A seed can be a heading or a derived description.

The matched text controls in section 4 have dense and weighted search tied at 121 external hits at 1,024 tokens, with RRF at 119 and BM25 at 118. These controls test rankers on the common clause inventory. They cannot explain the product gap by a change in fusion alone.

**Selection.** Relative to its first four chunks, V1 dropped 36 previously present labels, including 19 that were first in its search results. Atlas recovered 29 of those 36 and missed seven. Its eight other gains and 15 losses complete the accounting for the net 22 additional external hits. Five losses ended in clarification, five in an out-of-scope response and five in a different selection. These counts measure article availability even if withholding an answer was appropriate. V1's focus filter, graph expansion and chunk prioritization run together. Their individual contributions cannot be recovered by subtracting the two V1 scores.

**Evidence budget.** With the newer corpus, ranking and text-only packer held fixed, doubling the ceiling from 512 to 1,024 gave 12 external gains with no losses. On the implicit subset, this same change gave one additional complete text context. For native retrieval Atlas spent 639 versus 367 mean body tokens on external questions, where its advantage falls from 22 to five cases when scoring only the first article. Extra space can accommodate competing articles. The fixed-budget intervention shows sensitivity to space, but the difference between the products also includes their document units, filters and routing. Subtracting 12 from the release gain would be unjustified.

### Traversal, generation and validation

**Traversal.** For implicit dependencies at 1,024 tokens, weighted text found 6/12 complete sets, unrelated insertions also found 6/12, and direct links found 10/12. All four rescued destination units were already candidates. In the native product only M003 changed from incomplete to complete on this subset. Routing and the selected starting clause determine whether the relevant edge is even considered. On external questions neither the controlled nor the native link switch added an article hit. In particular, it cannot explain the 22-hit release gain.

**Generation.** V1 delivered complete evidence on four audit prompts yet passed none of them. It even cited the requested passages on N04 while answering a different substantive question. Atlas had 13 complete contexts but only seven strict passes. Under the same local model and decoding settings, one of the four Atlas responses that displayed generated prose passed. The sample also changes what reaches the model, what instructions it sees and which drafts survive. There is no isolated estimate of a generator improvement.

**Validation and rendering.** Four Atlas passes came from direct quotations without a model call. Two came from the five fallbacks after a draft failed validation. The [composition replay](runs/dec14/qa/replay.json) identifies malformed JSON on N05, an unverified claim on N09, missing parent support on N11 and N13, and an invalid citation on N12. These are reasons the system withheld drafts. They do not establish that each draft was substantively wrong or that every fallback helped. N07 passed validation despite an unsupported explanation. The [review notes](runs/dec14/qa/review.json) score what the reader saw. A causal estimate for validation would require grading the same drafts with and without the filter.

The columns above partition observed retrieval gains. The later comparisons overlap those cases and use different controls. They cannot be added as independent contributions.

### Interpretation and validity

For someone checking source passages, the evidence favors Atlas over the final V1 workflow on each aggregate panel. For shortlisting likely article numbers, V1's initial ranking deserves preservation as a baseline. For synthesis, the benefit observed here comes mainly from quoting defensibly and declining unsupported requests. The 15 external losses, a new quote regression and a substantive error surviving Atlas verification rule out a blanket claim of superiority. The next high-value comparison is diversified versus single-article selection on the same V1 seeds, plus a separate audit of false scope rejections in Atlas.

**Construct validity.** An article tag may be incomplete or point to an earlier text. A heading or semantic chunk can count as a hit without giving a usable rule. A strict literal check can miss equivalent meaning or find the same phrase elsewhere in an article. The denominator for the pilot and implicit cases was originally authored against the newer release, favoring its segmentation. Separate full, identical-text and recoverable subsets reduce some ambiguities without removing them. Both the source compiler and the test labels can share mistakes. No opinion about the law in force follows from matching the 2025 PDF.

**Internal validity.** These are the services with their actual chunking and selection rules. V1's comparison to four seeds simultaneously changes expansion, focus and selection. Native Atlas auto can change the cap, sibling selection and refusal behavior. Only the offline direct-link comparison holds the ranker and ceiling fixed, and its graph, breadth and query routing are specific to this implementation. The [historical coverage audit](../research/results/evidence/coverage.json) found only 19 consolidation units with recognized edges and 34 distinct direct edges. A zero difference often means no exposure to a usable edge. Even a positive effect could be implemented by parsing references at query time.

**External validity.** The single-context public panel underrepresents questions requiring several provisions. The original chunk test concentrates on property offences. The new questions intentionally include quotes, cross-references and changed text. One model family wrote prompts and evaluated responses without independent legal review or blinding. Styles and formatting reveal method identity. Rubric choices, especially what counts as a useful explanation, are contestable. No inter-rater agreement, user study, profession-level precision, population frequency or roll-out criterion is implied. The narrow family intervals cannot account for corpus or reviewer bias.

**Reliability.** There is one live generation per attempted route, on a single machine under ordinary background load, with no guarantee of deterministic output at temperature zero. Selection checks on the QA subset provide limited repeat evidence. The held-out external test file, private histories and previous answer text were excluded. Public exposure to development cases remains a risk. Runtime fingerprints distinguish input drift from a changed score. A new release must rerun the same questions before inspecting losses. Keep the existing run intact and add a new edition-specific benchmark when the source changes.

### Additional context for interpretation

[COLIEE 2022, Kim et al.](https://sites.ualberta.ca/~miyoung2/Papers/COLIEE2022_summary.pdf) likewise separates statutory retrieval from entailment. [MIRACL (TACL 2023)](https://aclanthology.org/2023.tacl-1.63/) illustrates multilingual relevance evaluation, but a broad ad hoc benchmark cannot test Vietnamese edition fidelity. [HippoRAG, Gutiérrez et al. (NeurIPS 2024)](https://proceedings.neurips.cc/paper_files/paper/2024/hash/6ddc001d07ca4f319af96a3024f6dbd1-Abstract-Conference.html) uses knowledge graph propagation. The narrow reference intervention says little about such multi-hop systems. [Liu et al., Lost in the Middle (2024)](https://aclanthology.org/2024.tacl-1.9/) show why longer inputs and successful retrieval need not yield better use of evidence. A controlled position shuffle would be needed to diagnose that mechanism here.

### Next experiments

Preserve the observed regressions as development cases. Separately sample unseen multi-article questions without conditioning on which edges the parser recognizes. Separate related legal families before authoring. Compare against a strong reranker on identical units, vary evidence order under the same prompt, and randomize several generation repeats with gold versus retrieved context. Include misleading near-neighbor provisions and implicit scope conflicts. Independent Vietnamese legal judgments would be needed for a stronger claim about semantic reliability. Until then the evidence supports source inspection and explicit warnings on answer limitations.

## 8. Reproduce and inspect

The [run manifest](runs/dec14/manifest.json) binds the raw files and derived results with normalized SHA-256. Run `python -B -m evaluation.verify evaluation/runs/dec14` from the repository root to regenerate the principal scores without inference. The [runbook](README.md) includes clean environment preparation, full paired execution, the future adapter contract and direct comparison commands. The [review](REVIEW.md) provides the primary references and implementations. The offline edition embeds both documents, all evidence records and the answer audit. External consultation prompts require the separate pinned loader.
