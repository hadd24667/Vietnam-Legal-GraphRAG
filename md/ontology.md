Dựa vào code parse cấu trúc, code extract penalty, và kết quả bạn đã chạy, mình đề xuất **ontology chuẩn v1.0** cho hệ thống Legal GraphRAG BLHS như sau.

Mục tiêu của ontology này là:

```text
1. Không lẫn TYPE và INSTANCE.
2. Không lẫn khoản khung hình phạt với điểm tình tiết.
3. Không lẫn hình phạt, biện pháp tư pháp, quy định chung.
4. Dễ build KG bằng JSONL/Neo4j.
5. Dễ link với chunks cho GraphRAG.
```

---

# 1. Ontology là gì trong project này?

Trong project của bạn, **ontology** là bản thiết kế quy định:

```text
- KG có những loại node nào.
- Mỗi node có field gì.
- Có những loại edge nào.
- Node nào được phép nối với node nào.
- Dữ liệu từ file nào sẽ tạo ra node/edge nào.
```

Với BLHS, ontology không nên sinh tự do bằng LLM. Nó phải bám vào cấu trúc pháp luật đã parse được: `Part → Chapter → Section → Subsection → Article → Clause → Point`. Code `parse_structure.py` đã tách high-level structure thành `law_parts.jsonl`, `law_chapters.jsonl`, `law_sections.jsonl`, `law_subsections.jsonl`, `law_high_level_structure.jsonl` . Code `parse_articles_clauses_points.py` cũng đã sinh `law_articles.jsonl`, `law_clauses.jsonl`, `law_points.jsonl` từ text BLHS .

Ngoài ra, hướng KG pháp lý nên là **heterogeneous graph**, tức có nhiều loại node và nhiều loại relation. Tài liệu KG pháp lý tiếng Việt cũng mô tả KG pháp lý như một heterogeneous graph với tập node type và relation type riêng .

---

# 2. Ontology tổng thể đề xuất

## 2.1. Các lớp chính

Ontology nên chia thành 5 layer:

```text
Layer A. Legal Structure
- LegalCode
- Part
- Chapter
- Section
- Subsection
- LawArticle
- Clause
- Point

Layer B. Criminal Law Semantics
- Crime
- LegalSubject
- Circumstance
- Condition

Layer C. Penalty
- PenaltyType
- PenaltyFrame
- AdditionalPenalty

Layer D. Legal Rule / Meta Rule
- LegalRule
- JudicialMeasure

Layer E. RAG
- Chunk
```

Không phải node nào cũng cần build ngay. Nhưng ontology nên thiết kế sẵn để không phải sửa graph nhiều lần.

---

# 3. Core ontology v1.0

## 3.1. LegalCode

Đại diện cho Bộ luật Hình sự 2015 sửa đổi 2017.

```json
{
  "node_type": "LegalCode",
  "code_id": "BLHS_2015",
  "title": "Bộ luật Hình sự 2015",
  "version": "2015 sửa đổi, bổ sung 2017",
  "jurisdiction": "Vietnam",
  "language": "vi"
}
```

Quan hệ:

```text
LegalCode HAS_PART Part
LegalCode HAS_CHAPTER Chapter
LegalCode HAS_ARTICLE LawArticle
```

Vì code của bạn đang parse từ một văn bản luật duy nhất, `LegalCode` có thể là root node.

---

## 3.2. Part

Đại diện cho “Phần thứ nhất”, “Phần thứ hai”...

```json
{
  "node_type": "Part",
  "part_id": "BLHS_PHAN_1",
  "part_no": "1",
  "title": "Phần thứ nhất ..."
}
```

Nguồn: `law_parts.jsonl`.

Quan hệ:

```text
LegalCode HAS_PART Part
Part HAS_CHAPTER Chapter
```

---

## 3.3. Chapter

Đại diện cho chương.

```json
{
  "node_type": "Chapter",
  "chapter_id": "BLHS_CHUONG_XVI",
  "chapter_no": "XVI",
  "title": "CÁC TỘI XÂM PHẠM SỞ HỮU"
}
```

Nguồn: `law_chapters.jsonl`.

Quan hệ:

```text
Part HAS_CHAPTER Chapter
Chapter HAS_SECTION Section
Chapter HAS_ARTICLE LawArticle
```

Trong code `parse_structure.py`, `chapter` có `chapter_id`, `chapter_no`, `title`, và parent part metadata .

