# Online Phase Pipeline cho hệ thống BLHS GraphRAG

> Tài liệu này mô tả chi tiết **online phase** của hệ thống trợ lý tư vấn pháp lý tiếng Việt dựa trên kiến trúc GraphRAG cho Bộ luật Hình sự Việt Nam (BLHS).  
> Online phase bắt đầu từ lúc người dùng gửi câu hỏi và kết thúc khi hệ thống trả lời có căn cứ, có citation và có kiểm soát an toàn pháp lý.

---

## 1. Mục tiêu của Online Phase

Online phase có nhiệm vụ biến một câu hỏi pháp lý tự nhiên của người dùng thành câu trả lời có căn cứ từ:

- **BM25 index**: truy xuất theo từ khóa pháp lý chính xác.
- **FAISS dense index**: truy xuất ngữ nghĩa bằng embedding.
- **Neo4j Knowledge Graph**: grounding, graph expansion và legal reasoning.
- **Chunk Store**: lấy full text evidence.
- **Reranker / Context Organizer**: chọn và sắp xếp context.
- **LLM Generator**: sinh câu trả lời tiếng Việt dễ hiểu.
- **Citation / Safety Layer**: kiểm tra căn cứ và hạn chế hallucination.

Mục tiêu không phải chỉ lấy vài đoạn text giống query, mà phải:

```text
Query
→ retrieve seed chunks
→ ground vào KG
→ mở rộng theo quan hệ pháp lý
→ tổ chức context pháp lý
→ sinh answer có căn cứ
```

---

## 2. Vị trí của Online Phase trong toàn hệ thống

```text
OFFLINE PHASE
    ├── Crawl / collect legal data
    ├── Clean / normalize
    ├── Parse legal structure
    ├── Build KG nodes / edges
    ├── Build chunks
    ├── Import Chunk metadata to Neo4j
    ├── Build BM25 index
    └── Build FAISS index

ONLINE PHASE
    ├── Receive user query
    ├── Normalize query
    ├── Detect intent / legal entities
    ├── Hybrid retrieval
    ├── RRF fusion
    ├── Graph grounding
    ├── Graph expansion
    ├── Collect supporting chunks
    ├── Deduplicate / rerank
    ├── Context organization
    ├── Prompt building
    ├── LLM answer generation
    └── Citation / safety check
```

---

## 3. High-level Online Pipeline

```text
User Query
    ↓
[1] Query Intake
    ↓
[2] Query Normalization
    ↓
[3] Query Understanding / Intent Detection
    ↓
[4] Hybrid Retrieval
        ├── BM25 Retriever
        └── Dense FAISS Retriever
    ↓
[5] RRF Fusion
    ↓
[6] Seed Chunk Selection
    ↓
[7] Graph Grounding
        Chunk → REPRESENTS / MENTIONS → KG Nodes
    ↓
[8] Graph-Guided Expansion
        KG Nodes → legal neighbors
    ↓
[9] Supporting Chunk Collection
        KG Nodes → related Chunk IDs
    ↓
[10] Chunk Store Lookup
        Chunk IDs → full text
    ↓
[11] Deduplication + Reranking
    ↓
[12] Context Organization
    ↓
[13] Prompt Builder
    ↓
[14] LLM Generation
    ↓
[15] Citation Binding + Safety Check
    ↓
Final Answer
```

---

## 4. Input / Output của Online Phase

### 4.1 Input

```json
{
  "query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?",
  "conversation_id": "optional",
  "user_context": "optional"
}
```

### 4.2 Output

```json
{
  "answer": "Trường hợp trộm cắp tài sản có tổ chức thuộc điểm a khoản 2 Điều 173 BLHS 2015, khung hình phạt là phạt tù từ 02 năm đến 07 năm.",
  "citations": [
    {
      "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015",
      "chunk_id": "CHUNK_BLHS_173_CLAUSE_2"
    },
    {
      "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015",
      "chunk_id": "CHUNK_BLHS_173_CLAUSE_2_POINT_A"
    }
  ],
  "grounded_nodes": [
    "BLHS_DIEU_173_KHOAN_2",
    "QUAL_CIRC_BLHS_173_2_A",
    "PENALTY_FRAME_BLHS_173_2_1"
  ],
  "safety_note": "Thông tin chỉ mang tính tham khảo, không thay thế tư vấn pháp lý chính thức."
}
```

