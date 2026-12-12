# Retrieval transfer and mechanism checks · plan fixed before scoring

## External questions

Use the development split of [Nguyen et al., ViLegalExpert](https://arxiv.org/abs/2609.39189). The [authors' repository](https://huggingface.co/datasets/DatNguyenAIML/ViLegalExperts/tree/0bb255d8016b3bb8829d5b4b55e8719fd847e034) provides `QA_single_context/dev_data.json`. Pin the file by SHA-256. Use every single-context question whose instrument number is 100/2015/QH13 and whose structured article field is numeric with an optional suffix. These filters are independent of retrieval. Of 17,684 entries, 241 have that instrument and 156 supply an article. All 156 questions are distinct. The 85 without an article remain unjudged. Thirty-two rows have a clause. Do not infer additional labels from the answers. Use row identifiers and aggregate scores in Git. Keep consultation text local and excluded from model-provider calls. Leave the dataset's test file unopened.

The release under test here is the repository snapshot, since it contains all 156 article numbers and can be compared with the pinned product. The publisher's linked `context_245154.json` cannot be fetched at the chosen revision. The same number need not imply the same wording. Three target articles do not even have an individual heading in the other, consolidated release. Report **locator retrieval** only. These foreign labels neither prove legal sufficiency nor rule out additional correct passages. Overlap with model pretraining is unknown. This is an independent source of development questions, outside the proposed sealed evaluation.

A pre-scoring check of the compiled locators found 98 article families and one unavailable target clause, `306/4`. Preserve all 32 clause labels in the denominator and also give the available-locator count (31). The separate consolidated release contains that clause. Substituting its wording would change the comparison. The live evaluation includes an empty retrieved context if a mandatory first unit exceeds the cap. An answer in that situation cannot earn citation credit.

## Methods

Freeze the unmodified retrieval and context services at `04c48f0`. Replay against a fresh local graph. Score the initial top five IDs and final selected IDs by their article metadata. Record misses and rank changes for the original product separately. Comparing A0 with a new pipeline changes source coverage, indexing and packing.

On the same repository text, reuse the two exact indexes and rankers from the pilot. For these external questions evaluate raw retrieval independent of the answerability filter. Search only by question. Score article hit at rank 1 and in the first five **units**, MRR through 20, and article presence in the final 512-token evidence. Give each question one vote. Report the exact-clause subset separately. An article heading alone cannot satisfy a clause. Rerank only the same RRF-20 pool. No score-based filtering of cases. Save each completed ranking before starting the next. Separate cold model load and per-query CPU costs. Use the frozen full-precision model and measure inference without another model job competing for CPU.

For the cross-encoder, weighted hybrid and strongest single channel compare the following treatments. Show all channels if feasible. Use identical seeds, raw rankings, serializer, mandatory evidence and budgets within pairs. The secondary scan is intentionally a strong extra allowance for text. Record it separately from primary ranking. Token and candidate caps are matched, CPU time may differ.

1. **Text** fills the remaining space in first-stage rank order.
2. **Text feedback** makes one additional lexical query using the original prompt plus the first unit. Index the article and clause locator as plain Vietnamese words alongside each complete passage. Exclude the seed. Move up to three results from that second search to the front of remaining candidates. No reference extraction, target ID lookup or relationship table is available to this arm.
3. **Direct links** follows up to three explicit same-code clause targets from the first seed, with no second retrieval call. Use the pinned parser without broadening it after seeing outcomes.
4. **On-demand reference parsing** applies exactly the direct-link grammar to the first seed at query time. Compare ordered contexts for equality with the stored adjacency result. This is a graph implementation control, separate from pure text feedback.
5. **Unrelated** repeats the original length-matched control for affected seeds.

Do not give extra credit for unused anchors or for metadata matches. Limit all expansion alternatives to a maximum of three promoted units, then backfill by the same original ranking. Distinguish the expanded shortlist from the initial twenty and keep the final prompt limit fixed. Measure traversal exposure, budget rejection, paired gains and losses and article-family uncertainty. A single target article is a poor proxy for questions requiring two provisions. Follow up with a separately frozen Vietnamese dependency panel, retaining answerable, distractor and implicit cases together by family.

## Interpretation and integrity

There is no access from the retriever to the answer, labels, document metadata from the consultations, or method-specific tuning. No new split is claimed. Real-world development questions quantify how often a graph can help given the starting point. The synthetic dependency panel quantifies whether multiple pieces of evidence arrive together. Neither can certify legal QA accuracy. No new source or linkage may be promoted from these results alone.

## Implicit dependencies and matched controls

Freeze [24 additional Vietnamese development prompts](fixtures/dependencies.json) before running any of them. They add twelve matched pairs from eight provision families to the initial 36 cases. Each pair shares one starting provision. One prompt needs at least one other article. The other needs only information in the original article, sometimes in a sibling clause. Neither prompt gives an article number. The pairs are intentionally drawn from reference-bearing provisions. They are a stress test with synthetic questions. Related previous pilot cases remain in development. They cannot estimate reference prevalence or serve as an independent holdout.

- Evaluate each natural question before considering the labels. Report full sets per issue for all twelve required-reference cases and all twelve controls, with first-unit accuracy and exposure to a traversable edge. The question alone goes to first-stage rankers and text feedback. Pack at 512 tokens and check sensitivity at 256 and 1,024.
- Run a separate diagnostic with the named source unit supplied as a perfect starting point. Keep the original remaining ranking. Use the full clause even when the required fact is one point. Never combine these numbers with end-to-end results. Compare budget needs of complete units and the minimal annotated text. Separate failure to find the starting rule, absence of a useful edge, limits on promoted targets and context overflow.
- Treat both RRF plus the pinned multilingual reranker and its cheaper weighted-fusion alternative as primary practical comparisons. Also retain all single channels. Use 10,000 paired draws over families with replacement and seed 20261213 for descriptive 95% intervals. Weight by question within a draw. Keep siblings together. With eight families these intervals do not support promotion.
- For the live diagnostic use the first pair in file order from each of the eight families. Compare the unchanged structured 9Router contract and reranked 512-token text, text-feedback and linked contexts, plus the minimal support set. Reuse identical inputs, rotate arm order and store output hashes. Mask methods for review. Use only the authored prompts and public law text. Score syntax, abstention and coverage of the required cited IDs separately. A full cited set does not establish support for each individual claim. Handle provider and parser failures explicitly.
- Keep per-claim citation indices. Flag a point marker without its own clause introduction in the same claim as a prompt-contract defect, even if a different claim cites that introduction. This additional structural diagnostic does not determine whether the words are legally correct.
- Report any change to this design with its reason before interpreting it. Stop short of a legal quality verdict until the questions, source and answers can be independently adjudicated.

## Exploratory shortlist test

After seeing the two primary dependency gains on the same questions, I checked where the evidence came from. Both targets were in the original top 20. To distinguish candidate discovery from reordering, run one additional diagnostic on all five channels and both panels at 512 tokens. Begin with the same natural first unit. Apply the original three-target cap, then discard any promotion outside the channel's first 20. Do not replenish those promotions. Refill in ordinary rank order. Record new units admitted by the unrestricted policy, ordered contexts changed by the restriction, complete cases and the number of gains over plain text restored or lost. The restricted arm still reads citations. This analysis is post hoc and cannot qualify any method for promotion.

## Reproduce the study

Run from a trusted repository root with the [baseline prerequisites](README.md#reproduce-the-baseline) and [both compiled releases](CORPUS.md). For scoring recorded rankings without inference, the consultation loader can fetch just the pinned public development JSON. The full local split stays under the ignored runtime directory. The dependency panel has no external dataset requirement.

```sh
python -B -c "from research.consultations import load; print(len(load(fetch=True)[0]))"
python -B -m unittest research.tests.test_published_transfer -v
```

For fresh rankings build both vector indexes and fetch the reranker using the [pilot instructions](PILOT.md#reproduction). Run each command separately. Use four PyTorch threads and limit BLAS parallelism. On this host `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=4` and `MKL_NUM_THREADS=4` were set before starting the Python processes. Cached BGE-M3 and the local Docker image are required for the product replay. The local CPU reranker may take tens of minutes. The two rank jobs checkpoint a JSON row per completed question and can resume under the same name while inputs and code match. Use fresh output names elsewhere.

```sh
python -B -m research.rank consultations external --fetch
python -B -m research.rank dependencies matched
python -B -m research.legacy_transfer product
python -B -m research.compare consultations external public-run
python -B -m research.compare dependencies matched paired-run
python -B -m research.transfer_scores data/runtime/research/comparisons/public-run --product data/runtime/research/rankings/product
python -B -m research.transfer_scores data/runtime/research/comparisons/paired-run
python -B -m research.diagnose data/runtime/research/comparisons/paired-run
python -B -m research.shortlist data/runtime/research/comparisons/paired-run
python -B -m research.shortlist data/runtime/research/comparisons/public-run
```

Replaying candidate selection requires the tokenizer and embedding receipt, with no model inference. The local `events.jsonl` has every attempted addition and second-query ranking. Compact receipts retain the admitted units, the three promotions per arm where available, actual evidence costs, the primary ranking and stage times. The diagnostic assigns one reason to each failed dependency case for inspection. A different first unit is recorded first, then first-unit overflow, complete-clause overflow, absent edge, promotion cap and displacement. A reason can hide another cause. Compare against the supplied-source diagnostic before drawing conclusions. The short version of each support set is an oracle assembled from the annotation. It is never passed to the retriever.

For the optional live calls follow the [gateway setup](LIVE.md#prerequisites). Only the authored dependencies panel is eligible. This stage is separate from the offline commands.

```sh
python -B -m research.router dependencies data/runtime/research/comparisons/paired-run paired-live
python -B -m research.review_packet data/runtime/research/router/vn-live data/runtime/research/router/snapshot-live data/runtime/research/review-all --dependencies data/runtime/research/router/paired-live
```

The last command also includes the earlier pilot and snapshot probes from the [live instructions](LIVE.md#controlled-prompts). Keep the shuffled worksheet and its answer key separate.
