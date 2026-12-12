> **Legacy documentation.** This describes the baseline at `04c48f0`. See the [V2 setup](README.md) and [milestone record](v2/MILESTONE.md) for the integrated workspace.

# Stage A: Online GraphRAG Orchestrator

## Overview

`scripts/retrieval/run_online_graphrag_blhs.py` is a complete end-to-end orchestrator for the Vietnamese Criminal Law GraphRAG pipeline. It orchestrates 6 sequential steps that transform a user query into a grounded legal answer with citations.

## Architecture

### 6-Step Pipeline

```
User Query
    ↓
1. HYBRID RETRIEVAL (BM25 + FAISS)
    Input:  query
    Output: top-k similar chunks (chunk IDs)
    ↓
2. GRAPH GROUNDING (Chunk → KG Nodes)
    Input:  chunk IDs from step 1
    Output: grounded KG nodes
    ↓
3. GRAPH EXPANSION (Expand KG Context)
    Input:  grounded nodes from step 2
    Output: expanded nodes + edges + supporting chunks
    ↓
4. COLLECT CONTEXT (Select Final Chunks)
    Input:  expanded output from step 3, original query
    Output: ranked, deduplicated chunks with roles
    ↓
5. ORGANIZE CONTEXT (Structure for LLM)
    Input:  collected chunks from step 4
    Output: organized context, citation map, prompt
    ↓
6. ANSWER GENERATION (Call LLM Provider)
    Input:  organized context from step 5
    Output: answer text + citations
    ↓
Final Response JSON (with timing, metadata, citations)
```

## Runtime Directory Structure

Each request creates a unique runtime directory at `data/runtime/{request_id}/`:

```
data/runtime/Q_20260514_013506_2515b545/
├── retrieval.json                    (hybrid search results)
│   └── {
│       "seed_chunks": [...],
│       "bm25_results": [...],
│       "faiss_results": [...],
│       "final_results": [...]
│       }
│
├── grounding.json                    (kg grounding)
│   └── {
│       "seed_chunks": [...],
│       "grounded_chunks": [...],
│       "grounded_nodes": [...]
│       }
│
├── expansion.json                    (kg expansion)
│   └── {
│       "seed_nodes": [...],
│       "expanded_nodes": [...],
│       "expanded_edges": [...],
│       "supporting_chunks": [...]
│       }
│
├── context.json                      (selected chunks)
│   └── {
│       "focus": {...},
│       "selected_chunks": [...],
│       "rejected_chunks": [...]
│       }
│
├── organized_context.json            (structured for llm)
│   └── {
│       "query": "...",
│       "focus": {...},
│       "organized_context": {...},
│       "citation_map": {...},
│       "prompt_context": "..."
│       }
│
├── answer.json                       (llm response)
│   └── {
│       "answer": "...",
│       "citations": {...},
│       "provider": "groq",
│       "model": "..."
│       }
│
└── final_response.json               (main output)
    └── {
        "query": "...",
        "answer": "...",
        "citations": [...],
        "focus_summary": {...},
        "organized_context": {...},
        "selected_chunks": [...],
        "timing": {...},
        "provider": "groq",
        "model": "...",
        "request_id": "...",
        "timestamp": "..."
        }
```

## Usage

### Basic Command

```powershell
python scripts/retrieval/run_online_graphrag_blhs.py `
  --query "Trộm cắp có tổ chức thì bị xử lý thế nào?"
```

### Full Example with All Options

```powershell
python scripts/retrieval/run_online_graphrag_blhs.py `
  --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" `
  --provider groq `
  --model llama-3.3-70b-versatile `
  --max-chunks 6 `
  --stream `
  --debug `
  --output-json data/eval/my_response.json
```