---

## 3.4. Section

Đại diện cho mục.

```json
{
  "node_type": "Section",
  "section_id": "BLHS_CHUONG_XII_MUC_4",
  "section_no": "4",
  "title": "HÌNH PHẠT"
}
```

Nguồn: `law_sections.jsonl`.

Quan hệ:

```text
Chapter HAS_SECTION Section
Section HAS_SUBSECTION Subsection
Section HAS_ARTICLE LawArticle
```

---

## 3.5. Subsection

Đại diện cho tiểu mục.

```json
{
  "node_type": "Subsection",
  "subsection_id": "BLHS_CHUONG_XII_MUC_5_TIEUMUC_1",
  "subsection_no": "1",
  "title": "..."
}
```

Nguồn: `law_subsections.jsonl`.

Quan hệ:

```text
Section HAS_SUBSECTION Subsection
Subsection HAS_ARTICLE LawArticle
```

Code hiện tại đã có logic tạo `subsection_id`, `subsection_no`, parent section/chapter/part metadata .

---

# 4. LawArticle / Clause / Point

Đây là xương sống của KG.

## 4.1. LawArticle

Đại diện cho Điều luật.

```json
{
  "node_type": "LawArticle",
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "title": "Tội trộm cắp tài sản",
  "article_type": "crime_article",
  "chapter_no": "XVI",
  "chapter_title": "CÁC TỘI XÂM PHẠM SỞ HỮU",
  "section_no": null,
  "section_title": null,
  "subsection_no": null,
  "subsection_title": null,
  "citation_label": "Điều 173 Bộ luật Hình sự 2015"
}
```

Nguồn:

```text
data/processed/detail/law_articles.jsonl
```

Quan hệ:

```text
Chapter HAS_ARTICLE LawArticle
Section HAS_ARTICLE LawArticle
Subsection HAS_ARTICLE LawArticle
LawArticle HAS_CLAUSE Clause
Crime DEFINED_IN LawArticle
```

`parse_articles_clauses_points.py` tạo `article_id`, `article_no`, `title`, `chapter_no`, `chapter_title`, `section_no`, `subsection_no`, `text`, `citation_label` cho article .

### Field `article_type`

Bạn đã có phân loại:

```text
general_article
crime_article
```

Nên đưa thẳng vào `LawArticle`.

```json
{
  "article_type": "crime_article"
}
```

---

## 4.2. Clause

Đại diện cho Khoản.

```json
{
  "node_type": "Clause",
  "clause_id": "BLHS_DIEU_173_KHOAN_2",
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "clause_no": "2",
  "text": "2. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm: ...",
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015",
  "clause_role": "penalty_frame_clause"
}
```

Nguồn:

```text
data/processed/detail/law_clauses.jsonl
data/processed/detail/penalty/law_clauses_with_penalties.jsonl
```

Quan hệ:

```text
LawArticle HAS_CLAUSE Clause
Clause HAS_POINT Point
Clause HAS_PENALTY_FRAME PenaltyFrame
Clause HAS_ADDITIONAL_PENALTY AdditionalPenalty
Clause HAS_CIRCUMSTANCE Circumstance
```

Trong parser, clause đã có `clause_id`, `article_id`, `article_no`, `clause_no`, metadata chương/mục/tiểu mục, `text`, `citation_label` .

### `clause_role` nên có

Đây là field cực quan trọng cho KG sạch:

```text
basic_penalty_frame
aggravated_penalty_frame
additional_penalty_clause
general_rule_clause
catalog_clause
unknown
```

Cách suy luận ban đầu:

```python
if article_type == "crime_article" and has primary PenaltyFrame:
    if clause_no == "1":
        clause_role = "basic_penalty_frame"
    else:
        clause_role = "aggravated_penalty_frame"

if has AdditionalPenalty:
    clause_role = "additional_penalty_clause"

if article_no in {"32", "33", "98"}:
    clause_role = "catalog_clause"
```

---

## 4.3. Point

Đại diện cho Điểm.

```json
{
  "node_type": "Point",
  "point_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
  "article_id": "BLHS_DIEU_173",
  "clause_id": "BLHS_DIEU_173_KHOAN_2",
  "article_no": "173",
  "clause_no": "2",
  "point_no": "a",
  "text": "a) Có tổ chức;",
  "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015",
  "point_role": "circumstance"
}
```

