# Báo cáo phân tích code pipeline BLHS GraphRAG

Tài liệu này phân tích toàn bộ repo theo các phần của pipeline thay vì theo từng file rời rạc. Mục tiêu là giúp người đọc nhìn được mỗi bước trong hệ thống dùng file code nào, nhận input gì, tạo output gì và đóng vai trò gì trong luồng GraphRAG hỏi đáp Bộ luật Hình sự.

## 1. Tổng quan kiến trúc

Repo triển khai một hệ thống GraphRAG cho pháp luật hình sự Việt Nam với hai pha chính:

- **Offline phase**: chuyển văn bản BLHS từ HTML/text thành dữ liệu cấu trúc, trích xuất thực thể pháp lý, xây dựng knowledge graph, import vào Neo4j, tạo chunk và index truy hồi.
- **Online phase**: nhận câu hỏi người dùng, truy hồi hybrid BM25 + FAISS, neo kết quả vào graph, mở rộng graph, chọn context, tổ chức evidence, gọi LLM và trả lời có citation.

Các nhóm code chính:

- `scripts/clean/`: làm sạch HTML và kiểm tra dữ liệu phụ trợ.
- `scripts/extraction/`: parse cấu trúc luật và trích xuất crime/penalty/circumstance.
- `scripts/graph/`: hợp nhất dữ liệu trích xuất thành KG JSONL và import Neo4j.
- `scripts/retrieval/`: build chunk/index và chạy online GraphRAG.
- `scripts/embedding/`: notebook build FAISS dense index.
- `scripts/evaluation/` và `scripts/analysis/`: đánh giá retrieval và phân tích thống kê.
- `backend/app/`: FastAPI backend bọc pipeline thành API lâu sống.
- `frontend/src/`: Next.js UI cho chat, citation, debug và conversation history.

## 2. Pipeline Map

| Bước | Mục tiêu | Code chính | Input | Output/kết quả |
| --- | --- | --- | --- | --- |
| Raw input | Lưu nguồn BLHS | `data/raw/blhs_2015.html`, `data/raw/muclucboluathinhsu.pdf` | HTML/PDF nguồn | Nguồn thô cho offline pipeline |
| Clean HTML | Tách text sạch từ HTML | `scripts/clean/clean_html.py` | `data/raw/blhs_2015.html` | `data/processed/blhs_full_text.txt` |
| Parse cấu trúc cấp cao | Nhận diện phần/chương/mục/tiểu mục | `scripts/extraction/parse_structure.py` | `blhs_full_text.txt` | `data/processed/structure/*.jsonl` |
| Parse điều/khoản/điểm | Tạo legal units chi tiết | `scripts/extraction/parse_articles_clauses_points.py` | `blhs_full_text.txt` | `law_articles.jsonl`, `law_clauses.jsonl`, `law_points.jsonl` |
| Classify article | Gán loại điều luật | `classify_article.py`, `merge_article_type.py` | `law_articles.jsonl` | `law_articles_classified.jsonl`, `law_articles_merged.jsonl` |
| Extract crime | Tạo node/edge tội danh | `extract_crimes.py` | Articles + chapters | `crime_nodes.jsonl`, `crime_edges.jsonl` |
| Extract penalty | Tạo loại hình phạt/khung hình phạt | `extract_penalty.py` | Clauses + points | `penalty_nodes.jsonl`, `penalty_edges.jsonl` |
| Extract circumstance | Tạo tình tiết định khung/giảm nhẹ/tăng nặng | `extract_circumstances.py` | Points + penalty data | `circumstance_nodes.jsonl`, circumstance edges |
| Build KG | Hợp nhất node/edge toàn hệ | `scripts/graph/build_full_kg.py`, `ontology.yaml` | Processed JSONL | `data/kg/kg_nodes.jsonl`, `kg_edges.jsonl`, validation report |
| Import KG | Đưa KG vào Neo4j | `scripts/graph/import_kg_to_neo4j.py` | KG JSONL | Neo4j graph + `neo4j_import_report.json` |
| Build chunks | Tạo chunk truy hồi và liên kết KG | `scripts/retrieval/build_blhs_chunks.py` | Neo4j graph | `blhs_chunks_all.jsonl`, chunk nodes/edges |
| Import chunk metadata | Tạo `Chunk` node và edge trong Neo4j | `import_blhs_chunk_metadata_to_neo4j.py` | chunk nodes/edges | Neo4j `(:Chunk)-[:REPRESENTS|MENTIONS]->(...)` |
| Build BM25 | Tạo lexical index | `build_blhs_bm25_index.py` | `blhs_chunks_all.jsonl` | `blhs_bm25.pkl`, `blhs_bm25_mapping.json` |
| Build FAISS | Tạo dense vector index | `scripts/embedding/build_blhs_faiss_index.ipynb` | chunks | `blhs_faiss.index`, `blhs_faiss_mapping.json` |
| Online retrieve | Truy hồi BM25 + dense + RRF | `hybrid_retrieve_blhs.py` | query + indexes | ranked chunks |
| Graph grounding | Neo chunk vào KG nodes | `graph_grounding_blhs.py` | retrieved chunk ids | grounded legal nodes |
| Graph expansion | Mở rộng quan hệ pháp lý | `graph_expansion_blhs.py` | grounded nodes | expanded nodes/edges + supporting chunks |
| Context selection | Chọn evidence phù hợp | `collect_context_blhs.py` | query + expansion | selected/rejected chunks + focus |
| Context organization | Tạo prompt context/citation map | `organize_context_blhs.py` | selected chunks | organized context |
| Answer generation | Gọi Groq/Ollama sinh đáp án | `answer_generation_blhs.py` | organized context | answer + citation sanity check |
| Orchestration | Chạy end-to-end online phase | `run_online_graphrag_blhs.py` | query + config | final response JSON |
| Backend API | Cung cấp API chat/conversation | `backend/app/*` | HTTP requests | JSON response cho frontend |
| Frontend UI | Chat UI và hiển thị citation/debug | `frontend/src/*` | API response | Web app Next.js |
| Evaluation/deploy | Đánh giá và đóng gói chạy | `scripts/evaluation/*`, `Dockerfile.backend`, `docker-compose.yml` | chunks/questions/config | metrics, Docker services |

