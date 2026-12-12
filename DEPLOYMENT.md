> **Legacy documentation.** This describes the baseline at `04c48f0`. See the [V2 setup](README.md) and [milestone record](v2/MILESTONE.md) for the integrated workspace.

# BLHS Legal GraphRAG - Backend + Frontend Deployment Guide

Complete setup guide for the Vietnamese Criminal Law GraphRAG system with Backend (FastAPI) and Frontend (React/Next.js).

## Architecture Overview

```
Frontend (React/Next.js) ← API Calls → Backend (FastAPI) ← Subprocess → GraphRAG Pipeline
                                                              ↓
                                                        run_online_graphrag_blhs.py
```

---

## Quick Start (Local Development)

### Prerequisites

- Python 3.10+
- Node.js 18+
- npm or yarn

### Step 1: Backend Setup

```bash
# Install Python dependencies
cd backend
pip install -r requirements.txt

# Run the backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The backend will start at `http://localhost:8000`

- API Documentation: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/health`

### Step 2: Frontend Setup

```bash
# In another terminal, install frontend dependencies
cd frontend
npm install

# Run frontend in development mode
npm run dev
```

The frontend will start at `http://localhost:3000`

---

## Docker Deployment

### Using Docker Compose (Recommended)

```bash
# Build and start both services
docker-compose up --build

# Or start with Neo4j
docker-compose --profile with-neo4j up --build
```

Services will be available at:
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- Backend Docs: `http://localhost:8000/docs`
- Neo4j (if enabled): `http://localhost:7474`

### Individual Docker Build

**Backend:**
```bash
docker build -f Dockerfile.backend -t blhs-backend .
docker run -p 8000:8000 \
  -e CORS_ORIGINS="http://localhost:3000" \
  -v $(pwd)/data:/app/data \
  blhs-backend
```

**Frontend:**
```bash
cd frontend
docker build -f Dockerfile -t blhs-frontend .
docker run -p 3000:3000 \
  -e NEXT_PUBLIC_API_URL=http://localhost:8000/api \
  blhs-frontend
```

---

## Environment Configuration

### Backend (.env or environment variables)

```env
DEBUG=False
CORS_ORIGINS=http://localhost:3000,http://localhost:3001
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=12345678
NEO4J_DATABASE=criminallegalkg
DEFAULT_PROVIDER=groq
GROQ_MODEL=llama-3.3-70b-versatile
```

### Frontend (.env.local)

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api
```

---

## API Endpoints

### Health Check

```bash
GET /api/health

Response:
{
  "status": "ok",
  "version": "1.0.0"
}
```

### Get Available Models

```bash
GET /api/models

Response:
{
  "providers": {
    "groq": [
      "llama-3.3-70b-versatile",
      "llama-3.1-8b-instant",
      "mixtral-8x7b-32768"
    ],
    "ollama": [
      "qwen2.5:7b",
      "llama2:7b",
      "mistral:7b"
    ]
  }
}
```

### Chat/Query (Main Endpoint)

```bash
POST /api/chat

Request:
{
  "query": "Trộm cắp có tổ chức thì bị xử lý thế nào?",
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "max_chunks": 4,
  "stream": false,
  "debug": true,
  "temperature": 0.0,
  "max_tokens": 512
}

Response:
{
  "success": true,
  "query": "...",
  "answer": "...",
  "citations": [...],
  "focus_summary": {...},
  "selected_chunks": [...],
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "request_id": "Q_20260514_...",
  "timestamp": "2026-05-14T...",
  "timing": {
    "retrieval_seconds": 0.5,
    "grounding_seconds": 0.3,
    "expansion_seconds": 0.2,
    "collect_context_seconds": 0.1,
    "organize_context_seconds": 0.1,
    "answer_generation_seconds": 0.8,
    "total_seconds": 2.0
  }
}
```

---

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── schemas.py
│   │   ├── routers/
│   │   │   ├── health.py
│   │   │   ├── models.py
│   │   │   └── chat.py
│   │   ├── services/
│   │   │   └── graphrag_service.py
│   │   └── utils/
│   │       ├── paths.py
│   │       └── errors.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx
│   │   │   └── globals.css
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── AppHeader.tsx
│   │   │   │   └── MainContainer.tsx
│   │   │   └── chat/
│   │   │       ├── ChatInput.tsx
│   │   │       ├── AnswerPanel.tsx
│   │   │       ├── CitationPanel.tsx
│   │   │       ├── DebugPanel.tsx
│   │   │       └── ModelSelector.tsx
│   │   ├── services/
│   │   │   └── api.ts
│   │   └── types/
│   │       └── chat.ts
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── next.config.js
│
├── scripts/
│   └── retrieval/
│       └── run_online_graphrag_blhs.py
│
├── docker-compose.yml
├── Dockerfile.backend
├── BLHS_BE_FE_BUILD_CONTEXT.md
└── ...
```