Nguồn:

```text
data/processed/detail/law_points.jsonl
data/processed/detail/penalty/law_points_with_penalties.jsonl
```

Quan hệ:

```text
Clause HAS_POINT Point
Point DESCRIBES_CIRCUMSTANCE Circumstance
Point DEFINES_PENALTY_TYPE PenaltyType
```

Quan trọng: `Point DEFINES_PENALTY_TYPE` chỉ dùng cho Điều 32, 33, 98; còn point của tội danh không extract penalty mà để cho circumstance. Điều này đã đúng với thiết kế trong `extract_penalty.py`: point-level extraction chỉ dùng cho PenaltyType catalog ở Điều 32, 33, 98 và không extract penalty frame từ point của crime article .

### `point_role` nên có

```text
circumstance
catalog_penalty_type
condition
reference_list_item
unknown
```

Rule ban đầu:

```python
if article_no in {"32", "33", "98"} and has PenaltyType:
    point_role = "catalog_penalty_type"
elif article_type == "crime_article":
    point_role = "circumstance"
else:
    point_role = "condition_or_rule_item"
```

---

# 5. Crime ontology

## 5.1. Crime

Đại diện cho tội danh.

```json
{
  "node_type": "Crime",
  "crime_id": "CRIME_BLHS_173",
  "name": "Tội trộm cắp tài sản",
  "article_no": "173",
  "article_id": "BLHS_DIEU_173",
  "chapter_no": "XVI",
  "chapter_title": "CÁC TỘI XÂM PHẠM SỞ HỮU",
  "legal_subject": "individual_or_entity",
  "source": "article_title"
}
```

Nguồn:

```text
law_articles.jsonl
article_type == crime_article
```

Quan hệ:

```text
Crime DEFINED_IN LawArticle
Crime BELONGS_TO_CHAPTER Chapter
Crime HAS_PENALTY_FRAME PenaltyFrame
Crime HAS_ADDITIONAL_PENALTY AdditionalPenalty
```

Quan hệ `Crime HAS_PENALTY_FRAME` có thể được suy ra từ:

```text
Crime → LawArticle → Clause → PenaltyFrame
```

Không bắt buộc materialize ngay, nhưng nên tạo nếu bạn muốn query nhanh.

---

# 6. Penalty ontology

Phần này là nơi bạn đã xử lý rất tốt.

Code penalty hiện tại đã tách:

```text
PenaltyType
PenaltyFrame
AdditionalPenalty
```

bằng field `penalty_node_kind`:

```text
catalog_type
penalty_frame
additional_penalty
```

và relation:

```text
DEFINES_PENALTY_TYPE
HAS_PENALTY_FRAME
HAS_ADDITIONAL_PENALTY
```

Code `extract_penalty.py` cũng sinh `penalty_nodes.jsonl`, `penalty_edges.jsonl`, giữ `penalty_text`, `penalty_min`, `penalty_max`, numeric values và edge relation/target type tương ứng .

---

## 6.1. PenaltyType

Đại diện cho **loại hình phạt**, không phải khung cụ thể.

Ví dụ:

```json
{
  "node_type": "PenaltyType",
  "penalty_type_id": "PENALTY_TYPE_IMPRISONMENT",
  "penalty_type": "imprisonment",
  "penalty_label": "Phạt tù có thời hạn",
  "penalty_group": "main",
  "applies_to": "individual",
  "defined_in_article_no": "32",
  "defined_in_source_id": "BLHS_DIEU_32_KHOAN_1_DIEM_E"
}
```

Nguồn:

```text
Điều 32
Điều 33
Điều 98
```

Tại sao chỉ 32/33/98?

```text
- Điều 32: hệ thống hình phạt cho cá nhân.
- Điều 33: hệ thống hình phạt cho pháp nhân thương mại.
- Điều 98: hình phạt áp dụng đối với người dưới 18 tuổi.
```

Đây là `catalog_type`, tức ontology-level type. Không tạo `PenaltyType` mới từ từng điều tội danh, tránh duplicate.

Quan hệ:

```text
Point DEFINES_PENALTY_TYPE PenaltyType
Clause DEFINES_PENALTY_TYPE PenaltyType
PenaltyFrame HAS_PENALTY_TYPE PenaltyType
AdditionalPenalty HAS_PENALTY_TYPE PenaltyType
PenaltyType APPLIES_TO LegalSubject
```