## 3. Offline Pipeline: clean và parse văn bản

### 3.1 Clean HTML

**Code chính**: `scripts/clean/clean_html.py`

Script này đọc `RAW_HTML_PATH = data/raw/blhs_2015.html`, dùng `BeautifulSoup` để lấy nội dung từ HTML, chuẩn hóa khoảng trắng bằng `normalize_text()`, rồi ghi `OUTPUT_PATH = data/processed/blhs_full_text.txt`.

Hàm quan trọng:

- `normalize_text(text)`: gom khoảng trắng, bỏ dòng rỗng và chuẩn hóa line.
- `clean_html()`: entrypoint xử lý HTML, tìm vùng nội dung luật, tạo thư mục output và ghi text UTF-8.

Vai trò trong pipeline: đây là bước chuyển dữ liệu từ web/raw HTML sang text tuyến tính để các parser regex phía sau hoạt động ổn định. Nếu repo đã có sẵn `data/processed/blhs_full_text.txt`, README cho phép bỏ qua bước này.

### 3.2 Parse cấu trúc cấp cao

**Code chính**: `scripts/extraction/parse_structure.py`

Script đọc `data/processed/blhs_full_text.txt` và tạo các record phần/chương/mục/tiểu mục trong `data/processed/structure/`.

Hàm quan trọng:

- `normalize_line()`: chuẩn hóa từng dòng trước khi match heading.
- `make_id()`: tạo id ổn định cho các đơn vị cấu trúc.
- `is_heading_title_candidate()`: lọc dòng có khả năng là tiêu đề.
- `parse_high_level_structure()`: logic chính để nhận diện `Part`, `Chapter`, `Section`, `Subsection`, duy trì quan hệ cha-con và xuất JSONL.

Output chính:

- `law_parts.jsonl`
- `law_chapters.jsonl`
- `law_sections.jsonl`
- `law_subsections.jsonl`
- `law_high_level_structure.jsonl`

Vai trò trong pipeline: cung cấp khung phân cấp để các điều luật và tội danh được gắn vào chương/mục tương ứng khi build KG.

### 3.3 Parse điều/khoản/điểm

**Code chính**: `scripts/extraction/parse_articles_clauses_points.py`

Script cũng đọc `blhs_full_text.txt`, nhưng tập trung ở cấp chi tiết: điều, khoản, điểm. Kết quả nằm trong `data/processed/detail/`.

Hàm quan trọng:

- `parse_blhs_text()`: entrypoint parse text thành article/clause/point.
- `append_text()`: nối các dòng nội dung kéo dài vào record hiện tại.
- `make_id()`: tạo id như `article_173`, `clause_173_2`, `point_173_2_a`.
- `write_jsonl()`: ghi từng nhóm record.

Output chính:

- `law_articles.jsonl`
- `law_clauses.jsonl`
- `law_points.jsonl`

Vai trò trong pipeline: đây là lớp dữ liệu pháp lý lõi. Hầu hết các bước sau như crime extraction, penalty extraction, chunking và citation đều dựa vào `article_no`, `clause_no`, `point_no`, `text` và `citation_label` từ bước này.

## 4. Offline Pipeline: trích xuất thực thể pháp lý

### 4.1 Classify article

**Code chính**: `scripts/extraction/classify_article.py`, `scripts/extraction/merge_article_type.py`

`classify_article.py` đọc `law_articles.jsonl`, phân loại điều luật bằng rule-based logic và có thể dùng Ollama để tăng chất lượng. Kết quả ghi `law_articles_classified.jsonl` và cache LLM ở `article_classification_cache_ollama.json`.

Hàm quan trọng:

- `rule_classify_with_confidence(article)`: phân loại theo luật thủ công và trả confidence.
- `build_prompt(article)`: tạo prompt cho LLM.
- `call_ollama()`, `classify_with_ollama()`: gọi model local nếu khả dụng.
- `classify_article()`: phối hợp rule + LLM.

`merge_article_type.py` ghép kết quả phân loại vào article gốc và tạo `law_articles_merged.jsonl`. Theo README, file merged có thể được copy đè lên `law_articles.jsonl` để các bước sau đọc được `article_type`.

Vai trò trong pipeline: `article_type` giúp phân biệt nhóm điều tội phạm, điều định nghĩa, điều về hình phạt, điều thủ tục/khái quát. Điều này ảnh hưởng tới extraction và chunk semantic.

### 4.2 Extract crimes

**Code chính**: `scripts/extraction/extract_crimes.py`

