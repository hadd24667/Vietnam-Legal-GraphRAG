# Vietnam Legal GraphRAG evaluation

This is the official evaluation foundation for Vietnam Legal GraphRAG. [evaluation-v1.0](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/evaluation-v1.0/evaluation) fixes the first benchmark, protocol and completed comparison. The evaluated systems remain V1 at `04c48f0` and V2.1 at `f8e7bca`. The milestone commit contains the study and documentation.

Start with the [study](REPORT.md), [offline explorer](report.html), [research review](REVIEW.md) and [pre-run protocol](PROTOCOL.md). The applications never import this directory. Run the following from the repository root in PowerShell. Use short checkout paths on Windows.

## Recalculate the published scores without any model

Python 3.10 is sufficient for scoring. The HTML builder alone uses markdown-it-py 4.2.0. The checked-in run is [dec14](runs/dec14/). Use new paths for every experiment and derived result.

```powershell
$env:PYTHONUTF8="1"
python -B -m unittest evaluation.test_score
python -B -m evaluation.score data/runtime/check01 evaluation/runs/dec14/ir
python -B -m evaluation.verify evaluation/runs/dec14
python -B -m evaluation.attribution
python -m pip install markdown-it-py==4.2.0
python -B -m evaluation.publish evaluation/runs/dec14 data/runtime/check01/report.html
```

Verification checks the frozen benchmark, protocol, configuration and run manifest against their original SHA-256 digests. It regenerates paired estimates, per-case scores, review tallies and error analysis in a temporary folder using the archived judgments. This does not repeat model sampling. [Attribution](attribution.py) lists the IDs behind the retrospective breakdown in section 7. The publisher is specific to this study. Keep its historical narrative separate from later comparisons. The supplementary [rendering replay](replay.py) uses the prepared corpus and tokenizer. Run `python -B -m evaluation.replay data/runtime/run02` after both raw runs to regenerate that file on new outputs.

## Re-run the pinned snapshots

For historical inference, use a full clone at `evaluation-v1.0` with both ancestral commits available. The adapter checks the original backend, scripts, ontology and tracked data against V1 and the research and application code against V2.1. Use the repository's Windows CPython 3.10 lock and run Docker Desktop with Linux containers and local Ollama. The isolated local graph is created, validated and stopped by [research.baseline](../research/baseline.py). The setup downloads public sources and models. The run itself uses local inference and no API keys.

```powershell
python -m pip install --only-binary=:all: --require-hashes -r v2/requirements-win-py310.lock
docker pull neo4j@sha256:0b5d3ab6ec1b866890dbfb53bf4fe1cf039f9e03c96165599a403005b7e7bcc3
ollama pull qwen2.5:3b
python -m v2 --prepare
python -B -m research.corpus repo-04c48f0
python -B -m research.index repo-04c48f0
python -B -c "from research.consultations import load; load(fetch=True)"
$env:OMP_NUM_THREADS="4"
$env:MKL_NUM_THREADS="4"
$env:HF_HUB_OFFLINE="1"
$env:TRANSFORMERS_OFFLINE="1"
python -B -m evaluation.qa data/runtime/run02/qa
python -B -m evaluation.retrieve data/runtime/run02/ir
python -B -m evaluation.score data/runtime/run02/scores data/runtime/run02/ir
```

The BGE-M3 default cache reference must resolve to 5617a9f61b028005a4858fdac845db406aefb181 because V1 loads by name. See [baseline setup](../research/README.md) for the snapshot download. The local Ollama digest must equal the one in [metadata](runs/dec14/qa/metadata.json). Floating tags can change. Reuse a matching cache or start a new named configuration if a dependency changes. The published run reused verified caches. Setup from an empty cache was not tested. When an adapter aborts, keep its partial directory for diagnosis and use a fresh name. Delete no history.

## Evaluate another version

Run the candidate separately and score its files from the milestone checkout. Keep the candidate adapter outside the historical code paths. Use the same questions, edition, denominators and measurement boundaries. Record any differences in corpus, context budget, provider or decoding as part of the comparison. Store the results in a fresh directory and leave `bench/`, `PROTOCOL.md`, `protocol.json` and `runs/dec14/` unchanged.