---

## 6.2. PenaltyFrame

Đại diện cho **khung hình phạt cụ thể** trong khoản của điều tội danh.

```json
{
  "node_type": "PenaltyFrame",
  "penalty_frame_id": "PENALTY_FRAME_BLHS_173_2_1",
  "penalty_type": "imprisonment",
  "penalty_label": "Phạt tù có thời hạn",
  "penalty_min": "2 năm",
  "penalty_max": "7 năm",
  "penalty_min_value": 2,
  "penalty_min_unit": "year",
  "penalty_max_value": 7,
  "penalty_max_unit": "year",
  "is_primary": true,
  "article_no": "173",
  "clause_no": "2",
  "source_level": "clause",
  "penalty_text": "thì bị phạt tù từ 02 năm đến 07 năm"
}
```

Nguồn:

```text
law_clauses_with_penalties.jsonl
penalty_node_kind == penalty_frame
```

Quan hệ:

```text
Clause HAS_PENALTY_FRAME PenaltyFrame
PenaltyFrame HAS_PENALTY_TYPE PenaltyType
PenaltyFrame APPLIES_WHEN Circumstance
```

`APPLIES_WHEN` sẽ build sau khi extract circumstance từ point.

---

## 6.3. AdditionalPenalty

Đại diện cho hình phạt bổ sung trong khoản cuối của điều tội danh.

```json
{
  "node_type": "AdditionalPenalty",
  "additional_penalty_id": "ADDITIONAL_PENALTY_BLHS_173_5_1",
  "penalty_type": "fine",
  "penalty_label": "Phạt tiền",
  "penalty_min": "5.000.000 đồng",
  "penalty_max": "50.000.000 đồng",
  "money_min_value": 5000000,
  "money_max_value": 50000000,
  "is_additional": true,
  "article_no": "173",
  "clause_no": "5",
  "penalty_text": "còn có thể bị phạt tiền từ 5.000.000 đồng đến 50.000.000 đồng"
}
```

Quan hệ:

```text
Clause HAS_ADDITIONAL_PENALTY AdditionalPenalty
AdditionalPenalty HAS_PENALTY_TYPE PenaltyType
Crime HAS_ADDITIONAL_PENALTY AdditionalPenalty
```

Không nên gộp AdditionalPenalty vào PenaltyFrame vì chức năng pháp lý khác nhau.

---

# 7. Circumstance / Condition ontology

Đây là bước tiếp theo bạn nên làm.

## 7.1. Circumstance

Đại diện cho tình tiết định khung trong point của crime article.

Ví dụ:

```json
{
  "node_type": "Circumstance",
  "circumstance_id": "CIRC_BLHS_173_2_A",
  "text": "Có tổ chức",
  "normalized_text": "có tổ chức",
  "circumstance_type": "aggravating",
  "article_no": "173",
  "clause_no": "2",
  "point_no": "a",
  "source_point_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A"
}
```

Nguồn:

```text
law_points.jsonl
article_type == crime_article
point_role == circumstance
```

Quan hệ:

```text
Point DESCRIBES_CIRCUMSTANCE Circumstance
Clause HAS_CIRCUMSTANCE Circumstance
PenaltyFrame APPLIES_WHEN Circumstance
```

Quan trọng:

```text
Point không trực tiếp có PenaltyFrame.
Point chỉ mô tả Circumstance.
Circumstance dẫn về Clause.
Clause dẫn đến PenaltyFrame.
```

Ví dụ query:

```text
"Trộm cắp có tổ chức bị phạt thế nào?"
```

Graph đi:

```text
Circumstance("có tổ chức")
→ Point_173_2_a
→ Clause_173_2
→ PenaltyFrame_173_2
```

---

## 7.2. Condition

Dùng cho các điều kiện không hẳn là tình tiết định khung tội danh, ví dụ điều kiện áp dụng miễn/giảm, thời hiệu, người dưới 18 tuổi.

```json
{
  "node_type": "Condition",
  "condition_id": "COND_BLHS_62_2_A",
  "text": "Sau khi bị kết án đã lập công",
  "condition_type": "exemption_condition",
  "source_point_id": "..."
}
```

Quan hệ:

```text
Point DESCRIBES_CONDITION Condition
LegalRule HAS_CONDITION Condition
```

---

# 8. LegalRule / JudicialMeasure ontology