Script đọc `law_articles.jsonl` và `law_chapters.jsonl`, tạo node tội danh và edge liên kết tới điều luật/chương.

Hàm quan trọng:

- `normalize_crime_name(title)`: chuẩn hóa tên tội từ tiêu đề điều.
- `infer_legal_subject(article)`: suy luận chủ thể áp dụng như cá nhân/pháp nhân.
- `make_crime_node(article)`: tạo node `Crime`.
- `make_edge()`: tạo quan hệ như `DEFINED_IN`, `BELONGS_TO_CHAPTER`, `APPLIES_TO`.
- `validate_crime_outputs()`: kiểm tra output.
- `extract_crimes()`: pipeline chính.

Output chính:

- `data/processed/detail/crime/crime_nodes.jsonl`
- `data/processed/detail/crime/crime_edges.jsonl`
- `data/processed/detail/crime/law_articles_with_crimes.jsonl`

Vai trò trong pipeline: biến các điều tội phạm thành thực thể graph để truy vấn theo tên tội, chương và chủ thể áp dụng.

### 4.3 Extract penalties

**Code chính**: `scripts/extraction/extract_penalty.py`

Script đọc `law_clauses.jsonl` và `law_points.jsonl`, phát hiện span hình phạt bằng regex/rule, phân loại loại hình phạt, parse khoảng thời gian/tiền và sinh node/edge penalty.

Hàm/lớp quan trọng:

- `Penalty`: dataclass chứa penalty id, type, text, min/max, money values, source và confidence.
- `detect_clause_penalty_spans()`, `detect_point_catalog_penalty_spans()`, `detect_penalty_spans()`: phát hiện đoạn mô tả hình phạt.
- `classify_penalty_type(span)`: phân loại tù, cải tạo không giam giữ, phạt tiền, tử hình, bổ sung, v.v.
- `parse_range(span, penalty_type)`: bóc tách min/max duration hoặc money range.
- `infer_penalty_role()`, `infer_penalty_node_kind()`, `infer_penalty_relation()`: quyết định là `PenaltyType`, `PenaltyFrame` hay `AdditionalPenalty`.
- `build_penalty_node()`, `build_penalty_edge()`: tạo JSONL node/edge.
- `should_review()`, `review_reason()`: đánh dấu record nghi vấn để rà soát.
- `run_pipeline()`: xử lý cả clauses và points.

Output chính:

- `law_clauses_with_penalties.jsonl`
- `law_points_with_penalties.jsonl`
- `penalty_nodes.jsonl`
- `penalty_edges.jsonl`
- `penalty_review_suspects.jsonl`

Vai trò trong pipeline: tạo tầng dữ liệu hình phạt có cấu trúc, giúp trả lời câu hỏi về mức phạt, khung phạt, phạt bổ sung và liên kết giữa khoản/điểm với khung hình phạt.

### 4.4 Extract circumstances

**Code chính**: `scripts/extraction/extract_circumstances.py`

Script đọc points, penalty nodes/edges và clauses để tách tình tiết định khung, tình tiết giảm nhẹ/tăng nặng hoặc tình tiết liên quan tới sentencing.

Hàm quan trọng:

- `clean_circumstance_text()`, `canonicalize_circumstance()`, `normalize_circumstance_text()`: chuẩn hóa nội dung tình tiết.
- `build_clause_indexes()`, `build_penalty_frame_index()`: dựng index để biết clause nào có penalty frame.
- `classify_point_role()`: phân loại point là tình tiết định khung hay sentencing circumstance.
- `make_qualifying_node()`, `make_sentencing_node()`: tạo node `QualifyingCircumstance` hoặc `SentencingCircumstance`.
- `make_edge()`: tạo các quan hệ `DESCRIBES_CIRCUMSTANCE`, `HAS_QUALIFYING_CIRCUMSTANCE`, `APPLIES_WHEN`, `AFFECTS_SENTENCING`.
- `validate_outputs()`: kiểm tra consistency.
- `extract_circumstances()`: pipeline chính.

Output chính:

- `circumstance_nodes.jsonl`
- `circumstance_edges.jsonl`
- `clause_circumstance_edges.jsonl`
- `penalty_circumstance_edges.jsonl`
- `law_points_with_circumstances.jsonl`

Vai trò trong pipeline: giúp graph hiểu vì sao một điểm như “có tổ chức” hoặc các tình tiết tăng nặng/giảm nhẹ ảnh hưởng tới khung hình phạt hoặc quyết định hình phạt.

## 5. Knowledge Graph Pipeline

### 5.1 Ontology

**Code chính**: `ontology.yaml`, `md/ontology.md`, `md/kg_ontology_context.md`

`ontology.yaml` định nghĩa node types, id field, properties và relation types. Các node quan trọng gồm `LegalCode`, `Part`, `Chapter`, `LawArticle`, `Clause`, `Point`, `Crime`, `PenaltyType`, `PenaltyFrame`, `AdditionalPenalty`, `QualifyingCircumstance`, `SentencingCircumstance`, `Condition`, `LegalRule`, `JudicialMeasure`, `LegalSubject`, `Chunk`.

Quan hệ quan trọng:

- Cấu trúc luật: `HAS_PART`, `HAS_CHAPTER`, `HAS_SECTION`, `HAS_ARTICLE`, `HAS_CLAUSE`, `HAS_POINT`.
- Tội danh và hình phạt: `DEFINED_IN`, `BELONGS_TO_CHAPTER`, `HAS_PENALTY_FRAME`, `HAS_ADDITIONAL_PENALTY`, `HAS_PENALTY_TYPE`, `APPLIES_TO`.
- Tình tiết: `DESCRIBES_CIRCUMSTANCE`, `HAS_QUALIFYING_CIRCUMSTANCE`, `APPLIES_WHEN`, `AFFECTS_SENTENCING`.
- Chunk: `REPRESENTS`, `MENTIONS`.

Vai trò trong pipeline: là hợp đồng dữ liệu giữa extraction, KG build, Neo4j import, graph expansion và retrieval grounding.

### 5.2 Build full KG

**Code chính**: `scripts/graph/build_full_kg.py`

Script hợp nhất tất cả JSONL từ `data/processed/structure`, `data/processed/detail`, `crime`, `penalty`, `circumstance` thành KG cuối cùng.

Hàm quan trọng:

- `make_node()`, `make_edge()`: chuẩn hóa shape node/edge.
- `load_structure_nodes()`, `load_legal_unit_nodes()`, `load_crime_nodes()`, `load_penalty_nodes()`, `load_circumstance_nodes()`: nạp từng lớp dữ liệu.
- `load_structure_edges()`: tạo edge phân cấp từ structure/detail.
- `convert_existing_edges()`: chuyển edge từ extraction output sang format KG chung.
- `build_penalty_type_edges_from_nodes()`: bổ sung edge giữa penalty frame/additional penalty và penalty type.
- `dedupe_nodes()`, `dedupe_edges()`: loại trùng theo id/relation.
- `validate_kg()`: thống kê và kiểm tra node/edge orphan.
- `build_full_kg()`: entrypoint chính.

Output chính:

- `data/kg/kg_nodes.jsonl`
- `data/kg/kg_edges.jsonl`
- `data/kg/kg_validation_report.json`

Vai trò trong pipeline: đây là bước gom dữ liệu offline thành graph độc lập với Neo4j, có thể kiểm tra, version và import lại.

### 5.3 Import KG vào Neo4j

**Code chính**: `scripts/graph/import_kg_to_neo4j.py`

Script đọc `kg_nodes.jsonl` và `kg_edges.jsonl`, normalize property, tạo constraint, import node/edge theo batch vào Neo4j.

Hàm quan trọng:

- `normalize_node()`, `normalize_edge()`: chuẩn hóa label/type/id/properties.
- `assert_safe_name()`: bảo vệ tên label/relation khi dựng Cypher động.
- `sanitize_property_value()`, `sanitize_properties()`: chỉ giữ property primitive/list primitive phù hợp Neo4j.
- `create_constraints()`: tạo uniqueness constraint theo node id.
- `import_nodes()`, `import_edges()`: import batch.
- `validate_loaded_data()`: kiểm tra dữ liệu trước khi import.
- `import_kg()`: điều phối dry-run hoặc import thật.

CLI quan trọng: `--nodes`, `--edges`, `--uri`, `--user`, `--password`, `--database`, `--clear`, `--dry-run`.

Vai trò trong pipeline: chuyển KG file-based sang Neo4j để graph grounding, graph expansion và backend online phase truy vấn được.

## 6. Chunking và Index Pipeline

### 6.1 Build chunk layer từ Neo4j

**Code chính**: `scripts/retrieval/build_blhs_chunks.py`

Script đọc graph từ Neo4j và tạo chunk text cho truy hồi, đồng thời tạo node/edge metadata để import ngược vào Neo4j.

Lớp/hàm quan trọng:

- `KGData`: dataclass chứa articles, clauses, points, crimes, penalties, circumstances, rules, conditions, measures.
- `Neo4jExporter`: chạy Cypher export từng loại node pháp lý từ Neo4j.
- `BLHSChunkBuilder`: dựng chunk theo cấp article/clause/point và semantic chunk.
- `_build_article_chunks()`, `_build_clause_chunks()`, `_build_point_chunks()`: chunk theo cấu trúc văn bản luật.
- `_build_semantic_crime_chunks()`, `_build_semantic_penalty_frame_chunks()`, `_build_semantic_additional_penalty_chunks()`, `_build_semantic_qualifying_circumstance_chunks()`, `_build_semantic_sentencing_circumstance_chunks()`: chunk theo thực thể ngữ nghĩa.
- `basic_validate()`: kiểm tra chunk/node/edge cơ bản.
- `write_by_type()`: tách chunk theo `chunk_type`.

Output chính:

- `data/processed/chunks/blhs_chunks_all.jsonl`
- `data/processed/chunks/blhs_chunk_nodes.jsonl`
- `data/processed/chunks/blhs_chunk_edges.jsonl`
- `data/processed/chunks/by_type/*.jsonl`
- `blhs_chunk_build_summary.json`

Vai trò trong pipeline: tạo cầu nối giữa vector/lexical retrieval và graph. Mỗi chunk vừa có text để search, vừa có metadata/edge để neo vào node pháp lý.

### 6.2 Import chunk metadata vào Neo4j

**Code chính**: `scripts/retrieval/import_blhs_chunk_metadata_to_neo4j.py`

Script đưa `Chunk` nodes và quan hệ `REPRESENTS`/`MENTIONS` vào Neo4j.

