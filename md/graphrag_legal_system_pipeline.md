# Pipeline end-to-end cho đề tài
**Xây dựng hệ thống trợ lý tư vấn pháp lý tiếng Việt dựa trên kiến trúc GraphRAG**

---

## 1. Mục tiêu thiết kế

Thiết kế hệ thống cần đạt 4 mục tiêu đồng thời:

1. **Đúng pháp lý hơn RAG thuần văn bản**: không chỉ lấy chunk giống truy vấn mà còn khai thác quan hệ giữa điều luật, tội danh, hành vi, hình phạt và vụ án.
2. **Giải thích được**: câu trả lời phải chỉ ra căn cứ luật, điều khoản, án/bản án liên quan, và đường suy luận ở mức hệ thống.
3. **Vừa sức triển khai 1 người trong 2.5–3 tháng**: ưu tiên kiến trúc gọn, module hóa, tránh over-engineering.
4. **Có khả năng mở rộng**: hiện tại làm domain hẹp (Luật hình sự – nhóm tội phổ biến), sau này mở rộng sang lĩnh vực khác.

---

## 2. Phạm vi triển khai thực tế

### 2.1 Domain
Chọn **Luật hình sự Việt Nam**, nhưng chỉ tập trung vào một tập con hẹp:
- 15–25 tội danh phổ biến
- các điều luật chính và điều liên quan
- một tập nhỏ bản án/án lệ đại diện

### 2.2 Loại câu hỏi hệ thống cần hỗ trợ
- Tội danh X bị xử phạt thế nào?
- Hành vi Y có thể cấu thành tội gì?
- Tội A khác tội B ở điểm nào?
- Trường hợp mô tả này có thể liên quan điều luật nào?
- Bản án/case nào áp dụng điều luật tương tự?

### 2.3 Không làm trong pha đầu
- tư vấn thay thế luật sư
- kết luận pháp lý tuyệt đối
- bao phủ toàn bộ pháp luật Việt Nam
- multi-agent phức tạp

---

## 3. Nguyên tắc thiết kế hệ thống

### 3.1 Chỉ giữ những thành phần thật sự tạo giá trị
Kiến trúc chỉ nên gồm các thành phần có vai trò rõ ràng:
- **Corpus pháp lý** để làm nguồn sự thật
- **Knowledge Graph** để biểu diễn quan hệ pháp lý
- **Vector index** để truy xuất ngữ nghĩa
- **Graph-guided retrieval** để mở rộng ngữ cảnh
- **LLM generation** để sinh câu trả lời dễ hiểu
- **Citation & guardrails** để giảm hallucination

### 3.2 Tách online path và offline path
- **Offline pipeline**: crawl, clean, chunk, trích xuất thực thể, xây graph, tạo embedding, indexing
- **Online pipeline**: nhận câu hỏi, phân tích, retrieve, graph expansion, organize context, generate answer, kiểm tra nguồn

### 3.3 Hybrid thay vì thuần một hướng
Không dùng:
- chỉ vector retrieval
- chỉ graph query
- chỉ keyword

Mà dùng **hybrid retrieval**:
- lexical/BM25 cho độ bám từ khóa pháp lý
- dense retrieval cho tương đồng ngữ nghĩa
- graph expansion cho quan hệ pháp lý

---

## 4. Kiến trúc tổng thể hệ thống

```text
Nguồn dữ liệu pháp lý
    ↓
Data ingestion & cleaning
    ↓
Legal document structuring
    ↓
Entity / relation extraction
    ↓
Knowledge Graph construction
    ↓
Chunking + embedding + vector index
    ↓
Question understanding
    ↓
Hybrid retrieval (BM25 + dense)
    ↓
Graph-guided expansion
    ↓
Context organization / reranking
    ↓
LLM answer generation
    ↓
Citation + safety layer
    ↓
UI / API trả lời người dùng
```

---

## 5. Offline pipeline chi tiết

## 5.1 Data acquisition

### Mục tiêu
Tạo legal corpus nhỏ nhưng sạch, đủ sâu cho domain hình sự.

### Nguồn dữ liệu ưu tiên
1. **Bộ luật Hình sự** và văn bản liên quan
2. **Án lệ/bản án công khai**
3. **Nguồn giải thích pháp lý có cấu trúc**

### Dữ liệu tối thiểu nên có
- 50–80 điều luật/chunk pháp lý quan trọng
- 40–60 bản án/án lệ/bản án mẫu
- 15–25 tội danh chính

### Output chuẩn hóa
- `documents_raw/`
- `documents_clean/`
- metadata cho từng văn bản

