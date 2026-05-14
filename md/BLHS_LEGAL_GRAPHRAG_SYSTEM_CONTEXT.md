# BLHS Legal GraphRAG System — BE + FE Implementation Context

> Purpose: This file gives Copilot / Claude / Cursor / VS Code AI enough project context to build a runnable Backend + Frontend system around the existing Vietnamese Criminal Law GraphRAG pipeline.

---

## 1. Project Goal

Build a runnable web system for a Vietnamese Criminal Law GraphRAG assistant.

The system receives a Vietnamese legal question, runs the full online GraphRAG pipeline, and returns:

- grounded legal answer
- citations
- selected evidence chunks
- organized context
- timing/debug information
- LLM provider/model used

Current working example query:

```text
Trộm cắp có tổ chức thì bị xử lý thế nào?
```

Expected answer:

```text
Trộm cắp có tổ chức thuộc điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015 [1].
Theo khoản 2 Điều 173, người phạm tội bị phạt tù từ 02 năm đến 07 năm [2].
Ngoài ra, người phạm tội còn có thể bị phạt tiền từ 5.000.000 đồng đến 50.000.000 đồng [4].
```

---

## 2. Current Working Online Pipeline

The current project already has these working scripts:

```text
scripts/retrieval/hybrid_retrieve_blhs.py
scripts/retrieval/graph_grounding_blhs.py
scripts/retrieval/graph_expansion_blhs.py
scripts/retrieval/collect_context_blhs.py
scripts/retrieval/organize_context_blhs.py
scripts/retrieval/answer_generation_blhs.py
```

Current tested partial pipeline:

```powershell
& $PY scripts/retrieval/collect_context_blhs.py `
  --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" `
  --expansion-json data/eval/graph_expansion/Q02_expansion.json `
  --chunks-jsonl data/processed/chunks/blhs_chunks_all.jsonl `
  --max-chunks 4 `
  --output-json data/eval/context/Q02_context.json

& $PY scripts/retrieval/organize_context_blhs.py `
  --input-json data/eval/context/Q02_context.json `
  --output-json data/eval/context/Q02_organized_context.json `
  --print-prompt

& $PY scripts/retrieval/answer_generation_blhs.py `
  --input-json data/eval/context/Q02_organized_context.json `
  --provider groq `
  --model llama-3.3-70b-versatile `
  --output-json data/eval/answers/Q02_answer_groq_stream.json `
  --stream
```

The goal now is to create a single orchestrator:

```text
scripts/retrieval/run_online_graphrag_blhs.py
```

Then wrap it with FastAPI backend and React/Next frontend.

---

## 3. Desired End-to-End Runtime Flow

```text
User question
  ↓
Backend /api/chat
  ↓
run_online_graphrag_blhs.py or imported GraphRAG service
  ↓
1. Hybrid retrieval
  ↓
2. Graph grounding
  ↓
3. Graph expansion
  ↓
4. Collect context
  ↓
5. Organize context
  ↓
6. Answer generation
  ↓
Response JSON
  ↓
Frontend displays answer + citations + debug panel
```

---

## 4. Online Pipeline Contract

### Input

```json
{
  "query": "Trộm cắp có tổ chức thì bị xử lý thế nào?",
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "max_chunks": 4,
  "stream": false,
  "debug": true
}
```

### Output

```json
{
  "query": "...",
  "answer": "...",
  "citations": [
    {
      "citation_id": "[1]",
      "chunk_id": "...",
      "role": "...",
      "citation_label": "...",
      "text_preview": "..."
    }
  ],
  "focus_summary": {
    "article_no": "173",
    "clause_no": "2",
    "point_no": "a",
    "circumstance": "Có tổ chức"
  },
  "organized_context": {},
  "selected_chunks": [],
  "timing": {
    "total_seconds": 0,
    "retrieval_seconds": 0,
    "grounding_seconds": 0,
    "expansion_seconds": 0,
    "collect_context_seconds": 0,
    "organize_context_seconds": 0,
    "answer_generation_seconds": 0
  },
  "provider": "groq",
  "model": "llama-3.3-70b-versatile"
}
```

---

## 5. Backend Architecture