Hàm/lớp quan trọng:

- `normalize_chunk_node()`, `normalize_chunk_edge()`: chuẩn hóa input JSONL.
- `validate_inputs()`: kiểm tra chunk/edge trước import.
- `ChunkMetadataImporter`: quản lý Neo4j driver, constraint/index, import node/edge theo batch.
- `count_by_field()`, `print_summary()`: thống kê import.

Vai trò trong pipeline: làm cho online graph grounding có thể bắt đầu từ chunk id được retrieval trả về rồi đi sang các node luật liên quan.

### 6.3 Build BM25 index

**Code chính**: `scripts/retrieval/build_blhs_bm25_index.py`

Script đọc `blhs_chunks_all.jsonl`, tokenize tiếng Việt pháp lý, thêm legal-field tokens để tăng khả năng match điều/khoản/điểm/tên tội, rồi lưu BM25 pickle và mapping.

Hàm/lớp quan trọng:

- `ChunkRecord`: dataclass đại diện một chunk đã parse.
- `tokenize_vi_legal()`: tokenizer lexical.
- `parse_chunk()`: lấy `chunk_id`, text, metadata từ JSONL.
- `build_legal_field_tokens()`: thêm token từ `article_no`, `clause_no`, `point_no`, `citation_label`, `chunk_type`.
- `build_bm25_text()`: text cuối để index.
- `load_chunks()`: tạo corpus tokenized và mapping docs.
- `test_query()`: kiểm tra nhanh index sau khi build.

Output chính:

- `data/indexes/bm25/blhs_bm25.pkl`
- `data/indexes/bm25/blhs_bm25_mapping.json`

Vai trò trong pipeline: cung cấp lexical retrieval mạnh cho câu hỏi nêu rõ từ khóa pháp lý hoặc điều/khoản.

### 6.4 Build FAISS dense index

**Code chính**: `scripts/embedding/build_blhs_faiss_index.ipynb`

Notebook build dense embedding index từ `blhs_chunks_all.jsonl`, thường dùng model `BAAI/bge-m3`, sau đó ghi FAISS index và mapping.

Output chính:

- `data/indexes/faiss/blhs_faiss.index`
- `data/indexes/faiss/blhs_faiss_mapping.json`

Vai trò trong pipeline: cung cấp semantic retrieval để bắt các câu hỏi diễn đạt tự nhiên, không trùng từ khóa tuyệt đối với văn bản luật.

## 7. Online GraphRAG Pipeline

### 7.1 Hybrid retrieval

**Code chính**: `scripts/retrieval/hybrid_retrieve_blhs.py`

Script nhận query, chạy BM25 và FAISS, sau đó hợp nhất bằng reciprocal rank fusion.

Hàm quan trọng:

- `load_chunk_store()`, `load_bm25()`, `load_bm25_docs()`, `load_faiss_and_docs()`: nạp dữ liệu truy hồi.
- `format_query_for_model()`: thêm prefix phù hợp nếu dùng model kiểu E5.
- `retrieve_bm25()`: lexical search.
- `retrieve_dense()`: encode query và search FAISS.
- `rrf_fusion()`: hợp nhất hai ranking.
- `enrich_results()`: bổ sung text/metadata từ chunk store cho kết quả cuối.

Vai trò trong pipeline: tạo seed chunks đầu tiên cho toàn bộ graph reasoning phía sau.

### 7.2 Graph grounding

**Code chính**: `scripts/retrieval/graph_grounding_blhs.py`

Script nhận chunk ids từ hybrid retrieval hoặc CLI, tìm `(:Chunk)` trong Neo4j và lấy node pháp lý mà chunk `REPRESENTS` hoặc `MENTIONS`.

Hàm/lớp quan trọng:

- `extract_seed_chunk_ids_from_hybrid_json()`: lấy top chunk id từ JSON retrieval.
- `collect_chunk_ids()`: gom chunk ids từ nhiều kiểu input.
- `GraphGrounder`: Neo4j driver và logic grounding.
- `node_record()`, `relation_node_record()`, `dedupe_nodes()`: chuẩn hóa node trả về.

Vai trò trong pipeline: biến kết quả text retrieval thành seed graph nodes có id nội bộ Neo4j để expansion có thể chạy.

### 7.3 Graph expansion

**Code chính**: `scripts/retrieval/graph_expansion_blhs.py`

Script mở rộng từ grounded nodes qua các quan hệ pháp lý đã whitelist trong `DEFAULT_EXPANSION_RELATIONS`.

Hàm/lớp quan trọng:

- `DEFAULT_EXPANSION_RELATIONS`: quan hệ được phép đi qua như `HAS_CLAUSE`, `HAS_POINT`, `HAS_PENALTY_FRAME`, `APPLIES_WHEN`, `DEFINED_IN`.
- `relation_pattern()`: tạo Cypher relationship pattern theo max hops.
- `infer_focus_article_no()`, `filter_seed_nodes_by_article()`: giữ focus article để giảm nhiễu.
- `GraphExpander.expand()`: chạy traversal và gom node/edge.
- `collect_supporting_chunks()`: lấy các chunk liên quan tới legal nodes sau expansion.

Vai trò trong pipeline: bổ sung bối cảnh graph quanh seed, ví dụ từ tội danh sang điều luật, khoản, điểm, khung hình phạt và tình tiết định khung.

### 7.4 Context collection