---

## 5. Module 1 — Query Intake

### Chức năng

Nhận câu hỏi từ UI hoặc API.

Ví dụ:

```text
Trộm cắp có tổ chức bị phạt bao nhiêu năm?
```

### Input

```json
{
  "query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?"
}
```

### Output

```json
{
  "raw_query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?",
  "timestamp": "...",
  "session_id": "optional"
}
```

### Module đề xuất

```text
app/api/routes/query.py
app/services/query_pipeline.py
```

---

## 6. Module 2 — Query Normalization

### Chức năng

Chuẩn hóa câu hỏi để retrieval ổn định hơn:

- Chuẩn hóa Unicode NFC.
- Xóa khoảng trắng thừa.
- Lowercase nếu cần.
- Chuẩn hóa từ đồng nghĩa phổ biến.
- Chuẩn hóa tham chiếu điều/khoản/điểm.

### Ví dụ normalization

| Raw query | Normalized query |
|---|---|
| ăn cắp có tổ chức phạt mấy năm | trộm cắp có tổ chức phạt bao nhiêu năm |
| mức án tội trộm cắp | hình phạt tội trộm cắp tài sản |
| Điều 173 khoản 2 | khoản 2 điều 173 |

### Output

```json
{
  "raw_query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?",
  "normalized_query": "trộm cắp có tổ chức bị phạt bao nhiêu năm"
}
```

### Module đề xuất

```text
app/services/query_normalizer.py
```

---

## 7. Module 3 — Query Understanding / Intent Detection

### Mục tiêu

Xác định loại câu hỏi để chọn chiến lược retrieval + graph expansion phù hợp.

### Các intent chính

| Intent | Ví dụ | Hướng xử lý |
|---|---|---|
| `penalty_lookup` | Tội trộm cắp bị phạt thế nào? | Crime → Article → Clause → PenaltyFrame |
| `qualified_penalty_lookup` | Trộm cắp có tổ chức bị phạt bao nhiêu năm? | QualifyingCircumstance + PenaltyFrame |
| `circumstance_lookup` | Có tổ chức là tình tiết gì? | Point / QualifyingCircumstance |
| `sentencing_circumstance_lookup` | Tình tiết giảm nhẹ gồm những gì? | Điều 51 / SentencingCircumstance |
| `legal_rule_lookup` | Điều kiện hưởng án treo là gì? | LegalRule / Condition |
| `comparison` | Trộm cắp khác cướp giật thế nào? | mở rộng 2 crime articles |
| `case_based` | Trường hợp này có thể phạm tội gì? | mô tả hành vi + graph expansion rộng hơn |

### Entity hints cần nhận diện

- Crime name: `trộm cắp tài sản`, `cướp tài sản`, `lừa đảo chiếm đoạt tài sản`.
- Article reference: `Điều 173`, `khoản 2 Điều 173`.
- Circumstance: `có tổ chức`, `tái phạm nguy hiểm`.
- Penalty keyword: `phạt tù`, `phạt tiền`, `chung thân`, `tử hình`.
- Sentencing keyword: `giảm nhẹ`, `tăng nặng`, `án treo`.

### Output

```json
{
  "query_type": "qualified_penalty_lookup",
  "entities": {
    "crime": ["trộm cắp tài sản"],
    "circumstance": ["có tổ chức"],
    "article_no": null,
    "clause_no": null
  },
  "keywords": ["trộm cắp", "có tổ chức", "phạt", "bao nhiêu năm"]
}
```

---

## 8. Module 4 — Hybrid Retrieval

Hybrid retrieval là first-stage retrieval. Nhiệm vụ là tìm các **seed chunks** tốt nhất trước khi dùng graph.

### 8.1 Vì sao dùng Hybrid Retrieval?

Không dùng riêng một hướng vì:

- **BM25** bám keyword pháp lý chính xác như `trộm cắp`, `có tổ chức`, `Điều 173`.
- **Dense FAISS** bắt được ngữ nghĩa như `mức án`, `hình phạt`, `phạt bao nhiêu năm`.
- **RRF Fusion** giúp hợp nhất ranking mà không cần normalize score.

---

### 8.2 BM25 Retriever

Artifact sử dụng:

```text
data/indexes/bm25/blhs_bm25.pkl
data/indexes/bm25/blhs_bm25_mapping.json
```

Luồng:

```text
normalized query
→ tokenize
→ BM25 scoring
→ top_n lexical chunks
```

Output ví dụ:

```json
[
  {
    "chunk_id": "CHUNK_SEM_CRIME_BLHS_173",
    "score": 20.40,
    "rank": 1,
    "source": "bm25"
  },
  {
    "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
    "score": 15.15,
    "rank": 6,
    "source": "bm25"
  }
]
```

---

### 8.3 Dense FAISS Retriever

Artifact sử dụng:

```text
data/indexes/faiss/blhs_faiss.index
data/indexes/faiss/blhs_faiss_mapping.json
```

Model:

```text
BAAI/bge-m3
```

Luồng:

```text
normalized query
→ embedding vector
→ FAISS search
→ top_n semantic chunks
```

Output ví dụ:

```json
[
  {
    "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
    "score": 0.6869,
    "rank": 1,
    "source": "dense"
  }
]
```

---

### 8.4 RRF Fusion

Mục tiêu: gộp kết quả BM25 và Dense thành ranking chung.

```text
RRF(chunk) = Σ 1 / (k + rank_i)
```

Config đề xuất:

```yaml
bm25_top_n: 20
dense_top_n: 20
rrf_k: 60
final_top_k: 10
bm25_weight: 1.0
dense_weight: 1.0
```

Output:

```json
[
  {
    "rank": 1,
    "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
    "rrf_score": 0.031545,
    "sources": ["bm25", "dense"],
    "source_ranks": {
      "bm25": 6,
      "dense": 1
    }
  }
]
```

### Module đề xuất

```text
scripts/retrieval/hybrid_retrieve_blhs.py
```

---

## 9. Module 5 — Seed Chunk Selection

### Chức năng

Chọn seed chunks từ kết quả fused ranking.

Mặc định:

```text
final_top_k = 10
```

Có thể adaptive theo query type:

| Query type | Seed top-k |
|---|---:|
| penalty lookup | 5–8 |
| qualified penalty lookup | 8–10 |
| comparison | 10–15 |
| case-based | 15–20 |

Output:

```json
{
  "seed_chunks": [
    {
      "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
      "chunk_type": "clause",
      "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
    }
  ]
}
```

---

## 10. Module 6 — Graph Grounding

Graph grounding là bước biến hệ thống từ **Hybrid RAG** thành **GraphRAG**.

### 10.1 Mục tiêu

Map seed chunks vào các node pháp lý trong Neo4j.

```text
seed chunk_id
→ Chunk node
→ REPRESENTS / MENTIONS
→ Legal KG nodes
```

### 10.2 Input

```json
{
  "seed_chunk_ids": [
    "CHUNK_BLHS_173_CLAUSE_2"
  ]
}
```

### 10.3 Neo4j query cơ bản

```cypher
MATCH (c:Chunk {chunk_id: $chunk_id})
OPTIONAL MATCH (c)-[:REPRESENTS]->(r)
OPTIONAL MATCH (c)-[:MENTIONS]->(m)
RETURN c,
       collect(DISTINCT r) AS represents,
       collect(DISTINCT m) AS mentions;
```

### 10.4 Output

```json
{
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
  "represents": [
    {
      "labels": ["Clause"],
      "id": "BLHS_DIEU_173_KHOAN_2",
      "article_no": "173",
      "clause_no": "2",
      "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
    }
  ],
  "mentions": [
    {
      "labels": ["PenaltyFrame"],
      "penalty_text": "bị phạt tù từ 02 năm đến 07 năm"
    },
    {
      "labels": ["QualifyingCircumstance"],
      "canonical_name": "Có tổ chức"
    },
    {
      "labels": ["Crime"],
      "name": "Tội trộm cắp tài sản"
    }
  ]
}
```

### Module đề xuất

```text
scripts/retrieval/graph_grounding_blhs.py
```

---

## 11. Module 7 — Graph-Guided Expansion

### 11.1 Mục tiêu

Từ grounded nodes, mở rộng graph để lấy các legal nodes liên quan trực tiếp.

Không expand toàn graph. Chỉ expand theo whitelist quan hệ pháp lý.

### 11.2 Relation whitelist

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

### 11.3 Hop depth

Mặc định:

```text
1-hop
```

Dùng `2-hop` khi:

- câu hỏi so sánh hai tội danh,
- câu hỏi case-based,
- câu hỏi vừa có tình tiết vừa có penalty,
- câu hỏi về điều kiện của legal rule.

### 11.4 Expansion theo query type

#### `qualified_penalty_lookup`

```text
Crime
→ DEFINED_IN
LawArticle
→ HAS_CLAUSE
Clause
→ HAS_POINT
Point
→ DESCRIBES_CIRCUMSTANCE
QualifyingCircumstance

Clause
→ HAS_PENALTY_FRAME
PenaltyFrame

PenaltyFrame
→ APPLIES_WHEN
QualifyingCircumstance
```

#### `sentencing_circumstance_lookup`

```text
LawArticle 51
→ HAS_CLAUSE
Clause
→ HAS_POINT
Point
→ DESCRIBES_CIRCUMSTANCE
SentencingCircumstance
```

#### `legal_rule_lookup`

```text
LegalRule
→ HAS_CONDITION
Condition
```

### 11.5 Cypher expansion mẫu

```cypher
MATCH (seed:Chunk {chunk_id: $chunk_id})
OPTIONAL MATCH (seed)-[:REPRESENTS|MENTIONS]->(x)
OPTIONAL MATCH path = (x)-[
  rel:DEFINED_IN|HAS_CLAUSE|HAS_POINT|HAS_PENALTY_FRAME|
      HAS_ADDITIONAL_PENALTY|HAS_PENALTY_TYPE|
      DESCRIBES_CIRCUMSTANCE|HAS_QUALIFYING_CIRCUMSTANCE|
      HAS_SENTENCING_CIRCUMSTANCE|APPLIES_WHEN|AFFECTS_SENTENCING|
      DEFINES_LEGAL_RULE|HAS_CONDITION
]-(y)
RETURN x, rel, y, path
LIMIT 100;
```

### Module đề xuất

```text
scripts/retrieval/graph_expansion_blhs.py
```

---

## 12. Module 8 — Supporting Chunk Collection

### Mục tiêu

Từ các expanded legal nodes, tìm lại các Chunk liên quan.

```text
expanded KG nodes
→ related Chunk nodes
→ chunk_ids
```

### Cypher mẫu

```cypher
UNWIND $node_ids AS node_id
MATCH (n)
WHERE n.article_id = node_id
   OR n.clause_id = node_id
   OR n.point_id = node_id
   OR n.crime_id = node_id
   OR n.penalty_id = node_id
   OR n.circumstance_id = node_id
OPTIONAL MATCH (ch:Chunk)-[:REPRESENTS|MENTIONS]->(n)
RETURN DISTINCT ch.chunk_id AS chunk_id,
       ch.chunk_type AS chunk_type,
       ch.citation_label AS citation_label;
```

### Output

```json
{
  "supporting_chunk_ids": [
    "CHUNK_BLHS_173_ARTICLE",
    "CHUNK_BLHS_173_CLAUSE_2",
    "CHUNK_BLHS_173_CLAUSE_2_POINT_A",
    "CHUNK_SEM_PENALTY_FRAME_PENALTY_47817D128C1C3721"
  ]
}
```

---

## 13. Module 9 — Chunk Store Lookup

### Mục tiêu

Lấy full text evidence từ chunk store.

```text
Neo4j chỉ lưu metadata nhẹ.
Full text phải lấy từ blhs_chunks_all.jsonl.
```

Artifact:

```text
data/processed/chunks/blhs_chunks_all.jsonl
```

Input:

```json
{
  "chunk_ids": [
    "CHUNK_BLHS_173_CLAUSE_2",
    "CHUNK_BLHS_173_CLAUSE_2_POINT_A"
  ]
}
```

Output:

```json
[
  {
    "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
    "text": "Khoản 2 Điều 173...",
    "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
  }
]
```

---

## 14. Module 10 — Deduplication

### Mục tiêu

Loại context trùng lặp trước khi rerank/generate.

### Loại trùng cần xử lý

- Chunk giống `chunk_id`.
- Article chunk chứa lại toàn bộ clause chunk.
- Semantic chunk trùng thông tin với source clause.
- Penalty frame semantic chunk và clause chunk cùng nói một khung hình phạt.

### Quy tắc ưu tiên

