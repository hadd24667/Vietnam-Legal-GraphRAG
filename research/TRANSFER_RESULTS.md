# What did the links add?

**Keep text retrieval as the default. Treat explicit references as an optional way to prioritize evidence.** On the 24 authored cases with no article numbers in the question, following a direct link improved complete evidence from 18 to 20 with a reranker. Both rescued clauses were already in its first 20 candidates. On 156 questions from an external development set, the same links changed three reranked contexts and produced zero additional article hits. These tasks have different labels and must be reported separately.

This study used the isolated branch on 13 December 2026. The [original pilot](RESULTS.md) exposed the limits of explicit lookups. The [transfer protocol and commands](TRANSFER.md) specify these follow-ups. The [decision rule](PROTOCOL.md) is for a future sealed evaluation.

## 1. Independent questions with article labels

I used all 156 eligible development questions from [Nguyen et al., ViLegalExpert](https://arxiv.org/abs/2609.39189) at a [pinned dataset revision](https://huggingface.co/datasets/DatNguyenAIML/ViLegalExperts/tree/0bb255d8016b3bb8829d5b4b55e8719fd847e034). Each supplies one article locator. There are 98 distinct target articles, 76 appearing just once. Only the question was searchable. No consultation text or answer went to 9Router or into Git. The benchmark's test split remains unopened.

The source is the repository edition. This is a test of finding a **numbered article**. Its presence does not show that the excerpt answers the question or that the two sources have identical wording. The article metric often cannot reward supplying a second provision. None of these measurements establishes the law applicable today.

### Retrieval and final evidence

Each count below uses 156 cases. Rank refers to a unit, usually a complete clause, with repeated articles allowed. MRR uses the first matching unit through rank 20 and assigns zero on a miss. Packing admits only complete units within a 512-token evidence budget. Each method starts from its own first unit and ranking. The three interventions share those inputs with its plain text arm.

| Ranker | First | Top 5 | Top 20 | MRR | Text | Text feedback | Direct links | Unrelated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 90 | 122 | 139 | .664 | 114 | 105 | 114 | 114 |
| BGE-M3 | 113 | 134 | 147 | .789 | 117 | 116 | 117 | 117 |
| RRF | 107 | 134 | 148 | .769 | 120 | 120 | 119 | 119 |
| Equal-weight fusion | 110 | 137 | 147 | .779 | 123 | 120 | 122 | 122 |
| RRF with cross-encoder | 123 | 138 | 148 | .832 | 128 | 129 | 128 | 128 |

- Cross-encoding improved first position substantially over weighted fusion. After packing, the difference was eight gains and three losses, +3.21 percentage points. The descriptive 95% interval over article families was −0.72 to +6.96 points. The extra lexical query improved the reranked result by one case, with three gains and two losses.
- The first reranked unit contained a traversable link in **7 of 156** cases. Three ordered contexts actually changed. Links gained and lost zero article hits. Weighted fusion and RRF each lost one. Dense retrieval and BM25 each broke even. These observations offer little power to detect a small overall graph effect.
- Among 32 exact-clause labels, the evidence from plain text contained 10, 20, 14, 17 and 17 respectively in table order. The highest count was BGE-M3 alone, 20/32 overall and 20/31 available. Direct links changed none of those totals. The [known missing locator](TRANSFER.md#external-questions) stays in the denominator.
- Nine reranked first units exceeded the cap, producing empty evidence. **Eight were the labeled article.** Counting initial hits alone conceals this failure. The next design should preserve the relevant point with its introduction, conditions and shared tail or explicitly report insufficient space. A heading alone cannot substitute for missing evidence.

[Scores](results/transfer/consultations/scores.json) · [Rankings](results/transfer/consultations/ranks.jsonl) · [Selections](results/transfer/consultations/selections.jsonl) · [Input and timing manifest](results/transfer/consultations/manifest.json)

### What happened to the unchanged application

The frozen product found the labeled article in 108 first results, 130 four-seed prefixes and 135 five-seed lists. Its final context contained it **94 times**. Compared with the first four it gained zero and lost 36. The paired difference was −23.08 points with a descriptive family interval of −30.00 to −16.56.

The initial five spanned multiple articles on 143 questions. All 156 final contexts contained one article apiece, even though the selector admitted 594 chunks in total. The [graph service](../backend/app/services/graph_service.py#L176) applies the [focus-article rule](../scripts/retrieval/graph_expansion_blhs.py#L289) before expansion. [Context selection](../scripts/retrieval/collect_context_blhs.py#L1054) also uses the focus. A hard single-article choice discards an opportunity to recover a secondary hit. Graph grounding, focus and selection are confounded here. The application also uses different chunks and a count limit. Use the matched interventions above to estimate a direct-link effect.

[Product inputs](results/transfer/product/input.json) · [Per-question chunk IDs](results/transfer/product/product.jsonl)

## 2. Questions that may need another provision

The [authored panel](fixtures/dependencies.json) pairs 12 implicit dependencies with 12 same-source controls in eight families. No question supplies an article number. These cases deliberately overrepresent links. They use the [named consolidation](CORPUS.md) and require **all annotated support spans for every issue**, a stricter criterion than article presence. Here the source provision must itself be found from the prompt.

| Ranker | Source first | Traversable seed | Text | Text feedback | Direct links | Unrelated | Linked gains / losses vs text |
|---|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 12 | 12 | 15 | 16 | 19 | 14 | 4 / 0 |
| BGE-M3 | 15 | 16 | 18 | 14 | 19 | 15 | 2 / 1 |
| RRF | 10 | 11 | 16 | 15 | 19 | 16 | 3 / 0 |
| Equal-weight fusion | 12 | 13 | 17 | 15 | 19 | 17 | 2 / 0 |
| RRF with cross-encoder | 14 | 14 | 18 | 16 | 20 | 17 | 2 / 0 |

With cross-encoding, the dependency subset improved from **6 to 8 of 12**. All 12 controls passed in both arms. Complete issues rose from 39 to 41 of 46 across all cases. Mean usage rose from 490 to 492 tokens. Weighted fusion improved from 5 to 7 dependencies, keeping 12/12 controls. The links rescued exactly the same two cases for both systems. BGE-M3 plus links lost control M020 by displacing a required sibling clause.

With eight families the paired 95% intervals for both primary systems include zero. On the dependencies the difference was +16.67 points with an interval from 0 to +40. Across all 24 cases it was +8.33 points, with an interval from 0 to +20. These are 10,000 paired family resamples with seed 20261213. The panel is neither random nor blind. These are descriptive ranges.

### What explains the two gains?

| Case | Required passage | What the text ranking did | Effect of links |
|---|---|---|---|
| M003 | 27/3 alongside 75/1 and 27/2 | Placed 27/3 at rank 13 | Both target clauses arrived before competing passages |
| M011 | 40/3 alongside 63/6 | Placed 40/3 at rank 8 | Moved it directly behind the first unit |

On M011 the unrelated control also succeeded. Inserting a similarly sized passage changed which later candidates fit. This is a reason to inspect individual packing decisions before attributing a gain solely to useful legal information.

I ran a [post-hoc shortlist check](TRANSFER.md#exploratory-shortlist-test) that allowed citation-based reordering only within the original 20. Every ranker already had sufficient candidates for 23 of 24 cases before packing. Restricting link promotions preserved both cross-encoder wins and both weighted-fusion wins. It also rescued M021 for weighted fusion. BM25 lost one linked win when restricted. That case, M005, needed 19/2 from outside its first 20. So discovering new candidates mattered for one lexical result. The stronger systems mostly benefited from prioritization.

An independent implementation control parsed references from the first unit at query time. It reproduced the stored link lists on all 2,806 units in the two editions. The two implementations then produced the same ordered contexts and token counts in all 1,500 matched selections across methods, caps and source conditions. That represents 180 questions, including repeated conditions. Both implementations use the same reference grammar. Matching outputs show that a persistent graph is unnecessary for this one-hop operation. The [reference audit](CORPUS.md#direct-reference-audit) explains how much the grammar omits.

[Restricted dependency results](results/transfer/dependencies/shortlist.json) · [Restricted external results](results/transfer/consultations/shortlist.json)

### Why four dependencies still failed

| Reranked case | Limitation at 512 | Evidence from the diagnostic |
|---|---|---|
| M013 | Started with 66/1 | The correct 66/2 was third. Supplying it first recovered the case. |
| M015 | Even the annotated minimum needs 710 tokens | Increasing the budget restored both text and linked answers at the evidence stage. |
| M017 | The full clause set needs 707 tokens | The annotated points and leads require only 163. This is an oracle cost, with no learned point selector. |
| M019 | The second relevant target was fourth in document order | The three-promotion cap excluded 354/4. It was absent from the first 20. Increasing the token cap alone did not help. |

At 256, 512 and 1,024 tokens the reranked text arm covered 0, 6 and 10 of the 12 dependencies. Links covered 3, 8 and 11. Supplying the correct first unit as an oracle yielded 3, 9 and 11 for links. Among all 24 probes, complete units could fit in 13, 22 and 24 cases. Fixture-minimal spans could fit in 21, 23 and 24. A larger prompt helps these cases but narrows the incremental gain from traversal.

[Case diagnoses](results/transfer/dependencies/diagnosis.json) · [Scores](results/transfer/dependencies/scores.json) · [Rankings](results/transfer/dependencies/ranks.jsonl) · [Selections](results/transfer/dependencies/selections.jsonl)

## 3. Live 9Router generation

I sent the first pair from each of the eight families, using natural reranked contexts at 512 tokens and separately the fixture-minimal spans without that cap. The model was requested as `cx/gpt-6.1-terra(medium)` and reported as `gpt-6.1-terra(medium)`. The fixed prompt requested structured claims or abstention. Temperature was zero. Nine identical prompts shared responses. All 55 distinct calls succeeded, consuming 42,176 input and 8,648 output tokens as reported by the gateway. Median request time was 5.875 seconds.

| Evidence supplied | Full context / 16 | Cited all required spans / 16 | Dependencies / 8 | Controls / 8 | Abstentions |
|---|---:|---:|---:|---:|---:|
| Text | 12 | 12 | 4 | 8 | 4 |
| Text feedback | 10 | 10 | 2 | 8 | 6 |
| Direct links | 14 | 14 | 6 | 8 | 2 |
| Fixture-minimal, diagnostic only | 16 | 16 | 8 | 8 | 0 |

The additional complete cited sets were again M003 and M011. The model abstained for all linked contexts missing mandatory evidence, M015 and M019. Among the 55 distinct requests, 45 returned answers with 92 claims. Every marker pointed to a supplied span. No claim cited a point without citing its governing clause in that claim. All 64 assigned responses were valid JSON. Identical inputs share a result and provide no independent replication.

These are **structural checks**. A model can quote a correct number with the wrong conditions, paraphrase a request for a literal quotation, omit an exception or cite an irrelevant sentence. The generated claims have not been graded by independent legal reviewers. The [post-hoc excerpt audit](LIVE.md#literal-excerpts) found that 16 of 28 non-abstaining responses to excerpt requests omitted or reworded some annotated text despite complete citation sets. [Run configuration](results/router/dependencies/info.json) · [Prompt and output hashes, per-claim indices and status](results/router/dependencies/diagnostics.jsonl) · [Reproduction and masking](TRANSFER.md#reproduce-the-study).

## 4. Cost and reproducibility

The initial search includes query encoding, lexical scoring and exact dense search. The cross-encoder column measures additional time for 20 pairs per question. It excludes the separate model initialization, evidence packing, feedback and answer generation. Each ranking job ran alone on CPU with four inference threads. Other light tasks ran on the workstation. These are observed stage times, not end-to-end latency guarantees.

| Panel | Cold initialization | Search median / p95 | Reranking median / p95 | Total ranking time |
|---|---:|---:|---:|---:|
| External, 156 | 15.17 s | 186 / 273 ms | 11.51 / 25.58 s | 2,007.29 s |
| Paired, 24 | 18.02 s | 219 / 309 ms | 10.53 / 13.36 s | 280.93 s |

The original service replay took 281 / 445 ms median / p95 through context organization, excluding the database build. It returned a different representation and did different work. A direct speed comparison would be misleading. The optional reranker is useful as an offline control. Its observed cost makes equal-weight fusion the practical starting point for this CPU. Keep the full reranked text alternative in any research comparison. No price or speedup claim is warranted.

The study design began at `894676e`, the external ranking code at `ffb57d7` and the dependency fixtures at `6935be5`. Both ranking runs completed without resuming. The [paired manifest](results/transfer/dependencies/manifest.json) and [external manifest](results/transfer/consultations/manifest.json) record source, model, code and result hashes. The exploratory shortlist rule was documented at `9cf9877` after seeing the initial results. Run [the offline receipt tests](tests/test_published_transfer.py) with the pinned source releases and public development file to regenerate both scorecards. No user conversations, external consultation text or raw model answers are distributed.

## Decision

The [subsequent packing experiment](PACKING.md#results--13-december-2026) restored empty contexts but produced mixed results on full evidence. It remains separate from the fixed comparison.

Keep a shared, edition-bound text search and one optional reference parser. No evidence from this study warrants a graph database or a learned ontology. The useful effect is narrow and sensitive to context assembly. Prioritize reliable packing, then test the incremental value of the rule against that improved text control. Keep the product baseline pinned. The study reached 60 authored development questions by adding these 24 to the original 36, with visibly uneven strata. The public questions and prior legacy probes are separate diagnostics. No held-out comparison or current-law validation has occurred.