**Code chính**: `scripts/retrieval/collect_context_blhs.py`

Script nhận query và expansion result, suy luận focus pháp lý, tính điểm candidate chunks và chọn evidence cuối.

Hàm quan trọng:

- `extract_candidate_chunks()`: lấy chunk ứng viên từ `supporting_chunks`.
- `extract_explicit_article_clause_point()`: nhận diện query có nêu điều/khoản/điểm rõ ràng.
- `find_matching_circumstance_focus()`, `infer_focus()`: xác định article/clause/point/circumstance trọng tâm.
- `detect_query_intent()`, `query_intent()`: nhận diện intent về hình phạt, tình tiết, mức phạt bổ sung, v.v.
- `merge_chunk_metadata()`: ghép metadata từ chunk store.
- `classify_role()`: gán vai trò evidence như primary article, focused penalty frame, additional penalty.
- `score_candidate()`, `adjusted_context_score()`: chấm điểm.
- `select_context_chunks()`: chọn top chunks theo role/focus.
- `build_context_payload()`: tạo payload cho bước organize.

Vai trò trong pipeline: là lớp quyết định context nào thực sự đi vào prompt, giảm nhiễu từ graph expansion.

### 7.5 Context organization

**Code chính**: `scripts/retrieval/organize_context_blhs.py`

Script biến selected chunks thành cấu trúc prompt-ready và citation map.

Hàm quan trọng:

- `group_for_role()`: gom evidence theo nhóm chức năng.
- `build_focus_summary()`: tóm tắt focus pháp lý.
- `normalize_chunk_for_output()`: chuẩn hóa chunk cho output.
- `build_citation_map()`: gán citation id `[1]`, `[2]`, ...
- `organize_chunks()`: tạo grouped context.
- `build_prompt_context()`: render context dạng text cho LLM.
- `build_answer_guidelines()`: hướng dẫn trả lời có căn cứ.
- `build_payload()`: output cuối.

Vai trò trong pipeline: chuyển dữ liệu evidence thành prompt có thứ tự, đủ citation và có hướng dẫn sinh câu trả lời.

### 7.6 Answer generation

**Code chính**: `scripts/retrieval/answer_generation_blhs.py`

Script nhận organized context, dựng system/user prompt, gọi LLM provider và kiểm tra citation.

Hàm quan trọng:

- `build_system_prompt()`: quy tắc vai trò pháp lý và ràng buộc trả lời.
- `build_user_prompt()`: đưa organized context vào prompt.
- `call_ollama_generate()`: gọi Ollama local.
- `call_groq_chat()`, `call_groq_chat_stream()`: gọi Groq API.
- `citation_sanity_check()`: kiểm tra citation map và citation xuất hiện trong answer.

Vai trò trong pipeline: sinh câu trả lời cuối có căn cứ từ selected evidence, đồng thời trả metadata usage/timing.

### 7.7 Online orchestrator

**Code chính**: `scripts/retrieval/run_online_graphrag_blhs.py`

Đây là CLI orchestrator chạy end-to-end online phase bằng subprocess theo từng script con.

Hàm quan trọng:

- `step_hybrid_retrieval()`
- `step_graph_grounding()`
- `step_graph_expansion()`
- `step_collect_context()`
- `step_organize_context()`
- `step_answer_generation()`
- `build_citations()`, `build_focus_summary()`, `compact_selected_chunks()`
- `build_final_response()`, `build_error_response()`
- `run_online_graphrag()`

Vai trò trong pipeline: cung cấp đường chạy nghiên cứu/CLI đầy đủ và format final response mà backend cũng tái sử dụng một phần để build response in-memory.

## 8. Backend FastAPI

### 8.1 App, config và schemas

**Code chính**: `backend/app/main.py`, `backend/app/config.py`, `backend/app/schemas.py`

`main.py` tạo FastAPI app, gắn CORS, include routers ở prefix `/api`, khởi tạo `ChatHistoryService` và `ChatService` trong startup, đóng graph service trong shutdown.

`config.py` gom cấu hình từ environment:

- Data/index paths: `CHUNKS_JSONL`, `BM25_INDEX`, `BM25_MAPPING`, `FAISS_INDEX`, `FAISS_MAPPING`.
- Neo4j: `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`.
- Retrieval defaults: `DEFAULT_BM25_TOP_N`, `DEFAULT_DENSE_TOP_N`, `DEFAULT_FINAL_TOP_K`, `DEFAULT_GROUNDING_TOP_K`, `DEFAULT_MAX_HOPS`.
- LLM defaults: `DEFAULT_PROVIDER`, `DEFAULT_MODEL`, `DEFAULT_TEMPERATURE`, `DEFAULT_MAX_TOKENS`, `DEFAULT_TIMEOUT`.

`schemas.py` định nghĩa contract API chính: `ChatRequest`, `ChatResponse`, `Citation`, `FocusSummary`, `SelectedChunk`, conversation schemas, `HealthResponse`, `ModelsResponse`, `ErrorResponse`.

Vai trò trong pipeline: biến output phức tạp của GraphRAG thành schema HTTP ổn định cho frontend.

### 8.2 Routers

**Code chính**: `backend/app/routers/*.py`

- `health.py`: `GET /api/health`, trả status/version.
- `models.py`: `GET /api/models`, trả provider/model list.
- `chat.py`: `POST /api/chat`, tạo/lấy conversation, lưu user message, gọi GraphRAG service, lưu assistant message và trả `ChatResponse`.
- `conversations.py`: CRUD tối thiểu cho conversation history: tạo, list, get detail, delete.

