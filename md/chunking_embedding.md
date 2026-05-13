# Pipeline Chunking & Embedding cho BLHS GraphRAG

> Mục tiêu của tài liệu này là chuẩn hóa cách xây dựng **chunk layer** và **embedding layer** cho hệ thống GraphRAG Bộ luật Hình sự Việt Nam (BLHS), theo hướng **hybrid storage**: Knowledge Graph lưu cấu trúc/quan hệ pháp lý và chunk metadata nhẹ; Vector/BM25 store lưu full text chunk và embedding.

---

## 0. Bối cảnh hiện tại

KG core của BLHS đã sẵn sàng cho tầng reasoning pháp lý:

```text
LegalCode / Part / Chapter / LawArticle / Clause / Point
Crime / PenaltyType / PenaltyFrame / AdditionalPenalty
QualifyingCircumstance / SentencingCircumstance
```

Các validation quan trọng đã đạt:

```text
QualifyingCircumstance có Point nguồn
QualifyingCircumstance có Clause cha
QualifyingCircumstance có PenaltyFrame áp dụng
Không có Point tạo PenaltyFrame trực tiếp
Không có APPLIES_WHEN sai target
SentencingCircumstance không bị dùng như tình tiết định khung
```

Vì vậy bước tiếp theo không phải build lại KG core, mà là xây dựng tầng:

```text
Chunk metadata + Chunk store + BM25 index + Vector index + Graph grounding
```

---

## 1. Nguyên tắc thiết kế mới

### 1.1 Không lưu toàn bộ text dài trong KG

Trong kiến trúc GraphRAG hiện đại, không nên nhét toàn bộ văn bản chunk dài vào Neo4j như một thuộc tính lớn của node.

Thiết kế khuyến nghị:

```text
Neo4j / Knowledge Graph
- Legal nodes
- Semantic nodes
- Relationship
- Chunk metadata nhẹ
- Link Chunk -> KG nodes

Chunk Store / JSONL / SQLite / Document Store
- full chunk text
- embedding_text
- metadata đầy đủ

Vector DB / FAISS / Chroma
- vector embedding
- chunk_id mapping

BM25 Store
- tokenized text
- chunk_id mapping
```

### 1.2 Chunk node trong KG chỉ là cầu nối nhẹ

Trong Neo4j, `Chunk` nên là node nhẹ để phục vụ graph traversal:

```cypher
(:Chunk {
  chunk_id,
  chunk_type,
  source_id,
  article_no,
  clause_no,
  point_no,
  citation_label
})
```

Không bắt buộc lưu `text` trong Neo4j. Nếu cần debug nhanh, có thể lưu thêm `text_preview` ngắn, ví dụ 200-300 ký tự, nhưng không lưu full text dài.

### 1.3 Full text và embedding nằm ngoài KG

Full text nên nằm trong file/chunk store:

```json
{
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
  "text": "Khoản 2 Điều 173. Phạm tội thuộc một trong các trường hợp sau đây...",
  "embedding_text": "Khoản 2 Điều 173 Bộ luật Hình sự 2015. Tội trộm cắp tài sản...",
  "metadata": {
    "article_no": "173",
    "clause_no": "2",
    "chunk_type": "clause",
    "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
  }
}
```

Vector index chỉ cần map:

```text
vector_id -> chunk_id
```

BM25 index cũng chỉ cần map:

```text
bm25_doc_id -> chunk_id
```

---

## 2. Vai trò của từng tầng lưu trữ

| Thành phần | Lưu gì | Vai trò |
|---|---|---|
| Neo4j / KG | legal nodes, semantic nodes, edges, chunk metadata | reasoning, graph expansion, legal traversal |
| Chunk Store | full text chunk, embedding_text, metadata đầy đủ | nguồn evidence đầy đủ cho LLM |
| FAISS / Chroma | embedding vector + chunk_id mapping | semantic retrieval |
| BM25 index | tokenized text + chunk_id mapping | lexical retrieval theo từ khóa pháp lý |

Tóm tắt:

```text
KG = bản đồ tri thức
Chunk Store = nội dung chi tiết
Vector DB = truy xuất ngữ nghĩa
BM25 = truy xuất từ khóa
Chunk node = cầu nối giữa retrieval và graph
```

---

## 3. Pipeline tổng thể

```text
Validated BLHS KG Core
    ↓
Export canonical legal units từ Neo4j
    ↓
Build canonical chunks theo Article / Clause / Point / Semantic summary
    ↓
Lưu full chunks vào Chunk Store JSONL
    ↓
Tạo Chunk metadata nodes cho Neo4j
    ↓
Tạo REPRESENTS / MENTIONS edges
    ↓
Import Chunk metadata + edges vào Neo4j
    ↓
Build BM25 index từ chunk text
    ↓
Build FAISS/Chroma index từ embedding_text
    ↓
Test hybrid retrieval
    ↓
Seed chunk_id -> KG grounding -> graph expansion
```

---

## 4. Output chuẩn

```text
data/processed/chunks/
    blhs_chunks_all.jsonl              # full text + embedding_text + metadata
    blhs_chunk_nodes.jsonl             # metadata nhẹ cho Neo4j
    blhs_chunk_edges.jsonl             # REPRESENTS / MENTIONS edges

# optional, nếu muốn tách theo loại
data/processed/chunks/by_type/
    blhs_article_chunks.jsonl
    blhs_clause_chunks.jsonl
    blhs_point_chunks.jsonl
    blhs_semantic_chunks.jsonl

data/indexes/bm25/
    blhs_bm25.pkl
    blhs_bm25_mapping.json

data/indexes/faiss/
    blhs_faiss.index
    blhs_faiss_mapping.json

data/eval/
    blhs_retrieval_test_queries.jsonl
```

---

## 5. Cấu trúc `blhs_chunks_all.jsonl`

Đây là file lưu **full text** và được dùng để build BM25/FAISS.

```json
{
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
  "chunk_type": "clause",
  "source_id": "BLHS_DIEU_173_KHOAN_2",
  "represents_type": "Clause",
  "article_no": "173",
  "clause_no": "2",
  "point_no": null,
  "title": "Khoản 2 Điều 173",
  "text": "Khoản 2 Điều 173. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm: ...",
  "embedding_text": "Khoản 2 Điều 173 Bộ luật Hình sự 2015. Tội trộm cắp tài sản. Nội dung: Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm... Loại nội dung: khung hình phạt và tình tiết định khung.",
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015",
  "metadata": {
    "law_code": "BLHS_2015",
    "article_no": "173",
    "clause_no": "2",
    "point_no": null,
    "chunk_type": "clause"
  }
}
```

---

## 6. Cấu trúc `blhs_chunk_nodes.jsonl`

Đây là file import vào Neo4j. Chỉ lưu metadata nhẹ.

```json
{
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
  "chunk_type": "clause",
  "source_id": "BLHS_DIEU_173_KHOAN_2",
  "article_no": "173",
  "clause_no": "2",
  "point_no": null,
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015",
  "text_preview": "Khoản 2 Điều 173. Phạm tội thuộc một trong các trường hợp sau đây..."
}
```

Ghi chú:

```text
text_preview là optional.
Không dùng text_preview để build context cuối cùng cho LLM.
Full text luôn lấy từ blhs_chunks_all.jsonl hoặc document store.
```

---

## 7. Cấu trúc `blhs_chunk_edges.jsonl`

File này tạo cầu nối giữa chunk và KG.

### 7.1 REPRESENTS

Dùng khi chunk là đơn vị văn bản canonical đại diện cho node.

```json
{
  "source_id": "CHUNK_BLHS_173_CLAUSE_2",
  "source_type": "Chunk",
  "relation_type": "REPRESENTS",
  "target_id": "BLHS_DIEU_173_KHOAN_2",
  "target_type": "Clause"
}
```

### 7.2 MENTIONS

Dùng khi chunk nhắc đến hoặc support semantic node.

```json
{
  "source_id": "CHUNK_BLHS_173_CLAUSE_2",
  "source_type": "Chunk",
  "relation_type": "MENTIONS",
  "target_id": "PENALTY_FRAME_BLHS_173_2_1",
  "target_type": "PenaltyFrame"
}
```

