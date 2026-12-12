# Retrieval transfer and mechanism checks · plan fixed before scoring

## External questions

Use the development split of [Nguyen et al., ViLegalExpert](https://arxiv.org/abs/2609.39189). The [authors' repository](https://huggingface.co/datasets/DatNguyenAIML/ViLegalExperts/tree/0bb255d8016b3bb8829d5b4b55e8719fd847e034) provides `QA_single_context/dev_data.json`. Pin the file by SHA-256. Use every single-context question whose instrument number is 100/2015/QH13 and whose structured article field is numeric with an optional suffix. These filters are independent of retrieval. Of 17,684 entries, 241 have that instrument and 156 supply an article. All 156 questions are distinct. The 85 without an article remain unjudged. Thirty-two rows have a clause. Do not infer additional labels from the answers. Use row identifiers and aggregate scores in Git. Keep consultation text local and excluded from model-provider calls. Leave the dataset's test file unopened.

The release under test here is the repository snapshot, since it contains all 156 article numbers and can be compared with the pinned product. The publisher's linked `context_245154.json` cannot be fetched at the chosen revision. The same number need not imply the same wording. Three target articles do not even have an individual heading in the other, consolidated release. Report **locator retrieval** only. These foreign labels neither prove legal sufficiency nor rule out additional correct passages. Overlap with model pretraining is unknown. This is an independent source of development questions, outside the proposed sealed evaluation.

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