| Trường hợp | Ưu tiên giữ |
|---|---|
| Câu hỏi hỏi điều luật đầy đủ | Article chunk + clause liên quan |
| Câu hỏi hỏi hình phạt cụ thể | Clause chunk + PenaltyFrame semantic chunk |
| Câu hỏi hỏi tình tiết | Point chunk + QualifyingCircumstance semantic chunk |
| Context quá dài | giữ clause/point hơn article |

---

## 15. Module 11 — Reranking

### Mục tiêu

Sắp xếp lại candidate context theo độ liên quan với query.

### Reranker đề xuất

```text
BAAI/bge-reranker-v2-m3
```

hoặc:

```text
BAAI/bge-reranker-large
```

Input:

```json
{
  "query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?",
  "candidate_chunks": [
    {
      "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
      "text": "Khoản 2 Điều 173..."
    }
  ]
}
```

Output:

```json
[
  {
    "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
    "rerank_score": 0.93
  }
]
```

Config đề xuất:

```yaml
candidate_top_n: 30
rerank_top_k: 8
```

---

## 16. Module 12 — Context Organization

### Mục tiêu

Không đưa chunks vào prompt theo kiểu nối thẳng rời rạc. Phải tổ chức context theo vai trò pháp lý.

### Context groups

```text
[Primary legal basis]
Điều luật chính, khoản chính, tội danh chính.

[Penalty frame]
Khung hình phạt, loại hình phạt, mức tối thiểu/tối đa.

[Qualifying circumstances]
Tình tiết định khung làm chọn/thay đổi khung hình phạt.

[Sentencing circumstances]
Tình tiết giảm nhẹ/tăng nặng nếu có liên quan.

[Additional penalties]
Hình phạt bổ sung nếu có.

[Legal rules / conditions]
Điều kiện áp dụng quy tắc pháp lý.

[Source chunks]
Trích đoạn nguồn gốc có citation_label.
```

### Ví dụ context cho query

```text
[Primary legal basis]
- Điều 173 Bộ luật Hình sự 2015 quy định Tội trộm cắp tài sản.

[Qualifying circumstances]
- Điểm a khoản 2 Điều 173: Có tổ chức.

[Penalty frame]
- Khoản 2 Điều 173: phạt tù từ 02 năm đến 07 năm.

[Source chunks]
- CHUNK_BLHS_173_CLAUSE_2
- CHUNK_BLHS_173_CLAUSE_2_POINT_A
```

---

## 17. Module 13 — Prompt Builder

### Mục tiêu

Tạo prompt buộc LLM trả lời dựa trên context.

### Prompt skeleton

```text
Bạn là trợ lý pháp lý tiếng Việt. 
Chỉ sử dụng thông tin trong phần CONTEXT để trả lời.
Không suy đoán ngoài context.
Nếu context không đủ, hãy nói rõ chưa đủ căn cứ.

QUESTION:
{user_query}

CONTEXT:
{organized_context}

YÊU CẦU TRẢ LỜI:
1. Trả lời ngắn gọn trực tiếp trước.
2. Nêu căn cứ pháp lý.
3. Phân tích vì sao áp dụng căn cứ đó.
4. Trích citation_label cho từng căn cứ.
5. Không khẳng định thay thế luật sư/cơ quan có thẩm quyền.
```

---

## 18. Module 14 — LLM Answer Generation

### Mục tiêu

Sinh câu trả lời tiếng Việt dễ hiểu, có căn cứ pháp lý.

### Output format khuyến nghị

```text
Tóm tắt trả lời:
...

Căn cứ pháp lý:
...

Phân tích:
...

Lưu ý:
...
```

### Ví dụ answer

```text
Tóm tắt trả lời:
Trộm cắp tài sản có tổ chức thuộc khoản 2 Điều 173 Bộ luật Hình sự 2015, có thể bị phạt tù từ 02 năm đến 07 năm.

Căn cứ pháp lý:
- Điểm a khoản 2 Điều 173 quy định tình tiết “Có tổ chức”.
- Khoản 2 Điều 173 quy định người phạm tội thuộc một trong các trường hợp tại khoản này thì bị phạt tù từ 02 năm đến 07 năm.

Lưu ý:
Thông tin trên chỉ dựa trên Bộ luật Hình sự 2015 và không thay thế tư vấn pháp lý chính thức.
```

---

## 19. Module 15 — Citation Binding

### Mục tiêu

Map từng claim quan trọng trong câu trả lời về source chunk.