1. Keep [bench/v1.json](bench/v1.json) immutable. It includes case IDs, query fingerprints, issue sets and reference texts. The external queries remain local. With the pinned development file downloaded, run `python -B -m evaluation.benchmark data/runtime/rebuilt.json data/runtime/questions.json`. The second file maps IDs to prompts. Send only prompts to the candidate, with no labels, histories, previous results or network inference for consultations. The existing integration scripts are examples. A new adapter needs no imports from them.
2. Create a fresh directory. Put a JSON object in `metadata.json` with `benchmark` set to `evaluation.score.digest(Path("evaluation/bench/v1.json"))` (SHA-256, CRLF normalized to LF). Record the immutable system commit, model and index revisions, corpus, budgets, settings, machine and timestamps. In `catalog.json` map unique item IDs to objects containing `article` as a string and `text` as the full selected evidence. Optionally include canonical `path` when aligned to the named edition.
3. Write `retrieval.jsonl` in the format below with exactly one line per case and arm, in returned evidence order. Supply all 260 cases, including failures with empty lists and error status. Count tokens on newline-joined item texts with the pinned BGE tokenizer and no special tokens. Report elapsed milliseconds for retrieval through selection. Use distinct arm names.

```json
{"id":"N01","arm":"candidate","items":["item-id"],"status":"search","tokens":123,"ms":123.4}
```

4. Run the command below to compare one candidate against both historical systems. The tool rejects mismatched benchmark fingerprints, duplicate IDs and unpaired runs. Read the wins and losses arrays under each pair in summary.json. Check the affected IDs in cases.jsonl and original catalogs. Investigate regressions by reading the passage and looking for a policy rejection or edition mismatch. New datasets or judgment revisions require a new benchmark file and protocol version, with historical scores retained.

   ```powershell
   python -B -m evaluation.score data/runtime/comparison03 evaluation/runs/dec14/ir@v1 evaluation/runs/dec14/ir@v21 data/runtime/candidate --pair v1 candidate --pair v21 candidate
   ```

5. For new answers preserve the [QA contract](runs/dec14/qa/answers.jsonl) on N01–N16 including presented text, status, seconds, numbered citation IDs, article numbers, texts and raw provider details. Review each new response using the frozen rubrics, record fresh notes and four binary flags in order of correctness, completeness, support and usefulness, or a scope flag. Use [review.json](runs/dec14/qa/review.json) as the schema and bind it to the new answers digest. Run `python -B -m evaluation.audit data/runtime/run02/qa`. Never copy a verdict to a changed answer. For the original two-arm layout run `python -B -m evaluation.diagnose data/runtime/run02` after scoring both stages.

For a direct QA comparison, include the same `benchmark` digest in the candidate QA directory's `metadata.json`. Use a new arm name. The following read-only commands recalculate both sides from the answers and their bound review notes. They print per-criterion counts and IDs of gains and losses, keeping the two scope probes separate. The comparisons depend on consistent reviewer standards.

```powershell
python -B -m evaluation.audit data/runtime/run02/qa --against v1
python -B -m evaluation.audit data/runtime/run02/qa --against v21
```

## Files and interpretation

- [Benchmark loader](benchmark.py) reuses the [pinned external filter](../research/consultations.py), [pilot](../research/fixtures/pilot.json), [dependency pairs](../research/fixtures/dependencies.json), [legacy prompts](../data/eval/retrieval_questions.jsonl) and [new questions](bench/qa-v1.jsonl). The external file and real user histories are excluded from the release.
- [Runtime](runtime.py), [retrieval](retrieve.py) and [QA](qa.py) touch only service interfaces and existing offline methods. Provider recording wraps the actual call and returns its response unchanged. The graph import reports and model metadata accompany each run.
- [Score](score.py) needs only the portable files. It records paired wins, losses, descriptive intervals and per-query outcomes. [Audit](audit.py) computes independent marker and passage diagnostics and joins explicit judgments. [Diagnosis](diagnose.py) is specific to the two snapshots. [Publisher](publish.py) embeds the study and inspectable records without CDN resources. Model transcripts can be inaccurate. They are evidence of behavior, never legal guidance.