Ví dụ metadata:
```json
{
  "doc_id": "blhs_dieu_173",
  "doc_type": "law_article",
  "title": "Điều 173. Tội trộm cắp tài sản",
  "source": "official",
  "domain": "criminal_law",
  "effective_status": "valid"
}
```

---

## 5.2 Cleaning & normalization

### Mục tiêu
Biến dữ liệu pháp lý thành dữ liệu có thể truy xuất và liên kết.

### Việc cần làm
- loại bỏ header/footer và nhiễu OCR
- chuẩn hóa encoding, dấu câu, khoảng trắng
- chuẩn hóa tham chiếu như:
  - Điều 173
  - khoản 1 Điều 173
  - Bộ luật Hình sự 2015, sửa đổi 2017
- tách phần tiêu đề, chương, điều, khoản, điểm
- canonicalize các thực thể cùng nghĩa

### Vì sao bắt buộc
Legal text dài, nhiều format, dễ làm retrieval lệch nếu không chuẩn hóa.

### Output
- `normalized_documents.jsonl`
- bảng mapping alias → canonical form

---

## 5.3 Legal structuring

### Mục tiêu
Giữ cấu trúc pháp lý thay vì chỉ cắt text ngẫu nhiên.

### Chiến lược
Tài liệu luật được tách theo cấp:
- Văn bản
- Chương
- Điều
- Khoản
- Điểm

Bản án được tách theo phần:
- metadata
- tóm tắt vụ việc
- nhận định
- quyết định
- điều luật áp dụng

### Quy tắc chunking
- chunk theo đơn vị pháp lý tự nhiên
- không cắt giữa điều/khoản nếu không cần
- nếu điều quá dài: chia thành subchunk nhưng giữ parent id

### Output
- `legal_chunks.jsonl`
- mỗi chunk có:
  - `chunk_id`
  - `parent_doc_id`
  - `chunk_type`
  - `text`
  - `citation_label`
  - `article_no`, `clause_no` nếu có

---

## 5.4 Ontology design cho legal KG

### Mục tiêu
Thiết kế graph đủ giàu quan hệ để hỗ trợ GraphRAG, nhưng không quá lớn gây khó thi công.

### Node types đề xuất cho phase đầu
1. **Crime** – tội danh
2. **LawArticle** – điều luật
3. **Clause** – khoản/điểm quan trọng
4. **Penalty** – hình phạt
5. **Action** – hành vi
6. **Case** – bản án/án lệ/case thực tế
7. **Condition** – tình tiết, điều kiện cấu thành hoặc định khung
8. **LegalConcept** – khái niệm pháp lý ngắn

### Edge types đề xuất
- `DEFINED_IN` : Crime → LawArticle
- `HAS_CLAUSE` : LawArticle → Clause
- `HAS_PENALTY` : LawArticle/Crime → Penalty
- `REGULATES_ACTION` : LawArticle → Action
- `CONSTITUTES` : Action → Crime
- `APPLIES` : Case → LawArticle
- `INVOLVES_CRIME` : Case → Crime
- `HAS_CONDITION` : Crime/LawArticle → Condition
- `DISTINGUISHED_FROM` : Crime ↔ Crime
- `REFERENCES` : LawArticle ↔ LawArticle

### Lý do chọn ontology này
- gọn hơn ontology 9 thực thể của CLKG paper
- sát use case hỏi đáp hình sự
- vẫn đủ để mở rộng theo reasoning path

---

## 5.5 Entity & relation extraction

### Mục tiêu
Tạo triplet đáng tin cậy từ nguồn pháp lý tiếng Việt.

### Chiến lược thực dụng nhất
Dùng **pipeline lai** theo loại dữ liệu:

#### a. Structured/semi-structured extraction
Áp dụng cho:
- điều luật
- tiêu đề điều
- metadata văn bản

Kỹ thuật:
- regex
- rule-based parser
- template extraction

#### b. Unstructured extraction
Áp dụng cho:
- phần nhận định của bản án
- mô tả tình huống
- tài liệu giải thích

Kỹ thuật:
- NER + relation extraction
- hoặc LLM extraction có schema ràng buộc

### Khuyến nghị kỹ thuật
**Không dùng duy nhất một cách.**

Pha đầu tối ưu nhất:
1. rule-based để lấy entity ổn định, ít lỗi
2. LLM-assisted extraction cho phần khó
3. human review cho tập gold nhỏ

### Output
- `entities.jsonl`
- `relations.jsonl`
- `triples.jsonl`

Ví dụ:
```json
{
  "head": "Trộm cắp tài sản",
  "relation": "DEFINED_IN",
  "tail": "Điều 173 BLHS",
  "source_chunk_id": "chunk_law_173_1"
}
```