Không nên đưa mọi dòng review suspect vào penalty. Nhưng không nên bỏ vĩnh viễn. Có thể build sau dưới dạng LegalRule.

## 8.1. LegalRule

Đại diện cho quy định chung: miễn hình phạt, giảm hình phạt, tổng hợp hình phạt, xóa án tích, thời hiệu, án treo...

```json
{
  "node_type": "LegalRule",
  "rule_id": "RULE_BLHS_65_1",
  "rule_type": "suspended_sentence",
  "text": "Khi xử phạt tù không quá 03 năm...",
  "article_no": "65",
  "clause_no": "1",
  "citation_label": "Khoản 1 Điều 65 Bộ luật Hình sự 2015"
}
```

Quan hệ:

```text
Clause DEFINES_LEGAL_RULE LegalRule
LegalRule MODIFIES_PENALTY_TYPE PenaltyType
LegalRule HAS_CONDITION Condition
```

Ví dụ Điều 65 không phải PenaltyFrame, nhưng là rule về án treo.

---

## 8.2. JudicialMeasure

Đại diện cho biện pháp tư pháp như tịch thu vật/tiền, trả lại tài sản, bắt buộc chữa bệnh.

```json
{
  "node_type": "JudicialMeasure",
  "measure_id": "JM_BLHS_46_1_A",
  "measure_type": "confiscation_of_objects_or_money",
  "text": "Tịch thu vật, tiền trực tiếp liên quan đến tội phạm",
  "source_point_id": "..."
}
```

Quan hệ:

```text
Point DEFINES_JUDICIAL_MEASURE JudicialMeasure
Clause HAS_JUDICIAL_MEASURE JudicialMeasure
```

Không trộn `JudicialMeasure` với `AdditionalPenalty`, vì “tịch thu vật, tiền trực tiếp liên quan đến tội phạm” khác với “tịch thu tài sản”.

---

# 9. LegalSubject ontology

Dùng để phân biệt:

```text
individual
commercial_legal_entity
juvenile
```

```json
{
  "node_type": "LegalSubject",
  "subject_id": "SUBJECT_INDIVIDUAL",
  "subject_type": "individual",
  "label": "Cá nhân"
}
```

Quan hệ:

```text
PenaltyType APPLIES_TO LegalSubject
PenaltyFrame APPLIES_TO LegalSubject
LawArticle APPLIES_TO LegalSubject
Crime APPLIES_TO LegalSubject
```

Rule ban đầu:

```python
if article_no in 76..89 or chapter_title contains "PHÁP NHÂN THƯƠNG MẠI":
    subject = "commercial_legal_entity"
elif article_no in 90..107 or chapter_title contains "NGƯỜI DƯỚI 18 TUỔI":
    subject = "juvenile"
else:
    subject = "individual"
```

---

# 10. Chunk ontology

Vì đây là GraphRAG, `Chunk` phải là node riêng hoặc ít nhất là object index có link đến KG.

KG2RAG nhấn mạnh việc tạo liên kết giữa chunks và KG trong offline processing, trong đó mỗi triplet có thể gắn với chunk nguồn `c`, và việc chunk-KG association có thể xây một lần rồi dùng cho retrieval/expansion . Tài liệu cũng mô tả KG giúp bổ sung quan hệ fact-level giữa các chunks, khắc phục retrieval chỉ dựa trên semantic similarity .

## 10.1. Chunk

```json
{
  "node_type": "Chunk",
  "chunk_id": "CHUNK_BLHS_173_CLAUSE_2",
  "chunk_type": "clause",
  "text": "Khoản 2 Điều 173...",
  "article_no": "173",
  "clause_no": "2",
  "point_no": null,
  "source_id": "BLHS_DIEU_173_KHOAN_2",
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

Quan hệ:

```text
Chunk REPRESENTS LawArticle
Chunk REPRESENTS Clause
Chunk REPRESENTS Point
Chunk MENTIONS PenaltyFrame
Chunk MENTIONS AdditionalPenalty
Chunk MENTIONS Circumstance
```

Không nên để KG phụ thuộc chunk. KG là logic pháp lý; chunk là phục vụ retrieval.

---

# 11. Relation ontology chuẩn

Dưới đây là bộ relation nên dùng.

## 11.1. Structure relations

```text
HAS_PART
LegalCode → Part

HAS_CHAPTER
LegalCode/Part → Chapter

HAS_SECTION
Chapter → Section