Use FastAPI.

Recommended structure:

```text
backend/
  app/
    main.py
    config.py
    schemas.py

    services/
      graphrag_service.py
      pipeline_runner.py
      answer_service.py

    utils/
      file_io.py
      timing.py
      subprocess_utils.py
      errors.py
```

### Backend API Endpoints

#### `GET /api/health`

Returns:

```json
{
  "status": "ok"
}
```

#### `POST /api/chat`

Runs full online GraphRAG pipeline.

Request:

```json
{
  "query": "Trộm cắp có tổ chức thì bị xử lý thế nào?",
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "max_chunks": 4,
  "debug": true
}
```

Response:

```json
{
  "answer": "...",
  "citations": [...],
  "focus_summary": {...},
  "debug": {...}
}
```

#### `GET /api/models`

Returns available generation providers/models.

```json
{
  "providers": {
    "groq": [
      "llama-3.3-70b-versatile",
      "llama-3.1-8b-instant"
    ],
    "ollama": [
      "qwen2.5:7b"
    ]
  }
}
```

#### `POST /api/chat/debug`

Same as `/api/chat`, but always returns full intermediate outputs.

---

## 6. Backend Implementation Strategy

### Phase 1: subprocess orchestration

Do this first because the pipeline scripts already work.

Create:

```text
scripts/retrieval/run_online_graphrag_blhs.py
```

This script should call existing scripts in sequence using subprocess.

Suggested output paths should be generated per request:

```text
data/runtime/{request_id}/retrieval.json
data/runtime/{request_id}/grounding.json
data/runtime/{request_id}/expansion.json
data/runtime/{request_id}/context.json
data/runtime/{request_id}/organized_context.json
data/runtime/{request_id}/answer.json
data/runtime/{request_id}/final_response.json
```

Request ID can be timestamp + short uuid.

Example:

```text
Q_20260514_011500_a1b2c3
```

### Phase 2: service wrapper

FastAPI calls:

```python
run_pipeline(query, provider, model, max_chunks, debug)
```

Initially, `run_pipeline` can call the orchestrator with subprocess.

Later, refactor each retrieval script into importable Python functions.

---

## 7. Frontend Architecture

Use React or Next.js.

Recommended structure:

```text
frontend/
  src/
    app/
      page.tsx
    components/
      ChatBox.tsx
      AnswerPanel.tsx
      CitationPanel.tsx
      DebugPanel.tsx
      LoadingState.tsx
    services/
      api.ts
    types/
      chat.ts
```

### Main UI Layout

```text
+--------------------------------------------------+
| Vietnamese Criminal Law GraphRAG Assistant       |
+--------------------------------------------------+
| Question input                                   |
| [ Trộm cắp có tổ chức thì bị xử lý thế nào? ]    |
| [ Ask ]                                          |
+--------------------------------------------------+
| Answer                                           |
| ... [1] [2] [4]                                  |
+--------------------------------------------------+
| Citations                                        |
| [1] Điểm a khoản 2 Điều 173                      |
| [2] Khoản 2 Điều 173                             |
| [4] Khoản 5 Điều 173                             |
+--------------------------------------------------+
| Debug Panel                                      |
| Focus: Điều 173 khoản 2 điểm a                   |
| Timing, selected chunks, organized context       |
+--------------------------------------------------+
```

### Frontend behavior

- Send query to `POST /api/chat`
- Show loading state
- Render answer
- Render citation list
- When user clicks citation `[1]`, highlight corresponding source card
- Debug panel can be collapsed by default

---

## 8. Environment Variables

Create `.env` or `.env.local`:

```env
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama-3.3-70b-versatile
OLLAMA_URL=http://localhost:11434
DEFAULT_PROVIDER=groq
DEFAULT_MAX_CHUNKS=4
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=12345678
NEO4J_DATABASE=criminallegalkg
```

Never hardcode API keys in code.

---

## 9. Important Legal QA Rules

The answer must:

1. Use only retrieved and organized context.
2. Cite every important legal claim.
3. Prefer clause-level evidence over full article evidence.
4. Mention additional penalty if available.
5. Never pretend to replace a lawyer or competent authority.
6. If context is insufficient, say so.