Vai trò trong pipeline: cung cấp lớp HTTP cho frontend và giữ lịch sử chat.

### 8.3 Services

**Code chính**: `backend/app/services/*.py`

- `retrieval_service.py`: load BM25, BM25 mapping, FAISS, FAISS mapping, chunk metadata và `SentenceTransformer` một lần; expose `retrieve()` in-memory có cache LRU đơn giản.
- `graph_service.py`: giữ Neo4j driver lâu sống; triển khai `ground_chunks()`, `expand()`, `collect_supporting_chunks()` bằng Cypher và tái dùng helper từ scripts retrieval.
- `context_service.py`: gọi trực tiếp function từ `collect_context_blhs.py` và `organize_context_blhs.py` thay vì subprocess.
- `llm_service.py`: gọi trực tiếp function từ `answer_generation_blhs.py` để build prompt và gọi Groq/Ollama.
- `chat_service.py`: orchestration in-memory của backend: retrieval -> grounding -> expansion -> collect context -> organize context -> answer generation -> build response.
- `chat_history_service.py`: SQLite persistence cho `conversations` và `messages`, lưu citation/debug JSON.
- `graphrag_service.py`: compatibility alias, `get_graphrag_service()` trả `ChatService`.

Vai trò trong pipeline: backend không chạy orchestrator CLI bằng subprocess nữa; nó nhúng logic pipeline thành service lâu sống để tránh load index/model nhiều lần mỗi request.

## 9. Frontend Next.js

### 9.1 App page và state flow

**Code chính**: `frontend/src/app/page.tsx`

Trang chính là client component. State quan trọng gồm `provider`, `model`, `debug`, `isLoading`, `conversations`, `activeConversationId`, `messages`, `error`.

Luồng chính:

- `refreshConversations()` gọi API list conversations.
- `loadConversation()` tải lịch sử message theo conversation.
- `handleNewChat()` reset state.
- `handleDeleteConversation()` xóa conversation.
- `handleChat(query)` tạo optimistic user message, gọi `api.chat()`, lấy `conversation_id`, reload conversation detail và refresh sidebar.
- `debugToResponse()` biến debug đã lưu trong assistant message thành shape giống `ChatResponse` để hiển thị debug panel.

Vai trò trong pipeline: điều phối UI chat và giữ frontend đồng bộ với conversation history từ backend.

### 9.2 API service và shared types

**Code chính**: `frontend/src/services/api.ts`, `frontend/src/types/chat.ts`

`api.ts` dùng `NEXT_PUBLIC_API_URL` hoặc fallback `http://localhost:8000/api`. Các method chính:

- `health()`
- `getModels()`
- `chat(request)`
- `createConversation(title)`
- `listConversations()`
- `getConversation(conversationId)`
- `deleteConversation(conversationId)`

`parseJsonSafe()` xử lý response rỗng hoặc JSON lỗi. `APIError` chuẩn hóa lỗi HTTP cho UI.

`types/chat.ts` mirror các schema backend ở mức TypeScript: `ChatRequest`, `ChatResponse`, `Citation`, `FocusSummary`, `StoredMessage`, `ConversationSummary`, `ConversationDetail`.

Vai trò trong pipeline: là contract frontend-backend, giúp component không phụ thuộc trực tiếp vào raw fetch.

### 9.3 UI components

**Code chính**: `frontend/src/components/chat/*`, `frontend/src/components/layout/*`

- `ChatInput.tsx`: textarea nhập câu hỏi, submit bằng nút hoặc Ctrl/Cmd+Enter.
- `ModelSelector.tsx`: gọi `/models`, fallback model local nếu API lỗi, đồng bộ provider/model.
- `AnswerPanel.tsx`: parse subset Markdown, render heading/list/paragraph và citation markers `[n]`.
- `CitationPanel.tsx`: hiển thị citation id, label, role, chunk id và source text.
- `DebugPanel.tsx`: panel gập/mở cho focus, timing, request metadata.
- `ConversationSidebar.tsx`: list conversations, chọn/xóa/new chat.
- `AppHeader.tsx`, `MainContainer.tsx`: layout shell.

Vai trò trong pipeline: làm rõ answer/evidence/debug cho người dùng cuối, đặc biệt citation và timing để kiểm tra chất lượng GraphRAG.

## 10. Evaluation, analysis và deployment

### 10.1 Retrieval evaluation

**Code chính**: `scripts/evaluation/retrieval_eval_utils.py`, `compare_lexical_retrieval.py`, `compare_fusion_methods.py`

`retrieval_eval_utils.py` cung cấp metric chung:

- `recall_at_k()`
- `precision_at_k()`
- `hit_at_k()`
- `mrr_at_k()`
- `evaluate_retrieval()`
- `metrics_for_prediction()`

`compare_lexical_retrieval.py` so sánh TF-IDF và BM25 trên bộ `data/eval/retrieval_questions.jsonl`. Nó có `TfidfIndex`, `BM25Index`, validate gold chunk ids và xuất JSON/CSV.

`compare_fusion_methods.py` so sánh weighted-sum fusion và RRF fusion cho BM25 + FAISS. Nó load BM25/FAISS/mapping, encode query bằng `SentenceTransformer`, retrieve dense/BM25, fuse, rồi tính metrics.