HAS_SUBSECTION
Section → Subsection

HAS_ARTICLE
Chapter/Section/Subsection → LawArticle

HAS_CLAUSE
LawArticle → Clause

HAS_POINT
Clause → Point
```

---

## 11.2. Crime relations

```text
DEFINED_IN
Crime → LawArticle

BELONGS_TO_CHAPTER
Crime → Chapter

APPLIES_TO
Crime/LawArticle/PenaltyType/PenaltyFrame → LegalSubject
```

---

## 11.3. Penalty relations

```text
DEFINES_PENALTY_TYPE
Point/Clause → PenaltyType

HAS_PENALTY_FRAME
Clause → PenaltyFrame

HAS_ADDITIONAL_PENALTY
Clause → AdditionalPenalty

HAS_PENALTY_TYPE
PenaltyFrame/AdditionalPenalty → PenaltyType
```

Code hiện tại đã sinh relation `DEFINES_PENALTY_TYPE`, `HAS_PENALTY_FRAME`, `HAS_ADDITIONAL_PENALTY` thông qua `infer_penalty_relation()` và target type tương ứng .

---

## 11.4. Circumstance / condition relations

```text
DESCRIBES_CIRCUMSTANCE
Point → Circumstance

HAS_CIRCUMSTANCE
Clause → Circumstance

APPLIES_WHEN
PenaltyFrame → Circumstance

DESCRIBES_CONDITION
Point → Condition

HAS_CONDITION
LegalRule → Condition
```

---

## 11.5. Legal rule relations

```text
DEFINES_LEGAL_RULE
Clause → LegalRule

MODIFIES_PENALTY_TYPE
LegalRule → PenaltyType

MODIFIES_PENALTY_FRAME
LegalRule → PenaltyFrame

DEFINES_JUDICIAL_MEASURE
Clause/Point → JudicialMeasure
```

---

## 11.6. Chunk relations

```text
REPRESENTS
Chunk → LawArticle/Clause/Point

MENTIONS
Chunk → Crime/PenaltyFrame/AdditionalPenalty/Circumstance/PenaltyType

DERIVED_FROM
KGNode/KGEdge → Chunk
```

Nếu bạn dùng dạng quadruple:

```text
(head, relation, tail, chunk_id)
```

thì `DERIVED_FROM` có thể là metadata của edge thay vì edge riêng.

---

# 12. Ontology dạng YAML dùng trực tiếp

Bạn có thể lưu thành `ontology.yaml`.

```yaml
ontology_version: "1.0"
domain: "Vietnamese Criminal Law GraphRAG"
language: "vi"
schema_language: "en"

node_types:
  LegalCode:
    id_field: code_id
    properties:
      - code_id
      - title
      - version
      - jurisdiction
      - language

  Part:
    id_field: part_id
    properties:
      - part_id
      - part_no
      - title

  Chapter:
    id_field: chapter_id
    properties:
      - chapter_id
      - chapter_no
      - title
      - parent_part_id

  Section:
    id_field: section_id
    properties:
      - section_id
      - section_no
      - title
      - parent_chapter_id

  Subsection:
    id_field: subsection_id
    properties:
      - subsection_id
      - subsection_no
      - title
      - parent_section_id

  LawArticle:
    id_field: article_id
    properties:
      - article_id
      - article_no
      - title
      - full_title
      - article_type
      - chapter_no
      - chapter_title
      - section_no
      - section_title
      - subsection_no
      - subsection_title
      - citation_label

  Clause:
    id_field: clause_id
    properties:
      - clause_id
      - article_id
      - article_no
      - clause_no
      - text
      - clause_role
      - citation_label

  Point:
    id_field: point_id
    properties:
      - point_id
      - article_id
      - clause_id
      - article_no
      - clause_no
      - point_no
      - text
      - point_role
      - citation_label

  Crime:
    id_field: crime_id
    properties:
      - crime_id
      - name
      - article_id
      - article_no
      - chapter_no
      - chapter_title
      - legal_subject
      - source

  PenaltyType:
    id_field: penalty_type_id
    properties:
      - penalty_type_id
      - penalty_type
      - penalty_label
      - penalty_group
      - applies_to
      - defined_in_article_no
      - defined_in_source_id

  PenaltyFrame:
    id_field: penalty_id
    properties:
      - penalty_id
      - penalty_type
      - penalty_label
      - penalty_text
      - penalty_min
      - penalty_max
      - penalty_min_value
      - penalty_min_unit
      - penalty_max_value
      - penalty_max_unit
      - money_min_value
      - money_max_value
      - is_primary
      - article_no
      - clause_no
      - source_level
      - confidence

  AdditionalPenalty:
    id_field: penalty_id
    properties:
      - penalty_id
      - penalty_type
      - penalty_label
      - penalty_text
      - penalty_min
      - penalty_max
      - penalty_min_value
      - penalty_min_unit
      - penalty_max_value
      - penalty_max_unit
      - money_min_value
      - money_max_value
      - is_additional
      - article_no
      - clause_no
      - source_level
      - confidence

  Circumstance:
    id_field: circumstance_id
    properties:
      - circumstance_id
      - text
      - normalized_text
      - circumstance_type
      - article_no
      - clause_no
      - point_no
      - source_point_id

  Condition:
    id_field: condition_id
    properties:
      - condition_id
      - text
      - normalized_text
      - condition_type
      - source_id
      - citation_label

  LegalRule:
    id_field: rule_id
    properties:
      - rule_id
      - rule_type
      - text
      - article_no
      - clause_no
      - citation_label

  JudicialMeasure:
    id_field: measure_id
    properties:
      - measure_id
      - measure_type
      - text
      - source_id
      - citation_label

  LegalSubject:
    id_field: subject_id
    properties:
      - subject_id
      - subject_type
      - label

  Chunk:
    id_field: chunk_id
    properties:
      - chunk_id
      - chunk_type
      - text
      - source_id
      - article_no
      - clause_no
      - point_no
      - citation_label