---

## 5.6 Graph construction & storage

### Mục tiêu
Lưu tri thức pháp lý dưới dạng graph để hỗ trợ query và expansion.

### Công nghệ khuyến nghị
**Neo4j**

### Lý do
- phù hợp knowledge graph quy mô vừa
- Cypher dễ viết cho use case học thuật
- hỗ trợ visualization tốt
- đã được dùng hiệu quả trong bài CLKG 2024

### Việc thực hiện
- import nodes
- import edges
- tạo unique constraints
- tạo indexes trên:
  - `name`
  - `type`
  - `article_no`
  - `crime_code` nếu có

### Output
- graph database chạy local hoặc Docker

---

## 5.7 Embedding & vector indexing

### Mục tiêu
Cho phép truy xuất ngữ nghĩa theo câu hỏi tiếng Việt.

### Đơn vị embedding
Không embedding toàn văn bản lớn.
Embedding cho:
- legal chunk
- case summary chunk
- optionally: entity description node

### Công nghệ khuyến nghị
- **bge-m3** hoặc mô hình embedding đa ngôn ngữ mạnh
- nếu ưu tiên tiếng Việt có thể benchmark thêm mô hình sentence embedding phù hợp Việt ngữ
- vector store: **FAISS** cho local prototype

### Vì sao chọn FAISS
- nhẹ
- dễ triển khai 1 máy
- đủ tốt cho corpus vừa

### Output
- `faiss.index`
- mapping `vector_id -> chunk_id`

---

## 5.8 Gold set & evaluation set

### Mục tiêu
Có cách đánh giá hệ thống thay vì chỉ demo cảm tính.

### Tạo 3 tập nhỏ
1. **Extraction gold set**: 100–200 đoạn có entity/relation gán tay
2. **Retrieval QA set**: 50–100 câu hỏi + evidence đúng
3. **Generation eval set**: 30–50 câu hỏi có answer reference và citation mong đợi

---

## 6. Online pipeline chi tiết

## 6.1 Query intake & normalization

### Mục tiêu
Hiểu câu hỏi người dùng trước khi retrieve.

### Việc cần làm
- chuẩn hóa câu hỏi
- phát hiện loại câu hỏi
- tách từ khóa pháp lý quan trọng
- phát hiện thực thể đã nêu

### Loại intent cơ bản
- hỏi hình phạt
- hỏi cấu thành tội
- hỏi phân biệt hai tội
- hỏi điều luật liên quan
- hỏi case tương tự

### Output
```json
{
  "query_type": "penalty_lookup",
  "entities": ["trộm cắp tài sản"],
  "keywords": ["hình phạt", "điều luật"]
}
```

---

## 6.2 Hybrid first-stage retrieval

### Mục tiêu
Lấy seed chunks tốt nhất trước khi dùng graph.

### Thành phần
1. **BM25 / lexical retrieval**
2. **Dense retrieval**

### Lý do
- BM25 giữ được từ khóa pháp lý đặc hiệu
- dense retrieval xử lý paraphrase và câu hỏi tự nhiên
- hybrid thường ổn định hơn một loại đơn lẻ

### Cách trộn kết quả
- reciprocal rank fusion (RRF) hoặc weighted score fusion

### Output
- top-k seed chunks

---

## 6.3 Seed-to-graph grounding

### Mục tiêu
Từ seed chunks, xác định các node/edge pháp lý liên quan trong KG.

### Cách làm
- mỗi chunk đã có `linked_entities`
- gom các entity từ top-k chunks
- truy xuất subgraph 1-hop hoặc 2-hop tùy query

### Ví dụ
Câu hỏi về “trộm cắp tài sản”:
- seed chunk chứa Điều 173
- graph expansion lấy thêm:
  - hành vi liên quan
  - điều kiện định khung
  - penalty node
  - crime dễ nhầm lẫn như cướp, lừa đảo

---

## 6.4 Graph-guided expansion

### Đây là module cốt lõi của GraphRAG

### Mục tiêu
Không chỉ lấy chunk giống query mà lấy thêm chunk có **liên kết tri thức thật**.

### Chiến lược áp dụng từ KG2RAG, nhưng chỉnh cho legal domain
1. dùng seed chunks từ hybrid retrieval
2. lấy subgraph quanh entity seed
3. mở rộng theo relation hữu ích, không mở rộng tràn lan

### Chỉ mở theo whitelist relation
- `DEFINED_IN`
- `HAS_PENALTY`
- `HAS_CONDITION`
- `APPLIES`
- `INVOLVES_CRIME`
- `DISTINGUISHED_FROM`