| Claim | Citation |
|---|---|
| “Có tổ chức là tình tiết định khung” | Điểm a khoản 2 Điều 173 |
| “Khung phạt 02–07 năm” | Khoản 2 Điều 173 |
| “Tội trộm cắp tài sản thuộc Điều 173” | Điều 173 |

Output:

```json
{
  "claims": [
    {
      "claim": "Có tổ chức là tình tiết định khung của khoản 2 Điều 173.",
      "supported_by": [
        "CHUNK_BLHS_173_CLAUSE_2_POINT_A"
      ]
    },
    {
      "claim": "Khung hình phạt là từ 02 năm đến 07 năm tù.",
      "supported_by": [
        "CHUNK_BLHS_173_CLAUSE_2"
      ]
    }
  ]
}
```

---

## 20. Module 16 — Safety / Unsupported Claim Check

### Mục tiêu

Giảm hallucination và tránh tư vấn pháp lý quá mức.

### Rule bắt buộc

- Không trả lời nếu không có evidence.
- Không kết luận tuyệt đối về tội danh nếu query là tình huống phức tạp.
- Không thay thế luật sư/cơ quan tố tụng.
- Nếu thiếu dữ kiện về giá trị tài sản, độ tuổi, hậu quả, tình tiết tăng/giảm nhẹ, phải nêu rõ.
- Với câu hỏi hệ trọng, thêm khuyến nghị tham vấn luật sư/cơ quan có thẩm quyền.

### Unsupported claim detection đơn giản

```text
For each legal claim:
    if claim has no supporting chunk:
        remove claim
        or mark as "chưa đủ căn cứ"
```

---

## 21. Final Response Schema

```json
{
  "query": "Trộm cắp có tổ chức bị phạt bao nhiêu năm?",
  "answer": {
    "summary": "...",
    "legal_basis": [
      {
        "text": "...",
        "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015",
        "chunk_id": "CHUNK_BLHS_173_CLAUSE_2"
      }
    ],
    "analysis": "...",
    "safety_note": "..."
  },
  "retrieval_trace": {
    "seed_chunks": [],
    "grounded_nodes": [],
    "expanded_nodes": [],
    "used_chunks": []
  }
}
```

---

## 22. File / Module Structure đề xuất

```text
scripts/
└── retrieval/
    ├── hybrid_retrieve_blhs.py
    ├── graph_grounding_blhs.py
    ├── graph_expansion_blhs.py
    ├── collect_context_blhs.py
    ├── rerank_context_blhs.py
    ├── build_prompt_blhs.py
    └── answer_blhs.py

app/
└── services/
    ├── query_normalizer.py
    ├── query_understanding.py
    ├── hybrid_retriever.py
    ├── graph_grounder.py
    ├── graph_expander.py
    ├── context_organizer.py
    ├── prompt_builder.py
    ├── llm_generator.py
    └── citation_checker.py
```

---

## 23. Online Pipeline Pseudocode

```python
def answer_query(user_query: str):
    normalized_query = normalize_query(user_query)

    query_plan = detect_intent_and_entities(normalized_query)

    bm25_results = bm25_retrieve(normalized_query, top_n=20)
    dense_results = faiss_retrieve(normalized_query, top_n=20)

    seed_chunks = rrf_fusion(
        bm25_results,
        dense_results,
        rrf_k=60,
        final_top_k=10
    )

    grounded = ground_chunks_to_graph(seed_chunks)

    expanded_graph = expand_graph(
        grounded_nodes=grounded.nodes,
        whitelist=LEGAL_RELATION_WHITELIST,
        hop=select_hop_depth(query_plan)
    )

    related_chunk_ids = collect_chunks_from_graph(expanded_graph)

    candidate_chunks = chunk_store.get_many(
        seed_chunks + related_chunk_ids
    )

    candidate_chunks = deduplicate(candidate_chunks)

    top_context = rerank(
        query=normalized_query,
        chunks=candidate_chunks,
        top_k=8
    )

    organized_context = organize_legal_context(
        query_plan=query_plan,
        chunks=top_context,
        graph=expanded_graph
    )

    prompt = build_prompt(user_query, organized_context)

    draft_answer = llm_generate(prompt)

    final_answer = verify_citations_and_safety(
        draft_answer,
        context=organized_context
    )

    return final_answer
```

---

## 24. Example End-to-End Trace

### Query

