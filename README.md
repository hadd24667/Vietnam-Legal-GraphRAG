# BLHS Legal GraphRAG V2

Giao diện tra cứu và API V2 chạy cùng địa chỉ [http://127.0.0.1:8102](http://127.0.0.1:8102). Chạy từ thư mục gốc của nhánh `codex/evidence-first-v2`. Bản này dùng văn bản hợp nhất 135/VBHN-VPQH năm 2025 và không cần dịch vụ Neo4j. Kết quả chỉ phục vụ tra cứu theo bản đã chọn.

### Lần đầu cài đặt

Dùng Python 3.10 và Node.js 22. Phần chuẩn bị tải hai PDF chính thức cùng mô hình BGE-M3 và lập chỉ mục trên CPU. Nếu đã có dữ liệu trong bộ nhớ đệm, chương trình kiểm tra lại các tệp.

```powershell
python -m pip install -r research/requirements.txt
python -m v2 --prepare
Push-Location frontend
npm.cmd ci
npm.cmd run build:v2
Pop-Location
python -m v2
```

### Những lần chạy sau

Chạy `python -m v2` trong cùng môi trường Python. Sau khi sửa giao diện, chạy lại `npm.cmd run build:v2` trong `frontend` rồi khởi động lại V2. Trong phần **Cài đặt**, chọn mô hình hoặc **Tra cứu tại máy** để đọc văn bản mà không gửi câu hỏi cho nhà cung cấp. Chọn **Tự động**, **Chỉ tìm theo câu hỏi** hoặc **Theo dẫn chiếu** để thay đổi cách chọn căn cứ.

Xem [kiến trúc, cấu hình 9Router và kiểm thử V2](v2/README.md) và [kết quả nghiên cứu](research/README.md). Các hướng dẫn từ đây trở xuống mô tả hệ thống gốc dùng để so sánh. Để tái hiện giao diện gốc, dùng bản `main` ở `04c48f0`.

---

# Hướng dẫn chạy hệ thống gốc BLHS GraphRAG

Mặc định hướng dẫn dùng **Windows PowerShell** và chạy từ repo root:

```powershell
cd D:\3thSs2\DeepLearning\LegalGraphRAGPrj\criminal_law_full_crawler
```

Nếu đã có dữ liệu, chỉ mục và đồ thị Neo4j, xem [cách chạy backend](backend/README.md) và [frontend](frontend/README.md) để mở giao diện hỏi đáp ngay.

## 1. Yêu cầu hệ thống

Cần cài trước:

- Python 3.10 hoặc 3.11. Khuyến nghị dùng Conda/Miniconda.
- Node.js 18+ và npm.
- Docker Desktop, nếu muốn chạy Neo4j bằng Docker.
- Trình duyệt web để tải HTML từ Thư Viện Pháp Luật.
- Groq API key nếu chạy provider `groq`; hoặc Ollama nếu chạy local provider `ollama`.

Kiểm tra nhanh:

```powershell
python --version
node --version
npm --version
docker --version
```

## 2. Tạo Python environment và cài thư viện

Khuyến nghị dùng Conda:

```powershell
conda create -n blhs-graphrag python=3.10 -y
conda activate blhs-graphrag
```

Cài dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python -m pip install beautifulsoup4 tqdm jupyter nbconvert ipykernel
```

Nếu `faiss-cpu` lỗi trên Windows, có 2 cách:

- Chạy pipeline FAISS trong Google Colab bằng notebook `scripts/embedding/build_blhs_faiss_index.ipynb`.
- Hoặc tạo env khác và cài lại `numpy/faiss-cpu` theo version tương thích.

## 3. Tải file HTML BLHS 2015

Nguồn:

```text
https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Bo-luat-hinh-su-2015-296661.aspx
```

Tạo thư mục raw:

```powershell
New-Item -ItemType Directory -Force -Path data\raw | Out-Null
```

Cách khuyến nghị:

1. Mở URL trên bằng trình duyệt.
2. Chờ trang load đầy đủ nội dung.
3. Save Page As / Lưu trang thành file HTML.
4. Đổi tên file thành:

```text
data/raw/blhs_2015.html
```

Có thể thử tải bằng PowerShell, nhưng website có thể chặn hoặc trả HTML không đầy đủ:

```powershell
Invoke-WebRequest `
  -Uri "https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Bo-luat-hinh-su-2015-296661.aspx" `
  -OutFile data\raw\blhs_2015.html `
  -Headers @{ "User-Agent" = "Mozilla/5.0" }
```

Kiểm tra file tồn tại:

```powershell
Test-Path data\raw\blhs_2015.html
```

## 4. Offline phase: clean HTML và parse văn bản

### 4.1 Trường hợp chạy đầy đủ từ file HTML

Nếu bạn muốn chạy lại toàn bộ pipeline từ HTML gốc, hãy chạy bước clean HTML trước:

```powershell
python scripts\clean\clean_html.py
```

Output cần có:

```text
data/processed/blhs_full_text.txt
```

Bước này có nhiệm vụ đọc `data/raw/blhs_2015.html`, loại bỏ phần nhiễu HTML, chuẩn hóa nội dung và sinh ra file text sạch để các script parse phía sau sử dụng.

### 4.2 File TXT trong GitHub

Repo GitHub đã có sẵn file:

```text
data/processed/blhs_full_text.txt
```

**Có thể bỏ qua bước clean HTML** và chạy trực tiếp từ bước `parse_structure.py`.

Kiểm tra nhanh file TXT đã tồn tại chưa:

```powershell
Test-Path data\processed\blhs_full_text.txt
```

Nếu lệnh trên trả về `True`, bạn có thể chạy luôn:

```powershell
python scripts\extraction\parse_structure.py
```

Lưu ý: chỉ bỏ qua `clean_html.py` khi file `data/processed/blhs_full_text.txt` đã đúng, đủ nội dung và cùng format mà các script parse đang kỳ vọng. Nếu file TXT bị thiếu, sai encoding hoặc không phải nội dung BLHS đã clean, hãy chạy lại từ HTML.

### 4.3 Parse cấu trúc cấp cao

```powershell
python scripts\extraction\parse_structure.py
```

Output:

```text
data/processed/structure/law_parts.jsonl
data/processed/structure/law_chapters.jsonl
data/processed/structure/law_sections.jsonl
data/processed/structure/law_subsections.jsonl
data/processed/structure/law_high_level_structure.jsonl
```

### 4.4 Parse điều/khoản/điểm

```powershell
python scripts\extraction\parse_articles_clauses_points.py
```

Output:

```text
data/processed/detail/law_articles.jsonl
data/processed/detail/law_clauses.jsonl
data/processed/detail/law_points.jsonl
```

## 5. Offline phase: classify và extract legal entities

Classify điều luật:

```powershell
python scripts\extraction\classify_article.py
```

Output:

```text
data/processed/detail/law_articles_classified.jsonl
data/processed/detail/article_classification_cache_ollama.json
```

Nếu không chạy Ollama, script vẫn có rule-based classification cho nhiều điều, nhưng chất lượng có thể kém hơn. Nếu muốn dùng Ollama:

```powershell
ollama serve
ollama pull qwen2.5:7b
```

Merge classification vào article records:

```powershell
python scripts\extraction\merge_article_type.py
```

Script merge tạo file:

```text
data/processed/detail/law_articles_merged.jsonl
```

Quan trọng: các script tiếp theo và `build_full_kg.py` đọc mặc định `law_articles.jsonl`, nên copy file merged để thay article input đã có `article_type`:

```powershell
Copy-Item data\processed\detail\law_articles_merged.jsonl data\processed\detail\law_articles.jsonl -Force
```

Extract crime nodes/edges:

```powershell
python scripts\extraction\extract_crimes.py
```

Output:

```text
data/processed/detail/crime/crime_nodes.jsonl
data/processed/detail/crime/crime_edges.jsonl
data/processed/detail/crime/law_articles_with_crimes.jsonl
```

Extract penalty nodes/edges:

```powershell
python scripts\extraction\extract_penalty.py
```

Output:

```text
data/processed/detail/penalty/law_clauses_with_penalties.jsonl
data/processed/detail/penalty/law_points_with_penalties.jsonl
data/processed/detail/penalty/penalty_nodes.jsonl
data/processed/detail/penalty/penalty_edges.jsonl
data/processed/detail/penalty/penalty_review_suspects.jsonl
```

Extract circumstances:

```powershell
python scripts\extraction\extract_circumstances.py
```

Output:

```text
data/processed/detail/circumstance/circumstance_nodes.jsonl
data/processed/detail/circumstance/circumstance_edges.jsonl
data/processed/detail/circumstance/clause_circumstance_edges.jsonl
data/processed/detail/circumstance/penalty_circumstance_edges.jsonl
data/processed/detail/circumstance/law_points_with_circumstances.jsonl
```

## 6. Build KG JSONL

Build full KG từ các file đã extract:

```powershell
python scripts\graph\build_full_kg.py
```

Output:

```text
data/kg/kg_nodes.jsonl
data/kg/kg_edges.jsonl
data/kg/kg_validation_report.json
```

Kiểm tra nhanh:

```powershell
Get-Item data\kg\kg_nodes.jsonl, data\kg\kg_edges.jsonl
```

## 7. Chạy Neo4j

Cách dễ nhất là dùng Docker Compose profile `with-neo4j`:

```powershell
docker compose --profile with-neo4j up -d neo4j
```

Mở Neo4j Browser:

```text
http://localhost:7474
```

Đăng nhập:

```text
user: neo4j
password: 12345678
```

Nếu dùng Docker Neo4j community mặc định, hãy dùng database `neo4j` cho tất cả lệnh bên dưới. Nếu dùng Neo4j Desktop/Enterprise và đã tạo database `criminallegalkg`, có thể thay `neo4j` bằng `criminallegalkg`, nhưng phải nhất quán ở tất cả CLI và backend env.

Đặt env cho session hiện tại:

```powershell
$env:NEO4J_URI="bolt://localhost:7687"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD="12345678"
$env:NEO4J_DATABASE="neo4j"
```

## 8. Import KG vào Neo4j

Dry-run trước:

```powershell
python scripts\graph\import_kg_to_neo4j.py `
  --nodes data\kg\kg_nodes.jsonl `
  --edges data\kg\kg_edges.jsonl `
  --password 12345678 `
  --database neo4j `
  --dry-run
```

Nếu validation OK, import thật:

```powershell
python scripts\graph\import_kg_to_neo4j.py `
  --nodes data\kg\kg_nodes.jsonl `
  --edges data\kg\kg_edges.jsonl `
  --password 12345678 `
  --database neo4j `
  --clear
```

Output report:

```text
data/kg/neo4j_import_report.json
```

## 9. Build chunk layer từ Neo4j

Build chunk store, chunk metadata, chunk-KG edges:

```powershell
python scripts\retrieval\build_blhs_chunks.py `
  --neo4j-uri bolt://localhost:7687 `
  --neo4j-user neo4j `
  --neo4j-password 12345678 `
  --neo4j-database neo4j `
  --out-dir data\processed\chunks `
  --include-semantic `
  --write-by-type
```

Output:

```text
data/processed/chunks/blhs_chunks_all.jsonl
data/processed/chunks/blhs_chunk_nodes.jsonl
data/processed/chunks/blhs_chunk_edges.jsonl
data/processed/chunks/by_type/*.jsonl
```

Nếu script kết thúc với validation warning nhưng vẫn ghi file, đọc `data/processed/chunks/blhs_chunk_build_summary.json` để xem chi tiết.

Import Chunk metadata vào Neo4j:

```powershell
python scripts\retrieval\import_blhs_chunk_metadata_to_neo4j.py `
  --neo4j-uri bolt://localhost:7687 `
  --neo4j-user neo4j `
  --neo4j-password 12345678 `
  --neo4j-database neo4j `
  --chunk-nodes data\processed\chunks\blhs_chunk_nodes.jsonl `
  --chunk-edges data\processed\chunks\blhs_chunk_edges.jsonl `
  --clear-existing
```

## 10. Build BM25 index

```powershell
python scripts\retrieval\build_blhs_bm25_index.py `
  --input data\processed\chunks\blhs_chunks_all.jsonl `
  --output-dir data\indexes\bm25 `
  --test-query "Trộm cắp có tổ chức bị phạt bao nhiêu năm?" `
  --test-top-k 10
```

Output:

```text
data/indexes/bm25/blhs_bm25.pkl
data/indexes/bm25/blhs_bm25_mapping.json
```

## 11. Build FAISS dense index

Project hiện có notebook:

```text
scripts/embedding/build_blhs_faiss_index.ipynb
```

Cách 1: chạy local bằng Jupyter:

```powershell
jupyter notebook scripts\embedding\build_blhs_faiss_index.ipynb
```

Trong notebook, sửa cell config:

```python
PROJECT_DIR = Path(r'D:\3thSs2\DeepLearning\LegalGraphRAGPrj\criminal_law_full_crawler')
INPUT_PATH = PROJECT_DIR / 'data/processed/chunks/blhs_chunks_all.jsonl'
OUTPUT_DIR = PROJECT_DIR / 'data/indexes/faiss'
MODEL_NAME = 'BAAI/bge-m3'
```

Sau đó chạy all cells.

Cách 2: chạy bằng nbconvert sau khi đã sửa `PROJECT_DIR` trong notebook:

```powershell
jupyter nbconvert `
  --to notebook `
  --execute scripts\embedding\build_blhs_faiss_index.ipynb `
  --inplace
```

Output:

```text
data/indexes/faiss/blhs_faiss.index
data/indexes/faiss/blhs_faiss_mapping.json
```

Nếu máy local không có GPU, bước này có thể lâu. Google Colab/T4 sẽ dễ chạy hơn.

## 12. Test hybrid retrieval

```powershell
python scripts\retrieval\hybrid_retrieve_blhs.py `
  --query "Trộm cắp có tổ chức bị phạt bao nhiêu năm?" `
  --chunks data\processed\chunks\blhs_chunks_all.jsonl `
  --bm25-index data\indexes\bm25\blhs_bm25.pkl `
  --bm25-mapping data\indexes\bm25\blhs_bm25_mapping.json `
  --faiss-index data\indexes\faiss\blhs_faiss.index `
  --faiss-mapping data\indexes\faiss\blhs_faiss_mapping.json `
  --device cpu `
  --show-intermediate `
  --output-json data\runtime\test_retrieval.json
```

Kết quả đúng kỳ vọng là top chunks có liên quan đến Điều 173, khoản 2, điểm a, hoặc penalty frame của khoản 2.

## 13. Test online GraphRAG bằng CLI

Nếu dùng Groq:

```powershell
$env:GROQ_API_KEY="gsk_your_key_here"
```

Chạy end-to-end:

```powershell
python scripts\retrieval\run_online_graphrag_blhs.py `
  --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" `
  --provider groq `
  --model llama-3.3-70b-versatile `
  --max-chunks 4 `
  --neo4j-uri bolt://localhost:7687 `
  --neo4j-user neo4j `
  --neo4j-password 12345678 `
  --neo4j-database neo4j `
  --debug `
  --output-json data\runtime\test_final_response.json
```

Nếu dùng Ollama:

```powershell
ollama serve
ollama pull qwen2.5:7b
python scripts\retrieval\run_online_graphrag_blhs.py `
  --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" `
  --provider ollama `
  --model qwen2.5:7b `
  --max-chunks 4 `
  --neo4j-database neo4j `
  --debug
```

## 14. Chạy backend FastAPI

Từ repo root:

```powershell
$env:NEO4J_URI="bolt://localhost:7687"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD="12345678"
$env:NEO4J_DATABASE="neo4j"
$env:GROQ_API_KEY="gsk_your_key_here"
```

Chạy backend từ thư mục `backend`, nhưng cần thêm repo root vào `PYTHONPATH` để import được package `scripts`:

```powershell
cd backend
$env:PYTHONPATH=".."
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Kiểm tra:

```text
http://localhost:8000/docs
http://localhost:8000/api/health
```

Nếu backend startup chậm, lý do là service load BM25, FAISS, sentence-transformer model và kết nối Neo4j một lần lúc khởi động.

## 15. Chạy frontend Next.js

Mở terminal mới:

```powershell
cd D:\3thSs2\DeepLearning\LegalGraphRAGPrj\criminal_law_full_crawler\frontend
npm install
$env:NEXT_PUBLIC_API_URL="http://localhost:8000/api"
npm run dev
```

Mở:

```text
http://localhost:3000
```

Nếu gặp lỗi `.next\static\chunks\webpack.js` trên Windows, dừng server bằng `Ctrl+C`, xóa cache:

```powershell
Remove-Item -Recurse -Force .next
npm run dev
```

## 16. Chạy evaluation retrieval

Nếu muốn chạy bộ so sánh retrieval:

```powershell
python scripts\evaluation\compare_lexical_retrieval.py `
  --chunks data\processed\chunks\blhs_chunks_all.jsonl `
  --questions data\eval\retrieval_questions.jsonl `
  --output-json data\eval\results\lexical_comparison.json `
  --output-csv data\eval\results\lexical_comparison.csv
```

Fusion BM25 + FAISS:

```powershell
python scripts\evaluation\compare_fusion_methods.py `
  --chunks data\processed\chunks\blhs_chunks_all.jsonl `
  --questions data\eval\retrieval_questions.jsonl `
  --bm25-index data\indexes\bm25\blhs_bm25.pkl `
  --faiss-index data\indexes\faiss\blhs_faiss.index `
  --embedding-model BAAI/bge-m3 `
  --output-json data\eval\results\fusion_comparison.json `
  --output-csv data\eval\results\fusion_comparison.csv
```

## 17. Artifact checklist

Sau khi chạy đầy đủ, các file/chức năng chính cần có:

```text
data/raw/blhs_2015.html
data/processed/blhs_full_text.txt
data/processed/detail/law_articles.jsonl
data/processed/detail/law_clauses.jsonl
data/processed/detail/law_points.jsonl
data/processed/detail/crime/crime_nodes.jsonl
data/processed/detail/penalty/penalty_nodes.jsonl
data/processed/detail/circumstance/circumstance_nodes.jsonl
data/kg/kg_nodes.jsonl
data/kg/kg_edges.jsonl
data/processed/chunks/blhs_chunks_all.jsonl
data/processed/chunks/blhs_chunk_nodes.jsonl
data/processed/chunks/blhs_chunk_edges.jsonl
data/indexes/bm25/blhs_bm25.pkl
data/indexes/bm25/blhs_bm25_mapping.json
data/indexes/faiss/blhs_faiss.index
data/indexes/faiss/blhs_faiss_mapping.json
```

Neo4j cần có labels:

```cypher
MATCH (n) RETURN labels(n) AS labels, count(*) AS count ORDER BY count DESC;
```

Và Chunk edges:

```cypher
MATCH (:Chunk)-[r:REPRESENTS|MENTIONS]->() RETURN type(r), count(*);
```

## 18. Lỗi thường gặp

### `clean_html.py` báo không tìm thấy anchor `dieu_1`

File HTML tải về không phải trang đầy đủ hoặc trang bị chặn. Hãy tải bằng trình duyệt và Save Page As lại thành `data/raw/blhs_2015.html`.

Nếu repo đã có sẵn `data/processed/blhs_full_text.txt` và bạn chỉ muốn tiếp tục pipeline từ dữ liệu đã clean, có thể bỏ qua `clean_html.py` và chạy từ:

```powershell
python scripts\extraction\parse_structure.py
```

### `ModuleNotFoundError: bs4`

Chạy:

```powershell
python -m pip install beautifulsoup4
```

### Neo4j import không thấy database `criminallegalkg`

Nếu dùng Docker Neo4j community, dùng `--database neo4j` và set:

```powershell
$env:NEO4J_DATABASE="neo4j"
```

Chỉ dùng `criminallegalkg` nếu bạn đã tạo database này trong Neo4j Desktop/Enterprise.

### Backend không import được `scripts`

Khi chạy backend từ thư mục `backend`, cần:

```powershell
$env:PYTHONPATH=".."
```

### Backend lỗi missing Groq API key

Set:

```powershell
$env:GROQ_API_KEY="gsk_your_key_here"
```

### FAISS/numpy lỗi trên Windows

Đây là lỗi môi trường Python/NumPy/FAISS, không phải lỗi pipeline. Khuyến nghị build FAISS index trên Colab hoặc tạo lại Conda env sạch.

### Next.js lỗi `.next`

Dừng dev server, xóa cache:

```powershell
cd frontend
Remove-Item -Recurse -Force .next
npm run dev
```