### Không mở tràn lan
Nếu mở quá sâu sẽ:
- tăng nhiễu
- làm prompt dài
- khiến generation kém chính xác

### Quy tắc đề xuất
- mặc định **1-hop**
- chỉ dùng **2-hop** cho query so sánh hoặc query case-based

### Output
- expanded chunks
- evidence subgraph

---

## 6.5 Context organization

### Mục tiêu
Biến các chunk rời rạc thành context mạch lạc cho LLM.

### Đây là bước bắt buộc
Nếu chỉ concatenate top chunks sẽ:
- rời rạc
- lặp ý
- mất logic pháp lý

### Cách tổ chức context
#### a. Deduplicate
Loại chunk trùng hoặc gần trùng

#### b. Group theo vai trò
- nhóm 1: điều luật chính
- nhóm 2: khoản/điều kiện
- nhóm 3: hình phạt
- nhóm 4: case minh họa / án tương tự
- nhóm 5: tội danh dễ nhầm lẫn

#### c. Re-rank cấp đoạn/ngữ cảnh
Dùng reranker để chọn 6–10 chunk tốt nhất

#### d. Format prompt theo skeleton
```text
[Question]
...

[Primary legal basis]
...

[Related clauses / conditions]
...

[Relevant cases / examples]
...

[Possible distinctions]
...
```

### Kỹ thuật khuyến nghị
- cross-encoder reranker cho top candidates
- context budget cứng, ví dụ 6–10 chunk

---

## 6.6 Answer generation

### Mục tiêu
Sinh câu trả lời tiếng Việt, dễ hiểu, có căn cứ.

### Mô hình generation
Pha đầu nên dùng **LLM mạnh sẵn có qua API** hoặc local model nếu tài nguyên cho phép.
Ưu tiên tiêu chí:
- hiểu tiếng Việt tốt
- tuân thủ instruction tốt
- support long context khá

### Prompting strategy
Prompt cần ép mô hình:
1. chỉ dùng context được cung cấp
2. nếu thiếu dữ kiện thì nói chưa đủ căn cứ
3. luôn trích dẫn điều luật/chunk/case
4. phân biệt “tham khảo” và “kết luận pháp lý chính thức”

### Output format đề xuất
- Tóm tắt trả lời ngắn
- Căn cứ pháp lý
- Phân tích
- Lưu ý/giới hạn
- Nguồn trích dẫn

---

## 6.7 Citation & legal safety layer

### Mục tiêu
Giảm hallucination và tăng độ tin cậy.

### Thành phần
1. **Citation binder**
- map mỗi claim → source chunk

2. **Unsupported claim detector**
- nếu claim không có chunk hỗ trợ thì loại hoặc đánh dấu

3. **Answer policy**
- không đưa lời khẳng định tuyệt đối khi thiếu dữ kiện
- khuyến nghị tham vấn luật sư/cơ quan chuyên môn khi câu hỏi hệ trọng

### Đây là layer bắt buộc
Vì đề tài là legal assistant, nếu không có safety layer thì rất dễ bị phản biện.

---

## 7. System design đề xuất

## 7.1 Kiến trúc triển khai

```text
[Frontend UI]
    ↓
[Backend API - FastAPI]
    ↓
[Query Processing Service]
    ├── BM25 Retriever
    ├── Dense Retriever (FAISS)
    ├── Graph Retriever (Neo4j)
    ├── Reranker
    ├── Prompt Builder
    ├── LLM Generator
    └── Citation/Safety Checker
```

---

## 7.2 Công nghệ khuyến nghị theo module

### Backend API
- **FastAPI**

**Lý do:** nhẹ, async tốt, dễ modular, phù hợp prototype nghiên cứu.

### Document processing
- Python
- `regex`, `beautifulsoup4`, `pdfplumber` hoặc parser phù hợp nguồn
- `pandas` cho metadata pipeline

### NLP / embedding / rerank
- `sentence-transformers`
- `transformers`
- reranker cross-encoder

### Vector DB
- **FAISS**

### Graph DB
- **Neo4j**

### Orchestration / pipeline
- code Python module hóa rõ ràng
- chưa cần Airflow/LangGraph ở pha đầu

### Frontend
- web UI tối giản bằng React hoặc Next.js
- hoặc Streamlit nếu cần demo nhanh

### LLM serving
- API model bên ngoài hoặc local inference tùy tài nguyên

---

## 7.3 Vì sao system design này là hợp lý

### Không quá nhẹ đến mức thiếu GraphRAG thật
Vì có đủ:
- KG
- hybrid retrieval
- graph expansion
- context organization
- generation
- citation/safety