---

## 10. Current Working Evidence Example

For Q02, `collect_context_blhs.py` should select:

```text
[1] CHUNK_BLHS_173_CLAUSE_2_POINT_A
    role=qualifying_circumstance
    citation=Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015

[2] CHUNK_BLHS_173_CLAUSE_2
    role=penalty_clause
    citation=Khoản 2 Điều 173 Bộ luật Hình sự 2015

[3] CHUNK_SEM_PENALTY_FRAME_PENALTY_47817D128C1C3721
    role=penalty_frame
    citation=Khoản 2 Điều 173 Bộ luật Hình sự 2015

[4] CHUNK_BLHS_173_CLAUSE_5
    role=additional_penalty
    citation=Khoản 5 Điều 173 Bộ luật Hình sự 2015
```

For final answer, `[3]` is optional because it is semantic support. `[1]`, `[2]`, and `[4]` are required for this query.

---

## 11. Implementation Prompt for Claude / Copilot

Use this prompt in VS Code:

```text
You are helping me build a runnable Backend + Frontend system for my Vietnamese Criminal Law GraphRAG project.

Read the project context in BLHS_LEGAL_GRAPHRAG_SYSTEM_CONTEXT.md carefully.

Current project already has working retrieval scripts under scripts/retrieval:
- hybrid_retrieve_blhs.py
- graph_grounding_blhs.py
- graph_expansion_blhs.py
- collect_context_blhs.py
- organize_context_blhs.py
- answer_generation_blhs.py

Goal:
Build an end-to-end system that can answer a user question through the full online GraphRAG pipeline and expose it through a FastAPI backend and a React/Next frontend.

Important constraints:
- Do not rewrite working scripts unnecessarily.
- First build a subprocess-based orchestrator: scripts/retrieval/run_online_graphrag_blhs.py
- The orchestrator should create a unique runtime directory per request under data/runtime/{request_id}/
- Save intermediate outputs for debugging.
- Return a final_response.json containing answer, citations, focus_summary, timing, provider, model, and debug outputs.
- Then build FastAPI endpoint POST /api/chat that calls this orchestrator.
- Then build a simple frontend chat UI to call /api/chat and display answer + citations + debug panel.
- Keep code modular and easy to refactor later.
- Use environment variables for GROQ_API_KEY, Neo4j credentials, and defaults.
- Do not hardcode secrets.
- Preserve Vietnamese UTF-8 output.

Step 1:
Inspect current scripts and identify exact CLI arguments required for each.

Step 2:
Implement run_online_graphrag_blhs.py with subprocess calls and timing.

Step 3:
Implement backend FastAPI:
- GET /api/health
- GET /api/models
- POST /api/chat

Step 4:
Implement frontend:
- Chat input
- Answer panel
- Citation panel
- Debug panel

Step 5:
Add README instructions to run:
- backend
- frontend
- end-to-end test query

Before coding, propose the file changes you will make. Then implement them incrementally.
```

---

## 12. Recommended Development Order

### Stage A — Make one CLI pipeline

```text
scripts/retrieval/run_online_graphrag_blhs.py
```

Test:

```powershell
& $PY scripts/retrieval/run_online_graphrag_blhs.py `
  --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" `
  --provider groq `
  --model llama-3.3-70b-versatile `
  --output-json data/runtime/test/final_response.json
```

### Stage B — Wrap with Backend

```powershell
uvicorn backend.app.main:app --reload --port 8000
```

Test:

```powershell
curl -X POST http://localhost:8000/api/chat `
  -H "Content-Type: application/json" `
  -d "{\"query\":\"Trộm cắp có tổ chức thì bị xử lý thế nào?\"}"
```

### Stage C — Build Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:3000
```

---

## 13. Success Criteria

The system is considered working when:

1. User enters a legal question in FE.
2. FE calls BE `/api/chat`.
3. BE runs the full online GraphRAG pipeline.
4. Answer is returned with citations.
5. Citation cards show correct legal basis.
6. Debug panel shows focus, selected chunks, organized context, and timing.
7. Groq answer generation runs under 3 seconds for simple query.
8. No Vietnamese encoding errors in JSON output.
