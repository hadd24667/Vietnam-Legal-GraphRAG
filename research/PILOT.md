# Development comparison design · 13 December 2026

This is an engineering diagnostic. The resolver was checked against these public prompts before retrieval scoring. They cannot support a generalization claim. The conditions below are fixed for this pilot before seeing packed evidence outcomes. The [sealed protocol](PROTOCOL.md) remains separate.

## Controlled comparison

Use the pinned named edition for 36 author-written cases and the repository text for three known failure probes. Report the latter separately. No question about an actual date is resolved by these releases. All runs use the same normalized, confirmed prior turn when supplied, exact resolver and release.

- Search one document per unnumbered article or complete clause, with heading, article introduction, children and any shared closing paragraph. These search documents reference the smaller source spans used for scoring. Filter repeal markers from rule search. Direct lookup can return the repeal marker. No index text is truncated.
- T0 uses BM25 over Vietnamese syllables and adjacent syllable pairs. Keep diacritics in evidence. Fold them for this lexical control only. T1 is exhaustive cosine search with the locally pinned normalized BGE-M3 vectors and an input limit of 2,048. T2 compares RRF with offset 60 against equal-weight min-max fusion over the top 20 from each channel. Break ties in increasing document order. Restrict an explicit article-only request to that article for the initial seed. A precise provision is anchored ahead of the text ranking for every arm.
- T3 was added after the first BM25 smoke test and before dense scoring. The optional [BGE reranker v2 M3](https://huggingface.co/BAAI/bge-reranker-v2-m3) scores the 20 RRF candidates as query–passage pairs. For article-only anchors also score the RRF shortlist from the restricted article. Reuse duplicate pair scores. A passage outside the global shortlist cannot enter the global ranking through that local filter. Exact locators stay fixed. Log per-query cost on CPU with four threads, including initial model load on the first case.
- G1 inserts at most three distinct clauses directly referenced by the first seed after all exact anchors. Limit the first experiment to explicit same-code numbered clause references with an instrument suffix. For an explicit point, inspect its governing text and itself, never unrelated sibling points. No fuzzy, transitive, reverse or curated semantic edges. Retain source paths and matched text. Ignore unresolvable targets. The negative control inserts as many unrelated units from different articles, matched by nearest serialized token length, with deterministic document-order ties.
- The primary cap is 512 BGE-M3 tokens of serialized evidence, including numeric citation labels and the edition label. Also inspect 256 and 1,024. The cap is a common measurement unit and does not model Ollama tokenization. Deduplicate supporting spans. Pack a whole unit only when it fits. Keep explicit points with their governing introduction and any shared tail. Never split a clause to improve a hit. Record skipped units. No access to expected labels during retrieval.
- Score full support sets on answer requests separately from the disposition of non-answer requests. Include every answer request even if routing fails. Report exact anchors, unanchored cases, direct dependencies, comparisons, token costs and paired gains and losses by case. Show individual text controls and their matched graph and unrelated variants. For this small panel inspect every arm rather than select one from a tie. A packed evidence hit says nothing about whether the correct proposition would be selected or phrased in an answer.

## Interpretation constraints

Four questions explicitly ask for referenced text. Two additional comparison prompts name both sides, which are available to every variant. The narrow hand-authored dependency sample is designed to exercise the mechanism. A direct citation parser and a document map implement this graph. The experiment cannot establish the need for a graph database. Do not calculate a promotion verdict, statistical significance or a new product accuracy estimate here. A larger independent pool needs non-explicit dependencies, distracting references, negative prompts, reviewer judgments, a stronger text competitor and stable latency measurements.


## Implementation sequence

The initial lexical check at 512 tokens found complete evidence for 20/26 answer requests with BM25, 24/26 after direct links and 20/26 with unrelated passages. All four gains came from explicit reference requests. D014 and D017 failed in every lexical arm. The design choices for dense scoring, fusion and the mechanism remain frozen. The pilot is exposed, with all changes logged as development.

## Reproduction

Build both [source releases](CORPUS.md) first. Use the same environment as the [baseline](README.md). The embedding cache must have the recorded BGE-M3 revision. The optional cross-encoder fetch downloads roughly 2.3 GB into the isolated runtime folder and checks the pinned file hashes. Omit the fetch and the two `--cross` flags to run just T0–T2.

```sh
python -B -m research.index vbhn-135-2025
python -B -m research.index repo-04c48f0
python -B -m research.reranker --fetch
python -B -m research.pilot pilot demo-vn --cross
python -B -m research.pilot legacy demo-legacy --cross
```

Choose fresh run names. The ignored `data/runtime/research/pilots/<run>` folder holds rankings, citation paths, context hashes, token counts, admitted and skipped passages, edge offsets and measurements. Rebuilds verify the source release before loading the index. Keyword-only runs can use `--lexical` without computing embeddings, with the same cached BGE tokenizer.

The CLI and the HTTP endpoint share a named-edition extractor. They return source excerpts and mechanically verifiable markers. They display the seed and retained reference targets only. Extra ranking candidates stay in the experimental trace. The serving adapter is separate from the baseline backend. It persists no conversation and does not decide what law applies.

```sh
python -B -m research.query vbhn-135-2025 "Điểm đ khoản 2 Điều 174 ghi gì?"
python -B -m research.query vbhn-135-2025 "Điều 59 và hai khoản được dẫn chiếu" --arm links
python -B -m research.query vbhn-135-2025 --serve 8107
```

The last command serves an optional local endpoint at `POST /research/evidence` on loopback. Send JSON such as `{"query":"Còn khoản 2?","previous":"Cho tôi xem khoản 1 Điều 22."}`. The previous turn must already belong to the same release. A client passing `previous` can supply its `previous_release` SHA-256. A mismatched digest prevents inheritance. If the digest is omitted, the interface treats that text as supplied for this edition. The route stores no history and rejects conversation identifiers. Explicit calendar dates and applicability phrases receive additional checks at the interface after the original ranking experiment. Only lexical search is enabled unless started with `--dense`. Other channels are `dense`, `rrf`, `weighted` and `cross`. Only `text` and `links` are exposed for quotations. Numeric markers identify displayed source spans. Candidate inclusion can be broader than displayed excerpts and remains a separate metric.
