# Source audit and fixtures · 13 December 2026

## What can be reproduced

Run at the repository root with the [research dependencies](requirements.txt). The first command needs only the checkout. The second downloads the two public PDFs when missing and verifies them by SHA-256 before parsing. Subsequent builds are offline. Use the pinned PyMuPDF version because text runs and bounding boxes depend on the parser.

```sh
python -B -m research.corpus repo-04c48f0
python -B -m research.corpus vbhn-135-2025 --fetch
python -B -m unittest discover -s research/tests -v
```

Each command prints its content-addressed release directory under `data/runtime/research/corpora/`. The publisher builds in a temporary sibling directory and renames it only after validation. A different release never overwrites an older one. [Release](release.py) accepts the hash of the checked-in manifest for that edition and checks every artifact before reading it. A change to any release needs a new manifest and a deliberate review of the associated fixtures. There is no implicit “latest” selection.

| Property | [Repository manifest](results/corpora/repo-04c48f0.json) | [Consolidation manifest](results/corpora/vbhn-135-2025.json) |
|---|---:|---:|
| Source paragraphs or lines | 4,954 | 4,755 |
| Addressable spans including headings and structure | 4,900 | 4,710 |
| Article headings | 426 | 410 |
| Unnumbered bodies | 44 | 40 |
| Standalone article introductions | 12 | 8 |
| Clauses | 1,398 | 1,324 |
| Lettered points | 2,942 | 2,833 |
| Paragraphs following point lists | 3 | 3 |

## Reading a citation

```python
from research.release import Release, VN

edition = Release(VN)
citation = edition.citation("174/2/đ")
assert edition.verify(citation)
print(citation["pages"], citation["text"])
```

- The release digest and edition qualify every locator. Article headings end in `#heading`. An article path without a clause contains its unnumbered body or introduction where present. A clause path contains the clause introduction or the full clause when it has no points. A point path selects its own text. Supply the clause lead-in with the point. The `#tail` suffix isolates shared closing paragraphs. Structure and attestation have separate internal addresses.
- Offsets are zero-based, half-open Unicode character offsets into the release's UTF-8 `text.txt`. All spans together, separated by a single newline, regenerate that file. Span hashes cover the exact extracted quote. `blocks.jsonl` identifies source lines or PDF pages. Its fragment indices resolve into `ledger.jsonl` with the original text, page, bounding box and role. Page and source-line numbers are one-based. The empty repository ledger is intentional because its line numbers already address the text.
- The [fixture panel](fixtures/pilot.json) holds 36 Vietnamese probes, six per stratum, with case family, prior turns, expected disposition, alternative sufficient sets per issue and prohibited inference. [Three legacy regressions](fixtures/legacy.json) keep their original questions. A path in a fixture inherits its panel's edition and release hash. The [scorer](rubric.py) checks actual citations, treats alternatives as complete sets and reports evidence coverage separately from disposition. It does not judge the semantic correctness of generated claims. These author-written probes are public development material, separate from future legal review and holdout data.

## Decisions and exceptions

**Snapshot.** The [repository file](../data/processed/blhs_full_text.txt) is the experimental baseline. Only CRLF is normalized to LF. Its source and effective dates have not been authenticated. Each of the 44 unnumbered bodies had only a title in the legacy article chunk. Twelve introductory passages were absent from the indexed chunk text. The [manifest](results/corpora/repo-04c48f0.json) enumerates all 56. Recovery is checked against the source, with no edits to the original files. Part headings after 107 and 425 are separated, as is the closing attestation after 426. We preserve irregular point sequences at 243/3, 278/2 and 397/2 exactly. Gaps are unavailable, never renumbered.

**Consolidation.** The [135/VBHN-VPQH PDF](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf) is a named edition. The layout-specific parser separates text, notes, folios, headings and a signed scan. It handles the split number at page 92, a Latin eth in the heading on page 218 and the smaller chapter numeral on page 265. It keeps the visible labels 217a and 256a. The displayed Chapter XII repeal marker on page 35 is retained. No missing article from 90 through 107 is imported from the older snapshot. Explicit repeal notices are addressable separately from missing paths.

**Fidelity boundary.** PDF body text is NFC-normalized. Visual wraps are joined, superscript note references are stored as metadata and the 188 unit exponents are preserved. The build verifies every classified body fragment is consumed exactly once in source order and compares all non-whitespace characters. A second check pairs references 1–400 with numbered notes on the machine-readable pages. Page 277 contains an unreliable OCR layer. The two body paragraphs were transcribed from the rendered image with explicit bounding boxes and a reference to note 401. Its scan OCR, signature and remaining notes are excluded from searchable evidence. Review the transcription independently. A complete partition of extracted text cannot prove that the PDF text layer captured every visible glyph or that every paragraph attachment is legally correct.

**Amendment fixtures.** [Law 86/2025/QH15, published text](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/6/45528/57612-1-2025955-95686-2025-qh15.pdf) provides two independent checks of consolidation. Article 1 item 20 on PDF page 35 matches 256a, including its heading, clauses and points. Item 23 on PDF pages 37–38 matches 354/4, its points and 354/5. The complete quoted replacements match after NFC and whitespace normalization. These are source alignments. A before-and-after historical comparison still requires a separately authenticated earlier edition.

## Direct-reference audit

The broader syntax count in the [pilot](RESULTS.md) depended on the parser's own case-sensitive pattern. For a separate check, I screened every searchable body span in the consolidation for both the word *khoản* and an explicit numbered *Điều*, ignoring case and order. I read the resulting 35 spans and [enumerated their clause locators](fixtures/reference-audit.json). Count a point citation under its parent clause. Count a shared tail once. Exclude references to an entire article, relative references such as *Điều này*, other documents and unnumbered targets. All 142 annotated pairs have a matching clause in this edition. Run `python -B -m research.coverage --audit` to reproduce the comparison.

| Unit of analysis | Observation |
|---|---:|
| Spans with a cross-article clause target | 28 of 35 screened |
| Recognized edges matching an annotated pair | 34 of 34 |
| Annotated pairs recovered by the frozen parser | 34 of 142 |
| Positive spans with all targets recovered | 19 of 28 |

Of the 108 missed pairs, 107 come from the enumeration in [Article 389, pages 263–264](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf#page=263). Three sentence-initial capital letters explain the difference between 142 and the earlier screen of 139. The remaining missed pair occurs at [14/1, page 6](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/9/135-vbhn-vpqh.pdf#page=6), which shares one instrument label across two point citations. Adding every enumerated clause to the prompt would consume far more than the three allowed promotions. Keep the original parser fixed for the registered transfer runs. A future list-aware resolver needs a relevance rule and an equal-budget text control.

This is a single pass by the experiment author, with prior exposure to parser outputs. The screen can miss references across spans or without those words. The numbers describe this structural task only. Edge coverage and legal relevance are separate questions.

**Open review.** The two snapshots differ, including at 173/2/e. No automatic rule infers which version applies on a date. Footnotes, commencement, transition, earlier editions and fact-specific application remain outside the tested extraction scope. The signed page, the three shared tails, the continuation of 3/1/d and exclusions need independent review before legal evaluation. Pending review, use the official release for named-edition engineering probes only.
