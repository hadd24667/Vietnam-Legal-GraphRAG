# BLHS Legal GraphRAG Backend

FastAPI backend for the Vietnamese Criminal Law GraphRAG system.

## Local setup

Run these commands from the repository root. Neo4j must be running with the legal graph and `Chunk` nodes already imported. The first run downloads the embedding model used by the bundled FAISS index.

```powershell
python -m pip install -r backend/requirements.txt
ollama pull qwen2.5:3b
```

Start Ollama if it is stopped. To prefer the downloaded model, add the following to a local `.env` file in the repository root.

```dotenv
DEFAULT_PROVIDER=ollama
OLLAMA_MODEL=qwen2.5:3b
```

```powershell
python -m uvicorn app.main:app --app-dir backend --env-file .env --host 127.0.0.1 --port 8000
```

## 9Router

In the repository root, set `DEFAULT_PROVIDER=9router` in `.env`. Fill in the `NINE_ROUTER_ENDPOINT` and `NINE_ROUTER_MODEL` fields shown in [`.env.example`](../.env.example). The endpoint can be the base URL ending in `/v1` or the full `/v1/chat/completions` URL. Use the model ID from 9Router, including any provider prefix or combo name. Set `NINE_ROUTER_API_KEY` if your 9Router instance requires a key.

Restart the FastAPI process with `--env-file .env` and reload the frontend. The selector will offer the configured model under `9router`.

## API Endpoints

- `GET /api/health` - Health check
- `GET /api/models` - Available models and providers
- `POST /api/chat` - Execute query

## Environment Variables

- `DEBUG` - Enable debug mode (default: False)
- `CORS_ORIGINS` - Comma-separated CORS origins (default: http://localhost:3000,http://localhost:3001)
- `NEO4J_URI` - Neo4j connection URI
- `NEO4J_USER` - Neo4j username
- `NEO4J_PASSWORD` - Neo4j password
- `NEO4J_DATABASE` - Neo4j database name
- `OLLAMA_URL` - Ollama server URL (default: `http://localhost:11434`)
- `DEFAULT_PROVIDER` - Preferred provider among available models
- `OLLAMA_MODEL` and `GROQ_MODEL` - Preferred models for those providers
- `GROQ_API_KEY` - Enables Groq as a provider

Tội trộm cắp tài sản bị phạt như thế nào?
Điều luật nào quy định tội cướp tài sản?
Tội lừa đảo chiếm đoạt tài sản có mức phạt cao nhất bao nhiêu năm tù?
Hành vi cố ý gây thương tích bị xử lý ra sao?
Tội giết người được quy định tại điều nào?
Người phạm tội đánh bạc có thể bị phạt tiền không?
Tội cướp giật tài sản khác gì với trộm cắp tài sản?
Tội tham ô tài sản áp dụng cho đối tượng nào?
Pháp nhân thương mại có thể phạm tội nào?
Tội nhận hối lộ có hình phạt tử hình không?