---

## Frontend Features

### Main Components

1. **AppHeader** - Branding and title
2. **ChatInput** - Query input with submit/clear buttons
3. **AnswerPanel** - Display AI-generated answer with citations
4. **CitationPanel** - Show evidence sources
5. **DebugPanel** - Collapsible debug information
6. **ModelSelector** - Select provider and model

### UI Design

- **Color Palette:**
  - Primary Blue: `#4A90E2`
  - Soft Blue: `#DCEEFF`
  - Light Sky: `#EAF6FF`
  - White: `#FFFFFF`
  - Text Primary: `#1F2937`
  - Text Secondary: `#5B6472`

- **Typography:**
  - Modern sans-serif (Inter, Geist)
  - Clear hierarchy
  - Responsive text sizing

- **Layout:**
  - Clean white panels
  - Soft shadows
  - Rounded corners
  - Responsive design

---

## Backend Features

### FastAPI Benefits

- Auto-generated OpenAPI documentation at `/docs`
- Type safety with Pydantic
- CORS support
- Async/await support
- Request/response validation

### Service Layer

`GraphRAGService` wraps the orchestrator:
- Manages subprocess execution
- Handles timeouts
- Parses JSON responses
- Error handling

---

## Troubleshooting

### Backend Issues

**1. "Script not found" error**
- Ensure `scripts/retrieval/run_online_graphrag_blhs.py` exists
- Check project root configuration

**2. CORS error in frontend**
- Verify `CORS_ORIGINS` in backend config
- Ensure frontend URL is included

**3. Pipeline timeout**
- Increase `PIPELINE_STEP_TIMEOUT` in environment
- Check Neo4j connection

### Frontend Issues

**1. "API not available" error**
- Verify backend is running on port 8000
- Check `NEXT_PUBLIC_API_URL` environment variable

**2. Models not loading**
- Ensure `/api/models` endpoint responds
- Check backend logs

**3. Styling looks broken**
- Run `npm install` to ensure Tailwind is installed
- Rebuild with `npm run build`

---

## Performance Optimization

### Backend

- Subprocess pooling for concurrent requests (future)
- Caching orchestrator results
- Async/await for I/O operations

### Frontend

- Code splitting with Next.js
- Lazy loading of components
- Image optimization
- CSS minification in production

---

## Security Considerations

1. **API Authentication** (TODO)
   - Add JWT or API key auth
   - Rate limiting

2. **Input Validation**
   - Pydantic validates all inputs
   - XSS protection in frontend

3. **CORS Configuration**
   - Restrict to known origins in production
   - Don't use wildcard "*"

4. **Environment Variables**
   - Never commit secrets
   - Use .env files locally
   - Use Docker secrets in production

---

## Production Deployment

### Using Uvicorn + Gunicorn (Backend)

```bash
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000
```

### Using Vercel (Frontend)

```bash
vercel deploy
```

### Using AWS / GCP / Azure

See respective platform documentation.

---

## Testing

### Backend (TODO)

```bash
pip install pytest
pytest backend/tests/
```

### Frontend (TODO)

```bash
npm test
```

---

## Next Steps

1. **Add Authentication**
   - JWT tokens
   - API key management

2. **Add Caching**
   - Redis for query caching
   - Response caching

3. **Monitoring**
   - Sentry for error tracking
   - Prometheus metrics
   - Logging aggregation

4. **Testing**
   - Unit tests
   - Integration tests
   - E2E tests

5. **UI Polish**
   - Dark mode support
   - Mobile optimization
   - Accessibility improvements

---

## Support & Documentation

- OpenAPI Docs: `http://localhost:8000/docs`
- Frontend README: `frontend/README.md`
- Backend README: `backend/README.md`
- Context: `md/BLHS_BE_FE_BUILD_CONTEXT.md`

---

## License

[Your License Here]