relation_types:
  HAS_PART:
    from: LegalCode
    to: Part

  HAS_CHAPTER:
    from: [LegalCode, Part]
    to: Chapter

  HAS_SECTION:
    from: Chapter
    to: Section

  HAS_SUBSECTION:
    from: Section
    to: Subsection

  HAS_ARTICLE:
    from: [Chapter, Section, Subsection]
    to: LawArticle

  HAS_CLAUSE:
    from: LawArticle
    to: Clause

  HAS_POINT:
    from: Clause
    to: Point

  DEFINED_IN:
    from: Crime
    to: LawArticle

  BELONGS_TO_CHAPTER:
    from: Crime
    to: Chapter

  APPLIES_TO:
    from: [Crime, LawArticle, PenaltyType, PenaltyFrame, AdditionalPenalty]
    to: LegalSubject

  DEFINES_PENALTY_TYPE:
    from: [Clause, Point]
    to: PenaltyType

  HAS_PENALTY_FRAME:
    from: Clause
    to: PenaltyFrame

  HAS_ADDITIONAL_PENALTY:
    from: Clause
    to: AdditionalPenalty

  HAS_PENALTY_TYPE:
    from: [PenaltyFrame, AdditionalPenalty]
    to: PenaltyType

  DESCRIBES_CIRCUMSTANCE:
    from: Point
    to: Circumstance

  HAS_CIRCUMSTANCE:
    from: Clause
    to: Circumstance

  APPLIES_WHEN:
    from: PenaltyFrame
    to: Circumstance

  DESCRIBES_CONDITION:
    from: Point
    to: Condition

  DEFINES_LEGAL_RULE:
    from: Clause
    to: LegalRule

  HAS_CONDITION:
    from: LegalRule
    to: Condition

  DEFINES_JUDICIAL_MEASURE:
    from: [Clause, Point]
    to: JudicialMeasure

  REPRESENTS:
    from: Chunk
    to: [LawArticle, Clause, Point]

  MENTIONS:
    from: Chunk
    to: [Crime, PenaltyType, PenaltyFrame, AdditionalPenalty, Circumstance, Condition, LegalRule, JudicialMeasure]

constraints:
  - name: point_penalty_frame_forbidden
    rule: "Point outside Article 32, 33, 98 must not create PenaltyFrame."

  - name: penalty_type_catalog_only
    rule: "PenaltyType should be defined only from catalog articles or manually curated legal ontology."

  - name: crime_article_penalty_from_clause
    rule: "PenaltyFrame must be extracted from Clause, not from crime-article Point."

  - name: point_circumstance_inherits_clause_penalty
    rule: "Crime-article Point links to Circumstance; Circumstance reaches PenaltyFrame through parent Clause."

  - name: judicial_measure_not_penalty
    rule: "JudicialMeasure must not be merged into AdditionalPenalty."