Lưu ý: default path trong hai script evaluation còn dùng một số đường dẫn legacy như `data/processed/legal_chunks.jsonl` hoặc `data/indexes/blhs_bm25.pkl`. README đã chạy bằng CLI args override sang `data/processed/chunks/blhs_chunks_all.jsonl`, `data/indexes/bm25/...`, `data/indexes/faiss/...`.

### 10.2 Hybrid retrieval test script

**Code chính**: `scripts/retrieval/test_hybrid_retrieve_chunks.py`

Script này gọi `hybrid_retrieve_blhs.py` cho nhiều câu hỏi mẫu, gom top chunks và viết report Markdown/JSON vào `data/eval/hybrid_retrieval/`.

Vai trò trong pipeline: smoke test cho retrieval layer trước khi chạy GraphRAG đầy đủ.

### 10.3 Penalty analysis

**Code chính**: `scripts/analysis/statistical_penalty.py`

Script đọc penalty JSONL, chuẩn hóa text, trích span và thống kê pattern hình phạt. Đây là công cụ phân tích chất lượng extraction, không phải bước bắt buộc của runtime pipeline.

### 10.4 Docker và deployment

**Code chính**: `Dockerfile.backend`, `frontend/Dockerfile`, `docker-compose.yml`, `DEPLOYMENT.md`, `README.md`

`docker-compose.yml` định nghĩa:

- `backend`: build từ `Dockerfile.backend`, expose `8000`, mount `data` và `scripts`, truyền Neo4j env.
- `frontend`: build từ `frontend/Dockerfile`, expose `3000`, dùng `NEXT_PUBLIC_API_URL=http://localhost:8000/api`.
- `neo4j`: optional service qua profile `with-neo4j`, expose `7687` và `7474`.

README là runbook đầy đủ từ clean HTML, extraction, KG import, chunk/index build, online test, backend và frontend.

## 11. Dòng dữ liệu end-to-end

Luồng dữ liệu tổng quát:

```text
data/raw/blhs_2015.html
  -> scripts/clean/clean_html.py
  -> data/processed/blhs_full_text.txt
  -> parse_structure.py + parse_articles_clauses_points.py
  -> data/processed/structure/*.jsonl + data/processed/detail/*.jsonl
  -> classify/extract_crimes/extract_penalty/extract_circumstances
  -> data/processed/detail/{crime,penalty,circumstance}/*.jsonl
  -> scripts/graph/build_full_kg.py
  -> data/kg/kg_nodes.jsonl + data/kg/kg_edges.jsonl
  -> scripts/graph/import_kg_to_neo4j.py
  -> Neo4j legal graph
  -> scripts/retrieval/build_blhs_chunks.py
  -> data/processed/chunks/*.jsonl
  -> import_blhs_chunk_metadata_to_neo4j.py + BM25/FAISS build
  -> Neo4j Chunk graph + lexical/dense indexes
  -> online GraphRAG retrieval/grounding/expansion/context/generation
  -> backend /api/chat
  -> frontend chat answer + citations + debug
```

## 12. Các điểm cần chú ý khi bảo trì

- **Path và database name cần nhất quán**: README dùng `neo4j` cho Docker community, trong khi một số default backend/script dùng `criminallegalkg`. Khi chạy local cần set `NEO4J_DATABASE` rõ ràng.
- **Backend phụ thuộc artifact offline**: API chat chỉ chạy tốt khi đã có chunks, BM25, FAISS và Neo4j graph/chunk metadata.
- **FAISS mapping là source của embedding model name**: `RetrievalService` đọc `model_name` từ `blhs_faiss_mapping.json`; nếu thiếu sẽ lỗi.
- **Chunk metadata là cầu nối bắt buộc**: nếu chưa import `Chunk` nodes/edges vào Neo4j, graph grounding sẽ không tìm được legal nodes từ retrieval result.
- **Evaluation scripts cần truyền path hiện tại**: nên dùng command trong README thay vì default cũ của script.
- **Backend tối ưu hơn CLI orchestrator**: CLI `run_online_graphrag_blhs.py` phù hợp nghiên cứu và artifact debug; backend service tránh subprocess và reuse index/model/Neo4j connection.

## 13. Tóm tắt vai trò từng nhóm code

| Nhóm | Vai trò chính | Runtime bắt buộc? |
| --- | --- | --- |
| `scripts/clean` | Tạo text sạch từ HTML | Chỉ offline khi rebuild data |
| `scripts/extraction` | Tạo legal units và thực thể pháp lý | Chỉ offline khi rebuild KG |
| `scripts/graph` | Build/import KG | Offline + cần Neo4j cho runtime |
| `scripts/retrieval/build_*` | Tạo chunks/indexes | Offline trước runtime |
| `scripts/retrieval/hybrid/grounding/expansion/context/answer` | Online GraphRAG logic | Có, được CLI và backend dùng |
| `backend/app` | API và service lâu sống | Có, khi chạy web app |
| `frontend/src` | UI chat/citation/debug | Có, khi chạy web app |
| `scripts/evaluation` | Đánh giá retrieval | Không bắt buộc runtime |
| `scripts/analysis` | Phân tích chất lượng extraction | Không bắt buộc runtime |
| Docker/deploy files | Đóng gói và chạy service | Tùy cách deploy |