### Không quá nặng đến mức quá sức 1 người
Vì tránh:
- training lớn end-to-end
- nhiều database dư thừa
- multi-agent orchestration
- graph neural network phức tạp

### Bám sát bằng chứng từ paper
- paper xây KG cho legal cases cho thấy **graph giúp retrieval tốt hơn BM25 thuần**
- paper CLKG 2024 cho thấy **LLM/knowledge-enhanced extraction giúp tăng chất lượng triple extraction rõ rệt**
- paper KG2RAG 2025 cho thấy **graph-guided expansion + context organization cải thiện retrieval quality và response quality**

---

## 8. Kỹ thuật nào nên dùng, kỹ thuật nào chưa nên dùng

## 8.1 Nên dùng ngay
- rule-based extraction cho phần cấu trúc ổn định
- LLM-assisted extraction có schema
- Neo4j
- FAISS
- BM25 + dense hybrid retrieval
- graph-guided expansion 1-hop
- cross-encoder reranking
- prompt-based controlled generation

## 8.2 Chỉ cân nhắc sau nếu còn thời gian
- query rewriting
- self-reflection answer verification
- adaptive hop expansion
- legal-specific fine-tuning cho reranker
- graph embeddings/GNN

## 8.3 Chưa nên dùng trong phase đầu
- training LLM mới
- xây ontology quá lớn
- microservices phức tạp
- agentic workflow nhiều bước
- graph community summarization kiểu GraphRAG tổng quát cho corpus nhỏ

---

## 9. Đánh giá hệ thống

## 9.1 Đánh giá extraction
- entity precision/recall/F1
- relation precision/recall/F1

## 9.2 Đánh giá retrieval
- Recall@k
- Precision@k
- Evidence F1
- có retrieve được điều luật đúng không

## 9.3 Đánh giá generation
- answer correctness
- citation correctness
- faithfulness / groundedness
- expert review nhỏ nếu có thể

## 9.4 So sánh ablation nên có
1. BM25 only
2. Dense only
3. Hybrid RAG
4. Hybrid + graph expansion
5. Full GraphRAG

Như vậy sẽ chứng minh phần graph thực sự tạo giá trị.

---

## 10. Kế hoạch triển khai theo pha

## Pha 1 – Corpus & schema
- chốt 15–25 tội danh
- thu thập luật, bản án
- thiết kế ontology tối thiểu

## Pha 2 – Structuring & extraction
- normalize tài liệu
- chunking theo cấu trúc pháp lý
- extract entity/relation
- tạo tập gold nhỏ

## Pha 3 – KG & index
- build Neo4j
- build FAISS
- BM25 index
- chunk-to-entity linking

## Pha 4 – Query pipeline
- query understanding
- hybrid retrieval
- graph expansion
- context organization
- generation

## Pha 5 – Evaluation & demo
- test set
- ablation
- UI demo
- hoàn thiện báo cáo

---

## 11. Kiến trúc cuối cùng được đề xuất

### Tóm tắt một câu
**Một hệ thống Hybrid Legal GraphRAG gồm corpus pháp lý đã cấu trúc + Neo4j legal KG + FAISS semantic index + hybrid retrieval + graph-guided expansion + reranked legal context + LLM sinh câu trả lời có citation.**

### Điểm mạnh chính
- đúng tinh thần GraphRAG thật sự
- bám paper và kỹ thuật đã có kết quả tốt
- không lan man, không over-engineering
- phù hợp khả năng triển khai cá nhân trong thời gian ngắn

---

## 12. Gợi ý stack chốt

- **Ngôn ngữ chính**: Python
- **API**: FastAPI
- **Graph DB**: Neo4j
- **Vector index**: FAISS
- **Lexical retrieval**: BM25 / rank-bm25 / Elasticsearch nếu cần
- **Embedding**: sentence-transformers / bge family
- **Reranker**: cross-encoder reranker
- **LLM**: model mạnh hỗ trợ tiếng Việt và long context
- **Frontend demo**: Streamlit hoặc React
- **Containerization**: Docker Compose

---

## 13. Chốt định hướng

Đề tài này không nên được triển khai như “chatbot + vài file luật + vector search”.

Nó nên được triển khai như:

**Legal corpus có cấu trúc**  
→ **Legal knowledge graph**  
→ **Hybrid retrieval**  
→ **Graph-guided expansion**  
→ **Context organization**  
→ **LLM answer with citation and safety constraints**

Đó là pipeline end-to-end hợp lý nhất cho đề tài ở quy mô nghiên cứu cá nhân.