```

---

# 13. Mapping từ file hiện tại sang ontology

## Input hiện có

```text
data/processed/structure/law_parts.jsonl
data/processed/structure/law_chapters.jsonl
data/processed/structure/law_sections.jsonl
data/processed/structure/law_subsections.jsonl
data/processed/structure/law_high_level_structure.jsonl

data/processed/detail/law_articles.jsonl
data/processed/detail/law_clauses.jsonl
data/processed/detail/law_points.jsonl

data/processed/detail/penalty/law_clauses_with_penalties.jsonl
data/processed/detail/penalty/law_points_with_penalties.jsonl
data/processed/detail/penalty/penalty_nodes.jsonl
data/processed/detail/penalty/penalty_edges.jsonl
```

## Mapping

```text
law_parts.jsonl                 → Part
law_chapters.jsonl              → Chapter
law_sections.jsonl              → Section
law_subsections.jsonl           → Subsection
law_articles.jsonl              → LawArticle + Crime
law_clauses.jsonl               → Clause
law_points.jsonl                → Point
penalty_nodes.jsonl             → PenaltyType / PenaltyFrame / AdditionalPenalty
penalty_edges.jsonl             → DEFINES_PENALTY_TYPE / HAS_PENALTY_FRAME / HAS_ADDITIONAL_PENALTY
future circumstance output      → Circumstance / Condition
future chunk output             → Chunk
```

---

# 14. Graph example

Ví dụ Điều 173 khoản 2 điểm a:

```text
Crime_173
  DEFINED_IN
LawArticle_173
  HAS_CLAUSE
Clause_173_2
  HAS_POINT
Point_173_2_a
  DESCRIBES_CIRCUMSTANCE
Circumstance_173_2_a
```

Và penalty:

```text
Clause_173_2
  HAS_PENALTY_FRAME
PenaltyFrame_173_2_imprisonment
  HAS_PENALTY_TYPE
PenaltyType_imprisonment
```

Nối tình tiết với khung:

```text
PenaltyFrame_173_2_imprisonment
  APPLIES_WHEN
Circumstance_173_2_a
```

Như vậy câu hỏi:

```text
"Tội trộm cắp có tổ chức bị phạt thế nào?"
```

có thể truy theo graph:

```text
"có tổ chức"
→ Circumstance
→ Clause_173_2
→ PenaltyFrame
→ 2 năm đến 7 năm
```

---

# 15. Thứ tự pipeline sau khi có ontology

Bây giờ pipeline nên là:

```text
1. Freeze ontology v1.0
2. Build KG skeleton:
   LegalCode / Part / Chapter / Section / Subsection / Article / Clause / Point

3. Import penalty subgraph:
   PenaltyType / PenaltyFrame / AdditionalPenalty
   + penalty edges

4. Extract circumstance/condition:
   Point → Circumstance
   Clause → Circumstance
   PenaltyFrame → Circumstance

5. Build chunks:
   Article chunks
   Clause chunks
   Optional point chunks

6. Link chunks ↔ KG:
   Chunk REPRESENTS Clause
   Chunk MENTIONS PenaltyFrame/Circumstance

7. Build GraphRAG retrieval:
   semantic retrieval → graph expansion → context organization
```

---

# 16. Chốt ontology nên dùng

Bản ontology phù hợp nhất cho project của bạn là:

```text
LegalCode
 └── Part
      └── Chapter
           └── Section
                └── Subsection
                     └── LawArticle
                          └── Clause
                               └── Point

Crime
 └── DEFINED_IN → LawArticle

Clause
 ├── HAS_PENALTY_FRAME → PenaltyFrame
 ├── HAS_ADDITIONAL_PENALTY → AdditionalPenalty
 └── HAS_CIRCUMSTANCE → Circumstance

Point
 ├── DESCRIBES_CIRCUMSTANCE → Circumstance
 └── DEFINES_PENALTY_TYPE → PenaltyType

PenaltyFrame / AdditionalPenalty
 └── HAS_PENALTY_TYPE → PenaltyType

Chunk
 ├── REPRESENTS → Clause / Article / Point
 └── MENTIONS → KG entities
```

Đây là ontology sạch, đúng với pipeline hiện tại, không làm nhiễu penalty extraction, và đủ mở rộng cho GraphRAG.
