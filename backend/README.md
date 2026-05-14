# BLHS Legal GraphRAG Backend

FastAPI backend for the Vietnamese Criminal Law GraphRAG system.

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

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