### Command-Line Arguments

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--query` | str | **required** | Vietnamese legal question |
| `--provider` | str | `groq` | LLM provider: `groq` or `ollama` |
| `--model` | str | `llama-3.3-70b-versatile` | Model name from provider |
| `--max-chunks` | int | `6` | Max context chunks to select |
| `--stream` | flag | False | Stream LLM tokens (if provider supports) |
| `--debug` | flag | False | Print intermediate step outputs |
| `--output-json` | path | None | Optional: save final response to custom path |

## Environment Variables

Set these before running:

```powershell
$env:GROQ_API_KEY = "gsk_xxxxx"                    # For Groq
$env:OLLAMA_URL = "http://localhost:11434"         # For Ollama (optional)
```

## Output Format

The orchestrator returns `final_response.json` with structure:

```json
{
  "query": "Trộm cắp có tổ chức thì bị xử lý thế nào?",
  "answer": "Trộm cắp có tổ chức thuộc điểm a khoản 2 Điều 173...",
  "citations": [
    {
      "citation_id": "[1]",
      "chunk_id": "CHUNK_BLHS_173_CLAUSE_2_POINT_A",
      "role": "qualifying_circumstance",
      "citation_label": "Điểm a khoản 2 Điều 173",
      "text_preview": "Trộm cắp có tổ chức là..."
    }
  ],
  "focus_summary": {
    "article_no": "173",
    "clause_no": "2",
    "point_no": "a",
    "circumstance": "Có tổ chức"
  },
  "organized_context": {
    "qualifying_circumstance": [...],
    "penalty_clause": [...],
    "penalty_frame": [...],
    "additional_penalty": [...]
  },
  "selected_chunks": [
    {
      "chunk_id": "...",
      "chunk_type": "article",
      "text": "...",
      "role": "qualifying_circumstance",
      "citation_label": "...",
      "score": 0.95
    }
  ],
  "timing": {
    "retrieval_seconds": 0.45,
    "grounding_seconds": 0.32,
    "expansion_seconds": 0.28,
    "collect_context_seconds": 0.18,
    "organize_context_seconds": 0.12,
    "answer_generation_seconds": 2.15,
    "total_seconds": 3.5
  },
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "request_id": "Q_20260514_013506_2515b545",
  "timestamp": "2026-05-14T01:35:06.123456"
}
```

## Key Features

### 1. Unique Request Tracking
- Each request gets unique ID: `Q_YYYYMMDD_HHMMSS_{uuid}`
- All intermediate files saved in `data/runtime/{request_id}/`
- Easy to replay or debug specific queries

### 2. Comprehensive Timing
- Tracks duration of each pipeline step
- Total pipeline time
- Useful for performance monitoring

### 3. Structured Citations
- Maps answer text to source chunks
- Includes chunk roles (qualifying_circumstance, penalty_clause, etc.)
- Provides both citation ID and full citation label

### 4. Focus Tracking
- Identifies primary legal entity (article, clause, point)
- Highlights relevant circumstances/conditions
- Summarized in `focus_summary`

### 5. Vietnamese UTF-8 Preservation
- All scripts configured with UTF-8 encoding
- Console output reconfigured for Windows Vietnamese text
- JSON files saved with `ensure_ascii=False`

## Integration Points

### For Backend (Stage B)
The FastAPI backend will:
- Call `run_online_graphrag()` function directly (not subprocess)
- Pass query, provider, model, max_chunks, stream, debug
- Return final_response dict
- Handle streaming responses

### For Frontend (Stage C)
The React/Next frontend will:
- Send POST /api/chat with {query, provider, model, ...}
- Display answer with citation markers
- Render citation list with links to source chunks
- Show debug panel with focus, timing, selected chunks

## Troubleshooting

### Numpy/FAISS Errors
If you see numpy warnings or FAISS crashes:
```powershell
pip install --upgrade numpy faiss-cpu
```

### Missing Index Files
The orchestrator requires:
- `data/processed/chunks/blhs_chunks_all.jsonl`
- `data/indexes/bm25/blhs_bm25.pkl`
- `data/indexes/faiss/blhs_faiss.index`

Build them if missing:
```powershell
python scripts/retrieval/build_blhs_bm25_index.py
python scripts/retrieval/build_blhs_faiss_index.py
```

### LLM Provider Issues
- **Groq**: Set `GROQ_API_KEY` env variable
- **Ollama**: Ensure local Ollama server running at `http://localhost:11434`

## Next: Stage B

After Stage A works, proceed to Stage B:
- Create FastAPI backend: `backend/app/main.py`
- Endpoint: `POST /api/chat`
- Wrap orchestrator with FastAPI service
- Add health check, models list, etc.

See `BLHS_LEGAL_GRAPHRAG_SYSTEM_CONTEXT.md` Section 5 for backend architecture.