```text
Trộm cắp có tổ chức bị phạt bao nhiêu năm?
```

### Hybrid retrieval output

```text
#1 CHUNK_BLHS_173_CLAUSE_2
#2 CHUNK_SEM_PENALTY_FRAME_...
#3 CHUNK_BLHS_173_CLAUSE_4
...
```

### Graph grounding

```text
CHUNK_BLHS_173_CLAUSE_2
→ REPRESENTS Clause 173_2
→ MENTIONS PenaltyFrame 173_2
→ MENTIONS QualifyingCircumstance "Có tổ chức"
```

### Graph expansion

```text
Clause 173_2
→ parent LawArticle 173
→ Point a khoản 2 Điều 173
→ QualifyingCircumstance "Có tổ chức"
→ PenaltyFrame "02 năm đến 07 năm"
```

### Context organization

```text
[Primary legal basis]
Điều 173 Bộ luật Hình sự 2015: Tội trộm cắp tài sản.

[Qualifying circumstances]
Điểm a khoản 2 Điều 173: Có tổ chức.

[Penalty frame]
Khoản 2 Điều 173: phạt tù từ 02 năm đến 07 năm.

[Source chunks]
CHUNK_BLHS_173_CLAUSE_2
CHUNK_BLHS_173_CLAUSE_2_POINT_A
```

### Final answer

```text
Trộm cắp tài sản có tổ chức thuộc điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015. 
Theo khoản 2 Điều 173, người phạm tội thuộc trường hợp này có thể bị phạt tù từ 02 năm đến 07 năm.

Căn cứ:
- Điểm a khoản 2 Điều 173: “Có tổ chức”.
- Khoản 2 Điều 173: khung hình phạt từ 02 năm đến 07 năm tù.

Lưu ý: Câu trả lời chỉ dựa trên dữ liệu pháp luật được truy xuất và không thay thế tư vấn pháp lý chính thức.
```

---

## 25. Thứ tự triển khai code tiếp theo

Vì hiện tại hệ thống đã có:

```text
✓ Chunk store
✓ Neo4j KG
✓ BM25 index
✓ FAISS index
✓ Hybrid retrieval
```

Thứ tự tiếp theo nên là:

```text
1. graph_grounding_blhs.py
2. graph_expansion_blhs.py
3. collect_context_blhs.py
4. rerank_context_blhs.py
5. build_prompt_blhs.py
6. answer_blhs.py
7. end_to_end_qa_blhs.py
```

---

## 26. Checklist kiểm thử Online Phase

### Retrieval

```text
[ ] BM25 trả về đúng article với query keyword rõ.
[ ] Dense trả về đúng semantic chunk với query diễn đạt tự nhiên.
[ ] RRF top 1 hoặc top 3 có evidence đúng.
```

### Grounding

```text
[ ] Seed chunk có REPRESENTS hoặc MENTIONS.
[ ] Clause chunk ground được Clause.
[ ] Point chunk ground được Point / Circumstance.
[ ] Semantic penalty chunk ground được PenaltyFrame.
```

### Expansion

```text
[ ] Không expand toàn graph.
[ ] Chỉ dùng relation whitelist.
[ ] Query penalty lấy được PenaltyFrame.
[ ] Query circumstance lấy được Point + Circumstance.
[ ] Query legal rule lấy được Condition.
```

### Context

```text
[ ] Full text lấy từ chunk store, không lấy text dài từ Neo4j.
[ ] Context được group theo vai trò pháp lý.
[ ] Không đưa quá nhiều chunk trùng.
[ ] Có citation_label cho từng evidence.
```

### Answer

```text
[ ] Không có claim không căn cứ.
[ ] Có citation rõ.
[ ] Có safety note.
[ ] Nếu thiếu dữ kiện thì nói thiếu căn cứ.
```

---

## 27. Kết luận

Online phase của BLHS GraphRAG không chỉ là:

```text
query → vector search → LLM
```

Mà là:

```text
query
→ hybrid retrieval
→ seed chunk IDs
→ graph grounding
→ graph-guided expansion
→ supporting chunk collection
→ full text lookup
→ reranked organized context
→ grounded LLM answer
→ citation/safety check
```

Đây là luồng giúp hệ thống khác với RAG thuần văn bản và tận dụng được Knowledge Graph để truy xuất, suy luận và trả lời có căn cứ pháp lý.