```json
{
  "source_id": "CHUNK_BLHS_173_POINT_A",
  "source_type": "Chunk",
  "relation_type": "MENTIONS",
  "target_id": "QUAL_CIRC_BLHS_173_2_A",
  "target_type": "QualifyingCircumstance"
}
```

---

## 8. Chunk types cần tạo

### 8.1 Article chunk

Đại diện cho toàn bộ điều luật.

```json
{
  "chunk_id": "CHUNK_BLHS_173_ARTICLE",
  "chunk_type": "article",
  "source_id": "BLHS_DIEU_173",
  "represents_type": "LawArticle",
  "article_no": "173",
  "clause_no": null,
  "point_no": null,
  "title": "Điều 173. Tội trộm cắp tài sản",
  "text": "Điều 173. Tội trộm cắp tài sản ...",
  "embedding_text": "Điều 173 Bộ luật Hình sự 2015. Tội trộm cắp tài sản. Nội dung đầy đủ của điều luật...",
  "citation_label": "Điều 173 Bộ luật Hình sự 2015"
}
```

Dùng cho câu hỏi tổng quát:

```text
Tội trộm cắp tài sản là gì?
Điều 173 quy định gì?
```

### 8.2 Clause chunk

Đại diện cho từng khoản.

```json
{
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
  "chunk_type": "clause",
  "source_id": "BLHS_DIEU_173_KHOAN_2",
  "represents_type": "Clause",
  "article_no": "173",
  "clause_no": "2",
  "point_no": null,
  "title": "Khoản 2 Điều 173",
  "text": "Khoản 2 Điều 173. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm: ...",
  "embedding_text": "Khoản 2 Điều 173 Bộ luật Hình sự 2015. Tội trộm cắp tài sản. Đây là khung hình phạt từ 02 năm đến 07 năm tù, áp dụng khi có các tình tiết định khung thuộc khoản 2.",
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

Dùng cho câu hỏi:

```text
Trộm cắp có tổ chức bị phạt bao nhiêu năm?
Khoản 2 Điều 173 quy định gì?
```

### 8.3 Point chunk

Đại diện cho từng điểm.

```json
{
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2_POINT_A",
  "chunk_type": "point",
  "source_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
  "represents_type": "Point",
  "article_no": "173",
  "clause_no": "2",
  "point_no": "a",
  "title": "Điểm a khoản 2 Điều 173",
  "text": "Điểm a khoản 2 Điều 173. Có tổ chức;",
  "embedding_text": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015 quy định tình tiết định khung: Có tổ chức. Tình tiết này thuộc khoản 2 Điều 173 về tội trộm cắp tài sản.",
  "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

Dùng cho câu hỏi:

```text
Có tổ chức là tình tiết gì?
Điểm a khoản 2 Điều 173 nghĩa là gì?
```

### 8.4 Semantic chunk

Semantic chunk là chunk tổng hợp từ KG để tăng khả năng retrieval tự nhiên. Nó không thay thế legal text gốc.

Ví dụ cho `Crime`:

```json
{
  "chunk_id": "CHUNK_SEM_CRIME_BLHS_173",
  "chunk_type": "semantic_crime",
  "source_id": "CRIME_BLHS_173",
  "represents_type": "Crime",
  "article_no": "173",
  "clause_no": null,
  "point_no": null,
  "title": "Tội trộm cắp tài sản",
  "text": "Tội trộm cắp tài sản được quy định tại Điều 173 Bộ luật Hình sự 2015. Điều luật gồm các khung hình phạt chính và hình phạt bổ sung tùy theo giá trị tài sản, tình tiết định khung và mức độ nguy hiểm của hành vi.",
  "embedding_text": "Tội trộm cắp tài sản. Điều 173 Bộ luật Hình sự 2015. Hỏi về hình phạt, khung hình phạt, tình tiết định khung, có tổ chức, chuyên nghiệp, giá trị tài sản chiếm đoạt.",
  "citation_label": "Điều 173 Bộ luật Hình sự 2015"
}
```

Ví dụ cho `PenaltyFrame`:

```json
{
  "chunk_id": "CHUNK_SEM_PENALTY_FRAME_BLHS_173_2_1",
  "chunk_type": "semantic_penalty_frame",
  "source_id": "PENALTY_FRAME_BLHS_173_2_1",
  "represents_type": "PenaltyFrame",
  "article_no": "173",
  "clause_no": "2",
  "point_no": null,
  "title": "Khung hình phạt khoản 2 Điều 173",
  "text": "Khoản 2 Điều 173 quy định khung hình phạt tù từ 02 năm đến 07 năm, áp dụng khi có một trong các tình tiết định khung thuộc khoản này.",
  "embedding_text": "Khung hình phạt khoản 2 Điều 173. Phạt tù từ 02 năm đến 07 năm. Áp dụng cho tội trộm cắp tài sản khi có tình tiết định khung như có tổ chức, có tính chất chuyên nghiệp hoặc các tình tiết khác thuộc khoản 2.",
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

---

## 9. Quy tắc tạo text cho embedding

Không nên embedding text quá ngắn hoặc thiếu ngữ cảnh.

### 9.1 Công thức chung

```text
embedding_text = citation_label + title + legal context + original text + semantic hints
```

### 9.2 Article chunk

```text
Điều {article_no} Bộ luật Hình sự 2015. {article_title}. Nội dung: {article_text}
```

### 9.3 Clause chunk

```text
Khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015. {crime_name nếu có}. Nội dung: {clause_text}. Loại nội dung: {clause_role nếu có}.
```

### 9.4 Point chunk

```text
Điểm {point_no} khoản {clause_no} Điều {article_no} Bộ luật Hình sự 2015. Nội dung: {point_text}. Vai trò pháp lý: {point_role hoặc circumstance type nếu có}.
```

### 9.5 Semantic chunk

```text
Tên entity + citation + mô tả ngắn + các từ khóa truy vấn tự nhiên liên quan.
```

---

## 10. Script đề xuất

```text
scripts/
└── retrieval/
    ├── build_blhs_chunks.py
    ├── import_blhs_chunk_metadata_to_neo4j.py
    ├── build_blhs_bm25_index.py
    ├── build_blhs_faiss_index.py
    ├── hybrid_retrieve_blhs.py
    ├── graph_grounding_blhs.py
    ├── validate_blhs_chunk_layer.py
    └── test_blhs_retrieval.py
```

Lưu ý đặt tên thống nhất là `blhs`, không dùng `blhsc` để tránh sai typo.

---

## 11. Step 1 — Export legal units từ Neo4j

Export các node cần tạo chunk/link:

```text
LawArticle
Clause
Point
Crime
PenaltyFrame
AdditionalPenalty
QualifyingCircumstance
SentencingCircumstance
LegalRule
Condition
JudicialMeasure
```

### 11.1 Export LawArticle

```cypher
MATCH (a:LawArticle)
RETURN a.article_id AS id,
       "LawArticle" AS node_type,
       a.article_no AS article_no,
       null AS clause_no,
       null AS point_no,
       a.full_title AS title,
       a.citation_label AS citation_label;
```

### 11.2 Export Clause

```cypher
MATCH (cl:Clause)
RETURN cl.clause_id AS id,
       "Clause" AS node_type,
       cl.article_no AS article_no,
       cl.clause_no AS clause_no,
       null AS point_no,
       cl.text AS text,
       cl.clause_role AS role,
       cl.citation_label AS citation_label;
```

### 11.3 Export Point

```cypher
MATCH (p:Point)
RETURN p.point_id AS id,
       "Point" AS node_type,
       p.article_no AS article_no,
       p.clause_no AS clause_no,
       p.point_no AS point_no,
       p.text AS text,
       p.point_role AS role,
       p.citation_label AS citation_label;
```

---

## 12. Step 2 — Build chunks

Script:

```text
scripts/retrieval/build_blhs_chunks.py
```

Input:

```text
Neo4j export hoặc JSONL nodes/edges đã build trước đó
```

Output:

```text
data/processed/chunks/blhs_chunks_all.jsonl
data/processed/chunks/blhs_chunk_nodes.jsonl
data/processed/chunks/blhs_chunk_edges.jsonl
```

Logic:

```text
1. Load LawArticle / Clause / Point / Semantic nodes
2. Tạo article chunks
3. Tạo clause chunks
4. Tạo point chunks
5. Tạo semantic chunks nếu cần
6. Tạo chunk metadata nodes cho Neo4j
7. Tạo REPRESENTS edges
8. Tạo MENTIONS edges dựa trên KG relations đã có
9. Ghi full chunks vào blhs_chunks_all.jsonl
10. Ghi metadata nhẹ vào blhs_chunk_nodes.jsonl
11. Ghi edges vào blhs_chunk_edges.jsonl
```

---

## 13. Step 3 — Build chunk edges

### 13.1 REPRESENTS rules

```text
article chunk -> REPRESENTS -> LawArticle
clause chunk  -> REPRESENTS -> Clause
point chunk   -> REPRESENTS -> Point
semantic_crime chunk -> REPRESENTS -> Crime
semantic_penalty_frame chunk -> REPRESENTS -> PenaltyFrame
semantic_circumstance chunk -> REPRESENTS -> QualifyingCircumstance / SentencingCircumstance
```

### 13.2 MENTIONS rules

```text
Article chunk -> MENTIONS -> Crime
Clause chunk  -> MENTIONS -> PenaltyFrame
Clause chunk  -> MENTIONS -> AdditionalPenalty
Clause chunk  -> MENTIONS -> QualifyingCircumstance under same clause
Clause chunk  -> MENTIONS -> SentencingCircumstance under same clause
Point chunk   -> MENTIONS -> QualifyingCircumstance / SentencingCircumstance described by point
Semantic chunk -> MENTIONS -> related legal nodes if useful
```

---

## 14. Step 4 — Import Chunk metadata vào Neo4j

Script:

```text
scripts/retrieval/import_blhs_chunk_metadata_to_neo4j.py
```

### 14.1 Constraint

```cypher
CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS
FOR (c:Chunk)
REQUIRE c.chunk_id IS UNIQUE;
```

### 14.2 Import Chunk metadata

```cypher
MERGE (c:Chunk {chunk_id: $chunk_id})
SET c.chunk_type = $chunk_type,
    c.source_id = $source_id,
    c.article_no = $article_no,
    c.clause_no = $clause_no,
    c.point_no = $point_no,
    c.citation_label = $citation_label,
    c.text_preview = $text_preview;
```

Không import full `text` vào Neo4j, trừ khi corpus rất nhỏ và chỉ để debug.

### 14.3 Import REPRESENTS

Ví dụ với Clause:

```cypher
MATCH (c:Chunk {chunk_id: $chunk_id})
MATCH (t:Clause {clause_id: $target_id})
MERGE (c)-[:REPRESENTS]->(t);
```

### 14.4 Import MENTIONS

Ví dụ với PenaltyFrame:

```cypher
MATCH (c:Chunk {chunk_id: $chunk_id})
MATCH (t:PenaltyFrame {penalty_id: $target_id})
MERGE (c)-[:MENTIONS]->(t);
```

---

## 15. Step 5 — Build BM25 index

Script:

```text
scripts/retrieval/build_blhs_bm25_index.py
```

Input:

```text
data/processed/chunks/blhs_chunks_all.jsonl
```

Output:

```text
data/indexes/bm25/blhs_bm25.pkl
data/indexes/bm25/blhs_bm25_mapping.json
```

BM25 dùng field:

```text
embedding_text hoặc text + title + citation_label
```

Khuyến nghị:

```text
BM25_text = title + citation_label + text
```

BM25 tốt cho câu hỏi có từ khóa pháp lý chính xác:

```text
Điều 173
khoản 2
có tổ chức
phạt tù
tình tiết giảm nhẹ
pháp nhân thương mại
```

---

## 16. Step 6 — Build FAISS/Chroma vector index

Script:

```text
scripts/retrieval/build_blhs_faiss_index.py
```

Input:

```text
data/processed/chunks/blhs_chunks_all.jsonl
```

Output:

```text
data/indexes/faiss/blhs_faiss.index
data/indexes/faiss/blhs_faiss_mapping.json
```

### 16.1 Model embedding

Khuyến nghị:

```text
BAAI/bge-m3
```

hoặc một multilingual sentence embedding model phù hợp tiếng Việt.

Cài đặt:

```bash
pip install sentence-transformers faiss-cpu rank-bm25 tqdm
```

### 16.2 Build vector

```python
embeddings = model.encode(texts, normalize_embeddings=True)
index = faiss.IndexFlatIP(dim)
index.add(embeddings)
```

### 16.3 Mapping

```json
{
  "0": {
    "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
    "chunk_type": "clause",
    "article_no": "173",
    "clause_no": "2",
    "point_no": null,
    "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
  }
}
```

---

## 17. Step 7 — Hybrid retrieval

Script:

```text
scripts/retrieval/hybrid_retrieve_blhs.py
```

Flow:

```text
query
→ BM25 top_n
→ FAISS top_n
→ RRF fusion
→ top_k seed chunk_ids
```

RRF formula:

```text
score(chunk) += 1 / (rrf_k + rank)
```

Khuyến nghị:

```text
bm25_top_n = 20
faiss_top_n = 20
rrf_k = 60
final_top_k = 10
```

Output:

```json
{
  "query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?",
  "results": [
    {
      "rank": 1,
      "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
      "score": 0.032,
      "sources": ["bm25", "dense"],
      "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
    }
  ]
}
```

---

## 18. Step 8 — Retrieval to KG grounding

Sau khi retrieve được `chunk_id`, dùng Neo4j để ground sang KG nodes.

```cypher
MATCH (ch:Chunk {chunk_id: $chunk_id})
OPTIONAL MATCH (ch)-[:REPRESENTS]->(r)
OPTIONAL MATCH (ch)-[:MENTIONS]->(m)
RETURN ch,
       collect(DISTINCT r) AS represents,
       collect(DISTINCT m) AS mentions;
```

Kết quả mong muốn:

```text
CHUNK_BLHS_173_CLAUSE_2
→ REPRESENTS Clause_173_2
→ MENTIONS PenaltyFrame_173_2
→ MENTIONS QualifyingCircumstance thuộc khoản 2
```

---

## 19. Step 9 — Graph-guided expansion

Sau khi có seed KG nodes từ chunks:

```text
Seed chunks
→ REPRESENTS / MENTIONS nodes
→ expand 1-hop theo relation whitelist
→ collect related Chunk nodes
→ lấy full text từ chunk store
→ build context
```

Relation whitelist:

```text
DEFINED_IN
HAS_CLAUSE
HAS_POINT
HAS_PENALTY_FRAME
HAS_ADDITIONAL_PENALTY
HAS_PENALTY_TYPE
DESCRIBES_CIRCUMSTANCE
HAS_QUALIFYING_CIRCUMSTANCE
HAS_SENTENCING_CIRCUMSTANCE
APPLIES_WHEN
AFFECTS_SENTENCING
DEFINES_LEGAL_RULE
HAS_CONDITION
REPRESENTS
MENTIONS
```

Không expand toàn graph vì sẽ nhiễu.

---

## 20. Step 10 — Lấy full text sau graph expansion

Neo4j chỉ trả về `chunk_id`, không trả full text dài.

Flow đúng:

```text
expanded_chunk_ids từ Neo4j
→ lookup trong blhs_chunks_all.jsonl / document store
→ lấy full text
→ rerank / organize context
→ prompt LLM
```

Ví dụ:

```python
chunk_texts = chunk_store.get_many(expanded_chunk_ids)
```

---

## 21. Validation chunk layer

Script:

```text
scripts/retrieval/validate_blhs_chunk_layer.py
```

### 21.1 Count Chunk theo type

```cypher
MATCH (c:Chunk)
RETURN c.chunk_type AS type, count(*) AS total
ORDER BY total DESC;
```

### 21.2 Chunk thiếu citation

```cypher
MATCH (c:Chunk)
WHERE c.citation_label IS NULL OR trim(c.citation_label) = ""
RETURN c.chunk_id, c.chunk_type, c.source_id
LIMIT 50;
```

Kết quả đúng:

```text
0 rows
```

### 21.3 Article/Clause/Point chunk không có REPRESENTS

```cypher
MATCH (c:Chunk)
WHERE c.chunk_type IN ["article", "clause", "point"]
  AND NOT (c)-[:REPRESENTS]->()
RETURN c.chunk_id, c.chunk_type, c.source_id
LIMIT 50;
```

Kết quả đúng:

```text
0 rows
```

### 21.4 Clause chunk không mention PenaltyFrame dù Clause có penalty

```cypher
MATCH (cl:Clause)-[:HAS_PENALTY_FRAME]->(pf:PenaltyFrame)
MATCH (c:Chunk)-[:REPRESENTS]->(cl)
WHERE NOT (c)-[:MENTIONS]->(pf)
RETURN c.chunk_id, cl.clause_id, pf.penalty_id
LIMIT 50;
```

Kết quả đúng:

```text
0 rows
```

### 21.5 Point chunk không mention Circumstance

```cypher
MATCH (p:Point)-[:DESCRIBES_CIRCUMSTANCE]->(q)
MATCH (c:Chunk)-[:REPRESENTS]->(p)
WHERE NOT (c)-[:MENTIONS]->(q)
RETURN c.chunk_id, p.point_id, labels(q), q.circumstance_id
LIMIT 50;
```

Kết quả đúng:

```text
0 rows
```

### 21.6 Chunk metadata trong Neo4j nhưng thiếu full text ở chunk store

Check bằng Python:

```python
neo4j_chunk_ids = load_chunk_ids_from_neo4j()
store_chunk_ids = load_chunk_ids_from_jsonl("data/processed/chunks/blhs_chunks_all.jsonl")
missing = neo4j_chunk_ids - store_chunk_ids
assert not missing
```

### 21.7 Vector mapping thiếu chunk trong chunk store

```python
mapping_ids = load_chunk_ids_from_mapping("data/indexes/faiss/blhs_faiss_mapping.json")
store_chunk_ids = load_chunk_ids_from_jsonl("data/processed/chunks/blhs_chunks_all.jsonl")
missing = mapping_ids - store_chunk_ids
assert not missing
```

---

## 22. Retrieval test set

Tạo file:

```text
data/eval/blhs_retrieval_test_queries.jsonl
```

Ví dụ:

```json
{"query": "Tội trộm cắp tài sản bị phạt thế nào?", "expected_article_no": "173"}
{"query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?", "expected_article_no": "173", "expected_clause_no": "2", "expected_point_no": "a"}
{"query": "Tình tiết giảm nhẹ trách nhiệm hình sự gồm những gì?", "expected_article_no": "51"}
{"query": "Tình tiết tăng nặng trách nhiệm hình sự gồm những gì?", "expected_article_no": "52"}
{"query": "Người dưới 18 tuổi phạm tội được xử lý thế nào?", "expected_keywords": ["người dưới 18 tuổi"]}
```

Metric ban đầu:

```text
Recall@5 article
Recall@5 clause
Recall@10 evidence
MRR@10
```

---

## 23. Online retrieval flow hoàn chỉnh

Ví dụ query:

```text
Trộm cắp có tổ chức bị phạt bao nhiêu năm?
```

Flow:

```text
1. Query vào Hybrid Retriever
2. BM25 + FAISS trả về seed chunk_ids
3. Neo4j ground seed chunk_ids sang Clause / Point / Crime / Circumstance / PenaltyFrame
4. Graph expansion 1-hop lấy thêm related nodes
5. Từ related nodes collect Chunk nodes liên quan
6. Lấy full text từ chunk store bằng chunk_id
7. Deduplicate + rerank
8. Group context:
   - Primary legal basis
   - Penalty frame
   - Qualifying circumstance
   - Additional penalty nếu có
9. Prompt LLM
10. Answer có citation
```

---

## 24. Ví dụ truy vấn GraphRAG

### 24.1 Từ chunk seed sang legal reasoning path

```cypher
MATCH (c:Chunk {chunk_id: $chunk_id})-[:MENTIONS]->(q:QualifyingCircumstance)
MATCH (pf:PenaltyFrame)-[:APPLIES_WHEN]->(q)
MATCH (cl:Clause)-[:HAS_PENALTY_FRAME]->(pf)
MATCH (a:LawArticle)-[:HAS_CLAUSE]->(cl)
OPTIONAL MATCH (crime:Crime)-[:DEFINED_IN]->(a)
RETURN c.chunk_id AS seed_chunk_id,
       crime.name AS crime,
       a.full_title AS article,
       cl.clause_no AS clause_no,
       q.canonical_name AS circumstance,
       pf.penalty_text AS penalty,
       q.citation_label AS circumstance_citation,
       cl.citation_label AS clause_citation;
```

### 24.2 Collect related chunk IDs từ expanded legal nodes

```cypher
MATCH (seed:Chunk {chunk_id: $chunk_id})
OPTIONAL MATCH (seed)-[:REPRESENTS|MENTIONS]->(x)
OPTIONAL MATCH (x)--(y)
OPTIONAL MATCH (related:Chunk)-[:REPRESENTS|MENTIONS]->(y)
RETURN DISTINCT related.chunk_id AS chunk_id,
       related.chunk_type AS chunk_type,
       related.citation_label AS citation_label
LIMIT 30;
```

---

## 25. Những lỗi cần tránh

### 25.1 Không lưu full text dài trong Neo4j như nguồn chính

Sai:

```text
Neo4j Chunk node chứa toàn bộ text dài và dùng như document store chính.
```

Đúng:

```text
Neo4j Chunk node chỉ metadata nhẹ.
Full text nằm trong chunk store.
```

### 25.2 Không để vector store tách rời hoàn toàn KG

Sai:

```text
FAISS trả về chunk text nhưng không biết chunk liên quan node nào trong KG.
```

Đúng:

```text
FAISS trả về chunk_id.
Neo4j dùng chunk_id để ground sang KG nodes qua REPRESENTS / MENTIONS.
```

### 25.3 Không chunk random theo token

Sai:

```text
Cắt mỗi 500 token bất kể điều/khoản/điểm.
```

Đúng:

```text
Chunk theo Article / Clause / Point và giữ parent context.
```

### 25.4 Không dùng chunk text quá ngắn để embedding

Sai:

```text
Embedding: "Có tổ chức;"
```

Đúng:

```text
Embedding: "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015 quy định tình tiết định khung: Có tổ chức."
```

---

## 26. Thứ tự triển khai thực tế

```text
1. build_blhs_chunks.py
2. validate output JSONL
3. import_blhs_chunk_metadata_to_neo4j.py
4. validate Chunk metadata + REPRESENTS + MENTIONS
5. build_blhs_bm25_index.py
6. build_blhs_faiss_index.py
7. test_blhs_retrieval.py
8. hybrid_retrieve_blhs.py
9. graph_grounding_blhs.py
10. graph expansion + collect full text
```

---

## 27. Kết luận

Thiết kế chunk + embedding đúng cho BLHS GraphRAG là:

```text
Validated KG core
→ canonical chunks theo Article / Clause / Point
→ full chunk text lưu ở chunk store
→ Chunk metadata nhẹ lưu trong Neo4j
→ REPRESENTS / MENTIONS links nối chunk với KG
→ BM25 index cho keyword retrieval
→ FAISS/Chroma index cho semantic retrieval
→ Hybrid retrieval lấy seed chunk_ids
→ Neo4j grounding + graph expansion
→ lấy full text từ chunk store
→ organize context + LLM answer
```

Một câu tóm tắt:

```text
KG lưu bản đồ tri thức; Vector/BM25 lưu nội dung truy xuất; Chunk node trong KG là cầu nối để GraphRAG hoạt động.
```
