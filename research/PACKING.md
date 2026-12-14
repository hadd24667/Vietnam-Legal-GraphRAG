# Exploratory packing study · decision recorded before the run

The [transfer study](TRANSFER_RESULTS.md) exposed two distinct limitations. Eight external questions lost the right article because the mandatory first clause overflowed. Among the paired questions M017 required 707 tokens as complete units, yet its smallest authored support set used 163. The cases, failures and labels have been inspected. This follow-up is strictly exploratory.

## Hypothesis and contrasts

A fallback to one relevant point with its governing introduction and any shared tail may restore useful evidence under the original budget. It can also waste space or obscure qualifications. Apply one rule to every natural result for the two practical rankers, weighted fusion and RRF plus the cross-encoder. Keep the edition, question, original candidate order, 512-token serializer, mandatory seed, three promotions and resolver fixed. Evaluate all 156 external questions and all 24 matched prompts. Use the stored rankings and verify the original selections before scoring a change.

1. Compare whole-unit packing to the same packing with a point fallback. Preserve every full unit that fits at the time it is considered. If it overflows, consider only its points. Keep all shared material including the citation heading, the clause lead-in, any article introduction and the closing tail. Require a point to match at least one question term. Take the highest scoring point that fits or move on. If nothing in the mandatory seed fits, stop with empty evidence. Mark each partial selection explicitly.
2. Use the sum of inverse document frequencies over distinct matching terms in a point. Use the original folded unigrams and bigrams. Compute each weight as the natural logarithm of the number of points divided by the number containing that term. Tie break in source order. No model calls, label access, invented text or law-specific trigger terms.
3. Compare text, original lexical feedback, original direct links, original length-matched unrelated units and direct promotions limited to the original 20. Use the recorded promotions so selection is the only change. Report the original and changed totals, wins, losses, cases admitting a partial seed, empty cases, changes in packed tokens and what happens to complete support sets. Count no additional success for a header without its underlying clause. A clause identifier with only one point cannot prove coverage of all necessary conditions. For external clause diagnostics report whole-clause inclusion separately.
4. Replicate the direct-link calculation from the first unit at query time. Record when a link is activated from an omitted point in a shortened seed. Do not use a partial excerpt as a substitute for a whole-clause quotation in the serving adapter. Keep the study outside the live model, since the original prompt cannot mark incomplete lists and the external questions are local only. No deployment or promotion gate is decided by this exploratory test.

## Results · 13 December 2026

I froze the procedure in `785501b` and ran `python -B -m research.packing pack01` at `bbb1c4a`. Running this command under a fresh name requires the pinned corpora, the cached tokenizer, the public development split and the [recorded transfer inputs](TRANSFER.md#reproduce-the-study). The program first matched every original selection. There were 1,800 paired rows across two rankers and five arms. No activation depended on a reference hidden by a shortened first unit in this sample.

| Ranker and policy | External article hits out of 156, whole → fallback | Entire labeled clause out of 32 | Complete matched cases out of 24 |
|---|---:|---:|---:|
| Weighted text | 123 → 131 | 17 → 16 | 17 → 18 |
| Weighted feedback | 120 → 128 | 16 → 15 | 15 → 14 |
| Weighted links | 122 → 130 | 17 → 16 | 19 → 20 |
| Weighted links in shortlist | 123 → 131 | 17 → 16 | 20 → 21 |
| Weighted unrelated | 122 → 130 | 17 → 16 | 17 → 17 |
| Reranked text | 128 → 136 | 17 → 17 | 18 → 18 |
| Reranked feedback | 129 → 136 | 18 → 17 | 16 → 16 |
| Reranked links | 128 → 136 | 17 → 17 | 20 → 20 |
| Reranked links in shortlist | 128 → 136 | 17 → 17 | 20 → 20 |
| Reranked unrelated | 128 → 136 | 17 → 17 | 17 → 15 |

All seven empty weighted contexts and nine empty reranked contexts on the public questions became nonempty. Weighted text gained ten article hits and lost two. Reranked text gained nine and lost one. Partial excerpts appeared in 81 and 79 contexts respectively. Mean usage went from 468 to 496 and from 463 to 494 tokens. The increase in locator presence therefore comes with more tokens and frequent truncation of point lists. The clause score did not improve.

The matched panel showed the trade-off directly. Reranked text and reranked links both gained M017 by supplying 51/1/b with the clause lead. Both also lost M021 because a partial 353/2/đ consumed the space needed for 61. Weighted feedback lost M001 by taking 66/1/đ before 68/1. All 12 local-only controls stayed covered by both primary rankers' text and link arms. The best combination, restricting weighted link promotions to the shortlist with point fallback, covered 9/12 dependencies and 12/12 controls. That combination was chosen after observing the cases. Its apparent lead cannot promote it to a default.

**Retain whole units for the reference implementation.** A partial quote can be useful for a location request, but the eligibility of a single point depends on the user's question. This simple fallback sometimes crowded out a necessary rule. Keep partial lists out of generation pending explicit omission markers, review of the retained qualifiers, and an independent comparison. There were no additional provider calls in this check.

[Matched scores](results/packing/dependencies.json) · [Matched selections](results/packing/dependencies.jsonl) · [External scores](results/packing/consultations.json) · [External selections](results/packing/consultations.jsonl)

The key outcome is complete evidence in the matched panel, including gains and losses for controls. The external question metric provides only a locator check. Inspect any apparent gains from shortening with that limitation in mind.
