# AI Context Specification for Vietnamese Criminal Law Knowledge Graph

> File purpose: This Markdown file gives an AI model the stable project context needed to build, validate, extend, and use a Knowledge Graph (KG) for a Vietnamese Criminal Law GraphRAG system. It is derived from `ontology.yaml` version 1.0.

---

## 1. Project Identity

```yaml
ontology_version: "1.0"
domain: "Vietnamese Criminal Law GraphRAG"
language: "vi"
schema_language: "en"
```

The system builds a **Legal Knowledge Graph for Vietnamese Criminal Law**, especially for the Bộ luật Hình sự Việt Nam. The graph is intended to support a GraphRAG legal assistant that can retrieve relevant legal provisions, penalty frames, qualifying circumstances, sentencing circumstances, legal rules, and source chunks.

The KG must be treated as a **heterogeneous graph**, meaning it contains multiple legal node types and multiple relation types. The graph is not just a semantic memory store; it is a structured legal reasoning layer used for retrieval, graph expansion, citation, and grounded answer generation.

---

## 2. Core Design Principles

### 2.1 Do not mix legal structure with legal semantics

Legal structure nodes represent the formal hierarchy of the law:

```text
LegalCode → Part → Chapter → Section → Subsection → LawArticle → Clause → Point
```

Semantic nodes represent legal meaning:

```text
Crime
PenaltyType
PenaltyFrame
AdditionalPenalty
QualifyingCircumstance
SentencingCircumstance
Condition
LegalRule
JudicialMeasure
LegalSubject
```

RAG support nodes represent retrieval units:

```text
Chunk
```

### 2.2 Do not confuse type and instance

`PenaltyType` is a catalog-level type such as imprisonment, fine, warning, death penalty, or prohibition from holding office.

`PenaltyFrame` is a concrete penalty range in a specific clause of a crime article, for example:

```text
Clause 2 Article 173 → imprisonment from 02 years to 07 years
```

`AdditionalPenalty` is a supplemental penalty in a specific clause, for example:

```text
The offender may also be fined from 5,000,000 VND to 50,000,000 VND.
```

### 2.3 Do not extract penalty frames from crime-article points

For crime articles, points usually describe legal circumstances, not independent penalty frames.

Correct pattern:

```text
Point → QualifyingCircumstance
Clause → PenaltyFrame
PenaltyFrame → APPLIES_WHEN → QualifyingCircumstance
```

Incorrect pattern:

```text
Point → PenaltyFrame
```

Exception: Points in catalog articles such as Article 32, 33, and 98 may define `PenaltyType`.

### 2.4 Distinguish qualifying circumstances from sentencing circumstances

The ontology separates two types of circumstances:

```text
QualifyingCircumstance
SentencingCircumstance
```

A `QualifyingCircumstance` is a circumstance inside a crime article that changes the applicable penalty frame. It usually appears in points under clauses such as Clause 2, 3, or 4 of a specific crime article.

A `SentencingCircumstance` is a general mitigating or aggravating circumstance used by the court when deciding a sentence within or around a penalty frame. It does not create a new penalty frame. It should primarily be extracted from general sentencing provisions such as Article 51 and Article 52.

---

## 3. Node Types

## 3.1 Legal Structure Layer

### LegalCode

Represents the root legal code.

Required ID field:

```text
code_id
```

Properties:

```text
code_id
title
version
jurisdiction
language
```

Example:

```json
{
  "code_id": "BLHS_2015",
  "title": "Bộ luật Hình sự 2015",
  "version": "2015 sửa đổi, bổ sung 2017",
  "jurisdiction": "Vietnam",
  "language": "vi"
}
```

---

### Part

Represents a formal part of the legal code.

Required ID field:

```text
part_id
```

Properties:

```text
part_id
part_no
title
```

---

### Chapter

Represents a chapter.

Required ID field:

```text
chapter_id
```

Properties:

```text
chapter_id
chapter_no
title
parent_part_id
```

Example:

```json
{
  "chapter_id": "BLHS_CHUONG_XVI",
  "chapter_no": "XVI",
  "title": "CÁC TỘI XÂM PHẠM SỞ HỮU",
  "parent_part_id": "BLHS_PHAN_2"
}
```

---

### Section

Represents a section inside a chapter.

Required ID field:

```text
section_id
```

Properties:

```text
section_id
section_no
title
parent_chapter_id
```

---

### Subsection

Represents a subsection inside a section.

Required ID field:

```text
subsection_id
```

Properties:

```text
subsection_id
subsection_no
title
parent_section_id
```

---

### LawArticle

Represents an article of the Criminal Code.

Required ID field:

```text
article_id
```

Properties:

```text
article_id
article_no
title
full_title
article_type
chapter_no
chapter_title
section_no
section_title
subsection_no
subsection_title
citation_label
```

`article_type` should usually be one of:

```text
crime_article
general_article
unknown
```

Example:

```json
{
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "title": "Tội trộm cắp tài sản",
  "full_title": "Điều 173. Tội trộm cắp tài sản",
  "article_type": "crime_article",
  "chapter_no": "XVI",
  "chapter_title": "CÁC TỘI XÂM PHẠM SỞ HỮU",
  "citation_label": "Điều 173 Bộ luật Hình sự 2015"
}
```

---

### Clause

Represents a clause under a law article.

Required ID field:

```text
clause_id
```

Properties:

```text
clause_id
article_id
article_no
clause_no
text
clause_role
citation_label
```

Recommended `clause_role` values:

```text
basic_penalty_frame
aggravated_penalty_frame
additional_penalty_clause
general_rule_clause
catalog_clause
unknown
```

Example:

```json
{
  "clause_id": "BLHS_DIEU_173_KHOAN_2",
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "clause_no": "2",
  "text": "Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm: ...",
  "clause_role": "aggravated_penalty_frame",
  "citation_label": "Khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

---

### Point

Represents a point under a clause.

Required ID field:

```text
point_id
```

Properties:

```text
point_id
article_id
clause_id
article_no
clause_no
point_no
text
point_role
citation_label
```

Recommended `point_role` values:

```text
qualifying_circumstance
sentencing_circumstance
catalog_penalty_type
condition
reference_list_item
unknown
```

Example:

```json
{
  "point_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
  "article_id": "BLHS_DIEU_173",
  "clause_id": "BLHS_DIEU_173_KHOAN_2",
  "article_no": "173",
  "clause_no": "2",
  "point_no": "a",
  "text": "Có tổ chức;",
  "point_role": "qualifying_circumstance",
  "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

---

## 3.2 Criminal Law Semantic Layer

### Crime

Represents a criminal offense defined by a crime article.

Required ID field:

```text
crime_id
```

Properties:

```text
crime_id
name
article_id
article_no
chapter_no
chapter_title
legal_subject
source
```

Example:

```json
{
  "crime_id": "CRIME_BLHS_173",
  "name": "Tội trộm cắp tài sản",
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "chapter_no": "XVI",
  "chapter_title": "CÁC TỘI XÂM PHẠM SỞ HỮU",
  "legal_subject": "individual",
  "source": "article_title"
}
```

---

### QualifyingCircumstance

Represents a circumstance that determines or changes the applicable penalty frame of a specific crime article.

Required ID field:

```text
circumstance_id
```

Properties:

```text
circumstance_id
canonical_name
normalized_text
article_no
clause_no
point_no
source_point_id
citation_label
```

Example:

```json
{
  "circumstance_id": "QUAL_CIRC_BLHS_173_2_A",
  "canonical_name": "Có tổ chức",
  "normalized_text": "có tổ chức",
  "article_no": "173",
  "clause_no": "2",
  "point_no": "a",
  "source_point_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
  "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

Extraction rule:

```text
For crime articles, points under penalty-frame clauses usually become QualifyingCircumstance nodes.
```

Correct graph path:

```text
Point_173_2_a
  DESCRIBES_CIRCUMSTANCE
QualifyingCircumstance_173_2_a

Clause_173_2
  HAS_QUALIFYING_CIRCUMSTANCE
QualifyingCircumstance_173_2_a

PenaltyFrame_173_2
  APPLIES_WHEN
QualifyingCircumstance_173_2_a
```

---

### SentencingCircumstance

Represents a general mitigating or aggravating circumstance used in sentencing.

Required ID field:

```text
circumstance_id
```

Properties:

```text
circumstance_id
canonical_name
normalized_text
circumstance_type
article_no
clause_no
point_no
source_point_id
citation_label
```

Recommended `circumstance_type` values:

```text
mitigating
aggravating
unknown
```

Example:

```json
{
  "circumstance_id": "SENT_CIRC_BLHS_51_1_B",
  "canonical_name": "Người phạm tội tự nguyện sửa chữa, bồi thường thiệt hại hoặc khắc phục hậu quả",
  "normalized_text": "tự nguyện sửa chữa bồi thường thiệt hại khắc phục hậu quả",
  "circumstance_type": "mitigating",
  "article_no": "51",
  "clause_no": "1",
  "point_no": "b",
  "source_point_id": "BLHS_DIEU_51_KHOAN_1_DIEM_B",
  "citation_label": "Điểm b khoản 1 Điều 51 Bộ luật Hình sự 2015"
}
```

Extraction rule:

```text
SentencingCircumstance should primarily come from general sentencing articles, especially Article 51 and Article 52.
```

Legal meaning:

```text
SentencingCircumstance affects sentencing but does not create a new PenaltyFrame.
```

---

### Condition

Represents an applicability condition that is not necessarily a qualifying or sentencing circumstance.

Required ID field:

```text
condition_id
```

Properties:

```text
condition_id
text
normalized_text
condition_type
source_id
citation_label
```

Use this node for conditions related to legal rules such as exemption, reduction, suspended sentence, statute of limitations, juvenile rules, or other general applicability rules.

---

### LegalRule

Represents a general legal rule in the Criminal Code.

Required ID field:

```text
rule_id
```

Properties:

```text
rule_id
rule_type
text
article_no
clause_no
citation_label
```

Examples of `rule_type`:

```text
suspended_sentence
penalty_reduction
penalty_exemption
aggregation_of_sentences
criminal_record_expungement
statute_of_limitations
juvenile_rule
unknown
```

---

### JudicialMeasure

Represents a judicial measure, not a penalty frame.

Required ID field:

```text
measure_id
```

Properties:

```text
measure_id
measure_type
text
source_id
citation_label
```

Important distinction:

```text
JudicialMeasure must not be merged into AdditionalPenalty.
```

For example, confiscation of objects directly related to the crime may be a judicial measure, while confiscation of property may be a penalty depending on the legal context.

---

### LegalSubject

Represents the subject to which a legal rule, crime, or penalty applies.

Required ID field:

```text
subject_id
```

Properties:

```text
subject_id
subject_type
label
```

Recommended subject types:

```text
individual
commercial_legal_entity
juvenile
unknown
```

Examples:

```json
{
  "subject_id": "SUBJECT_INDIVIDUAL",
  "subject_type": "individual",
  "label": "Cá nhân"
}
```

```json
{
  "subject_id": "SUBJECT_COMMERCIAL_LEGAL_ENTITY",
  "subject_type": "commercial_legal_entity",
  "label": "Pháp nhân thương mại"
}
```

```json
{
  "subject_id": "SUBJECT_JUVENILE",
  "subject_type": "juvenile",
  "label": "Người dưới 18 tuổi"
}
```

---

## 3.3 Penalty Layer

### PenaltyType

Represents a type of penalty in the legal penalty catalog.

Required ID field:

```text
penalty_type_id
```

Properties:

```text
penalty_type_id
penalty_type
penalty_label
penalty_group
applies_to
defined_in_article_no
defined_in_source_id
```

Recommended `penalty_group` values:

```text
main
additional
main_or_additional
unknown
```

Recommended `penalty_type` values may include:

```text
warning
fine
non_custodial_reform
imprisonment
life_imprisonment
death_penalty
prohibition_from_holding_office
prohibition_from_practice_or_work
residence_ban
probation
confiscation_of_property
expulsion
suspension_of_operation
business_ban
capital_mobilization_ban
unknown
```

Important rule:

```text
PenaltyType should be defined only from catalog articles or manually curated legal ontology.
```

Catalog articles include Article 32, Article 33, and Article 98.

---

### PenaltyFrame

Represents a concrete penalty range or penalty choice in a specific clause.

Required ID field:

```text
penalty_id
```

Properties:

```text
penalty_id
penalty_type
penalty_label
penalty_text
penalty_min
penalty_max
penalty_min_value
penalty_min_unit
penalty_max_value
penalty_max_unit
money_min_value
money_max_value
is_primary
article_no
clause_no
source_level
confidence
```

Example:

```json
{
  "penalty_id": "PENALTY_FRAME_BLHS_173_2_1",
  "penalty_type": "imprisonment",
  "penalty_label": "Phạt tù có thời hạn",
  "penalty_text": "bị phạt tù từ 02 năm đến 07 năm",
  "penalty_min": "02 năm",
  "penalty_max": "07 năm",
  "penalty_min_value": 2,
  "penalty_min_unit": "year",
  "penalty_max_value": 7,
  "penalty_max_unit": "year",
  "is_primary": true,
  "article_no": "173",
  "clause_no": "2",
  "source_level": "clause",
  "confidence": 1.0
}
```

Extraction rule:

```text
PenaltyFrame must be extracted from Clause, not from crime-article Point.
```

---

### AdditionalPenalty

Represents an additional penalty attached to a crime article or clause.

Required ID field:

```text
penalty_id
```

Properties:

```text
penalty_id
penalty_type
penalty_label
penalty_text
penalty_min
penalty_max
penalty_min_value
penalty_min_unit
penalty_max_value
penalty_max_unit
money_min_value
money_max_value
is_additional
article_no
clause_no
source_level
confidence
```

Example:

```json
{
  "penalty_id": "ADDITIONAL_PENALTY_BLHS_173_5_1",
  "penalty_type": "fine",
  "penalty_label": "Phạt tiền",
  "penalty_text": "còn có thể bị phạt tiền từ 5.000.000 đồng đến 50.000.000 đồng",
  "money_min_value": 5000000,
  "money_max_value": 50000000,
  "is_additional": true,
  "article_no": "173",
  "clause_no": "5",
  "source_level": "clause",
  "confidence": 1.0
}
```

---

## 3.4 RAG Layer

### Chunk

Represents a retrievable source text unit. A chunk is used for BM25, dense retrieval, reranking, citation, and GraphRAG expansion.

Required ID field:

```text
chunk_id
```

Properties:

```text
chunk_id
chunk_type
text
source_id
article_no
clause_no
point_no
citation_label
```

Recommended `chunk_type` values:

```text
article
clause
point
case_summary
case_judgment
case_decision
legal_explanation
unknown
```

Important design rule:

```text
KG logic must not depend on Chunk nodes.
```

Chunks are retrieval and evidence units. KG nodes and edges must keep legal meaning even without chunks. However, every extracted KG node or relation should preserve `source_id`, `source_point_id`, `citation_label`, or edge metadata so the answer can cite the source.

---

# 4. Relation Types

## 4.1 Legal Structure Relations

```text
HAS_PART:
  LegalCode → Part

HAS_CHAPTER:
  LegalCode → Chapter
  Part → Chapter

HAS_SECTION:
  Chapter → Section

HAS_SUBSECTION:
  Section → Subsection

HAS_ARTICLE:
  Chapter → LawArticle
  Section → LawArticle
  Subsection → LawArticle

HAS_CLAUSE:
  LawArticle → Clause

HAS_POINT:
  Clause → Point
```

These relations reconstruct the formal hierarchy of the Criminal Code.

---

## 4.2 Crime Relations

```text
DEFINED_IN:
  Crime → LawArticle

BELONGS_TO_CHAPTER:
  Crime → Chapter

APPLIES_TO:
  Crime → LegalSubject
  LawArticle → LegalSubject
  PenaltyType → LegalSubject
  PenaltyFrame → LegalSubject
  AdditionalPenalty → LegalSubject
```

Use `DEFINED_IN` to link a crime node to the article that defines it.

Use `APPLIES_TO` to distinguish individual, commercial legal entity, and juvenile contexts.

---

## 4.3 Penalty Relations

```text
DEFINES_PENALTY_TYPE:
  Clause → PenaltyType
  Point → PenaltyType

HAS_PENALTY_FRAME:
  Clause → PenaltyFrame

HAS_ADDITIONAL_PENALTY:
  Clause → AdditionalPenalty

HAS_PENALTY_TYPE:
  PenaltyFrame → PenaltyType
  AdditionalPenalty → PenaltyType
```

Important:

```text
DEFINES_PENALTY_TYPE is mostly for catalog articles such as Article 32, 33, and 98.
```

---

## 4.4 Circumstance Relations

```text
DESCRIBES_CIRCUMSTANCE:
  Point → QualifyingCircumstance
  Point → SentencingCircumstance

HAS_QUALIFYING_CIRCUMSTANCE:
  Clause → QualifyingCircumstance

HAS_SENTENCING_CIRCUMSTANCE:
  Clause → SentencingCircumstance

APPLIES_WHEN:
  PenaltyFrame → QualifyingCircumstance

AFFECTS_SENTENCING:
  SentencingCircumstance → PenaltyFrame
```

Key legal distinction:

```text
QualifyingCircumstance changes or selects a penalty frame.
SentencingCircumstance affects sentencing decision but does not create a new penalty frame.
```

Therefore:

```text
PenaltyFrame APPLIES_WHEN QualifyingCircumstance
SentencingCircumstance AFFECTS_SENTENCING PenaltyFrame
```

Do not use:

```text
PenaltyFrame APPLIES_WHEN SentencingCircumstance
```

unless the schema is explicitly revised later.

---

## 4.5 Condition and Legal Rule Relations

```text
DESCRIBES_CONDITION:
  Point → Condition

DEFINES_LEGAL_RULE:
  Clause → LegalRule

HAS_CONDITION:
  LegalRule → Condition
```

Use these relations for general legal rules and their conditions, not for crime-specific qualifying points.

---

## 4.6 Judicial Measure Relations

```text
DEFINES_JUDICIAL_MEASURE:
  Clause → JudicialMeasure
  Point → JudicialMeasure
```

Judicial measures must remain separate from penalties.

---

## 4.7 Chunk Relations

```text
REPRESENTS:
  Chunk → LawArticle
  Chunk → Clause
  Chunk → Point

MENTIONS:
  Chunk → Crime
  Chunk → PenaltyType
  Chunk → PenaltyFrame
  Chunk → AdditionalPenalty
  Chunk → QualifyingCircumstance
  Chunk → SentencingCircumstance
  Chunk → Condition
  Chunk → LegalRule
  Chunk → JudicialMeasure
```

Use `REPRESENTS` when the chunk is the canonical text unit for a legal node.

Use `MENTIONS` when the chunk only mentions or supports the entity.

---

# 5. Hard Constraints

The following constraints must be treated as hard validation rules.

## 5.1 Point penalty frame forbidden

```text
Point outside Article 32, 33, 98 must not create PenaltyFrame.
```

Reason: In crime articles, points usually describe circumstances under a clause, while the clause contains the penalty frame.

---

## 5.2 Penalty type catalog only

```text
PenaltyType should be defined only from catalog articles or manually curated legal ontology.
```

Reason: Avoid creating duplicate penalty type nodes from every crime article.

---

## 5.3 Crime article penalty from clause

```text
PenaltyFrame must be extracted from Clause, not from crime-article Point.
```

Reason: Penalty frames are clause-level legal rules.

---

## 5.4 Point qualifying circumstance inherits clause penalty

```text
Crime-article Point links to QualifyingCircumstance; QualifyingCircumstance reaches PenaltyFrame through parent Clause.
```

Canonical path:

```text
Point → QualifyingCircumstance ← APPLIES_WHEN ← PenaltyFrame ← HAS_PENALTY_FRAME ← Clause
```

or traversal from circumstance to penalty:

```text
QualifyingCircumstance ← HAS_QUALIFYING_CIRCUMSTANCE ← Clause → HAS_PENALTY_FRAME → PenaltyFrame
```

---

## 5.5 Qualifying circumstance applies to penalty frame

```text
PenaltyFrame APPLIES_WHEN only links to QualifyingCircumstance, not directly to Point.
```

Reason: Circumstance is the semantic node; Point is only the source structure node.

---

## 5.6 Sentencing circumstance affects sentencing

```text
SentencingCircumstance affects sentencing decision within or around a penalty frame but does not create a new PenaltyFrame.
```

Use:

```text
SentencingCircumstance → AFFECTS_SENTENCING → PenaltyFrame
```

Do not use sentencing circumstances as qualifying circumstances.

---

## 5.7 Sentencing circumstance articles

```text
SentencingCircumstance should primarily be extracted from general sentencing articles such as Article 51 and Article 52.
```

This keeps the KG legally clean.

---

## 5.8 Judicial measure not penalty

```text
JudicialMeasure must not be merged into AdditionalPenalty.
```

Reason: Judicial measures and additional penalties have different legal functions.

---

# 6. Extraction Guidance for AI Models

## 6.1 General extraction output format

When extracting KG data, output JSONL records using this style:

```json
{
  "record_type": "node",
  "node_type": "QualifyingCircumstance",
  "id": "QUAL_CIRC_BLHS_173_2_A",
  "properties": {
    "circumstance_id": "QUAL_CIRC_BLHS_173_2_A",
    "canonical_name": "Có tổ chức",
    "normalized_text": "có tổ chức",
    "article_no": "173",
    "clause_no": "2",
    "point_no": "a",
    "source_point_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
    "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015"
  }
}
```

Edge format:

```json
{
  "record_type": "edge",
  "relation_type": "DESCRIBES_CIRCUMSTANCE",
  "source_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
  "source_type": "Point",
  "target_id": "QUAL_CIRC_BLHS_173_2_A",
  "target_type": "QualifyingCircumstance",
  "properties": {
    "source_chunk_id": "CHUNK_BLHS_173_POINT_2_A",
    "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015",
    "confidence": 1.0
  }
}
```

---

## 6.2 Extracting Crime

Create a `Crime` node only from a `LawArticle` where `article_type = crime_article`.

Use article title as the crime name.

Example:

```text
Điều 173. Tội trộm cắp tài sản
```

Create:

```text
Crime: Tội trộm cắp tài sản
Crime DEFINED_IN LawArticle_173
Crime BELONGS_TO_CHAPTER Chapter_XVI
```

---

## 6.3 Extracting PenaltyType

Create `PenaltyType` from catalog articles only:

```text
Article 32
Article 33
Article 98
```

Valid edge:

```text
Point/Clause DEFINES_PENALTY_TYPE PenaltyType
```

Do not create a new `PenaltyType` each time a crime article says “phạt tù”. Instead, link the concrete `PenaltyFrame` to the existing `PenaltyType` node.

---

## 6.4 Extracting PenaltyFrame

Create `PenaltyFrame` from clause text that contains a concrete main penalty.

Examples of valid penalty-frame patterns:

```text
bị phạt cải tạo không giam giữ đến 03 năm
bị phạt tù từ 06 tháng đến 03 năm
bị phạt tù từ 02 năm đến 07 năm
bị phạt tù từ 07 năm đến 15 năm
bị phạt tù 20 năm, tù chung thân hoặc tử hình
```

Create:

```text
Clause HAS_PENALTY_FRAME PenaltyFrame
PenaltyFrame HAS_PENALTY_TYPE PenaltyType
```

If the clause also contains qualifying points, link the `PenaltyFrame` to every qualifying circumstance under that clause:

```text
PenaltyFrame APPLIES_WHEN QualifyingCircumstance
```

---

## 6.5 Extracting AdditionalPenalty

Create `AdditionalPenalty` from clause text that expresses supplementary penalties, often using patterns such as:

```text
người phạm tội còn có thể bị...
người phạm tội còn bị...
có thể bị phạt tiền...
cấm đảm nhiệm chức vụ...
cấm hành nghề hoặc làm công việc nhất định...
tịch thu một phần hoặc toàn bộ tài sản...
```

Create:

```text
Clause HAS_ADDITIONAL_PENALTY AdditionalPenalty
AdditionalPenalty HAS_PENALTY_TYPE PenaltyType
```

Do not merge additional penalties with main penalty frames.

---

## 6.6 Extracting QualifyingCircumstance

Create `QualifyingCircumstance` from points under a crime article when the point describes a case that triggers the clause penalty frame.

Typical source:

```text
Điểm a, b, c... khoản 2/3/4 of a crime article
```

Example:

```text
a) Có tổ chức;
```

Create:

```text
Point DESCRIBES_CIRCUMSTANCE QualifyingCircumstance
Clause HAS_QUALIFYING_CIRCUMSTANCE QualifyingCircumstance
PenaltyFrame APPLIES_WHEN QualifyingCircumstance
```

Recommended ID format:

```text
QUAL_CIRC_BLHS_{article_no}_{clause_no}_{point_no_upper}
```

---

## 6.7 Extracting SentencingCircumstance

Create `SentencingCircumstance` from general sentencing articles, especially Article 51 and Article 52.

Article 51 usually contains mitigating circumstances.

Article 52 usually contains aggravating circumstances.

Create:

```text
Point DESCRIBES_CIRCUMSTANCE SentencingCircumstance
Clause HAS_SENTENCING_CIRCUMSTANCE SentencingCircumstance
```

Optionally, if a case or query grounds the applicable penalty frame, create:

```text
SentencingCircumstance AFFECTS_SENTENCING PenaltyFrame
```

Do not use `APPLIES_WHEN` for sentencing circumstances.

---

## 6.8 Extracting Condition

Use `Condition` for applicability conditions of general legal rules, not for crime-frame circumstances.

Examples:

```text
conditions for suspended sentence
conditions for penalty exemption
conditions for penalty reduction
conditions for statute of limitations
conditions for juvenile handling
```

Create:

```text
Point DESCRIBES_CONDITION Condition
LegalRule HAS_CONDITION Condition
```

---

## 6.9 Extracting LegalRule

Use `LegalRule` for general rule clauses that define how criminal liability, punishment, exemption, reduction, suspension, aggregation, or expungement works.

Create:

```text
Clause DEFINES_LEGAL_RULE LegalRule
```

Do not force general legal rules into penalty frames.

---

## 6.10 Extracting JudicialMeasure

Use `JudicialMeasure` for legal measures that are not penalties.

Create:

```text
Clause/Point DEFINES_JUDICIAL_MEASURE JudicialMeasure
```

Do not merge it into `AdditionalPenalty`.

---

# 7. Graph Construction Workflow

## 7.1 Offline pipeline

Recommended offline pipeline:

```text
1. Parse legal structure
2. Parse articles, clauses, and points
3. Classify articles as crime_article or general_article
4. Create LegalCode, Part, Chapter, Section, Subsection, LawArticle, Clause, Point nodes
5. Create structure edges
6. Create Crime nodes from crime_article titles
7. Extract PenaltyType from catalog articles
8. Extract PenaltyFrame and AdditionalPenalty from clauses
9. Extract QualifyingCircumstance from crime-article points
10. Extract SentencingCircumstance from general sentencing articles
11. Extract Condition, LegalRule, and JudicialMeasure where applicable
12. Create Chunk nodes and link chunks to KG nodes
13. Build BM25 index over chunks
14. Build dense vector index over chunks
15. Import nodes and edges into Neo4j
16. Run validation constraints
```

---

## 7.2 Online GraphRAG pipeline

Recommended online pipeline:

```text
1. Receive user query
2. Normalize query
3. Detect legal entities and query intent
4. Retrieve seed chunks using hybrid retrieval: BM25 + dense vectors
5. Ground seed chunks to KG nodes through Chunk REPRESENTS/MENTIONS edges
6. Expand graph using legal relation whitelist
7. Collect supporting chunks from expanded nodes
8. Deduplicate and rerank context
9. Build prompt using legal context groups
10. Generate answer using only retrieved context
11. Attach citations from citation_label/source chunks
12. Run unsupported-claim check
```

---

# 8. GraphRAG Retrieval Rules

## 8.1 Recommended graph expansion whitelist

For legal QA, expand only through useful legal relations:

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

Avoid expanding through the full graph without a relation whitelist.

---

## 8.2 Default hop depth

Default:

```text
1-hop expansion
```

Use 2-hop only when needed, for example:

```text
crime comparison
case-based retrieval
query involving both circumstance and penalty
query involving legal rule conditions
```

---

## 8.3 Context grouping for answer generation

Organize retrieved context into these groups before prompting the LLM:

```text
[Primary legal basis]
Main article, clause, crime, penalty frame.

[Qualifying circumstances]
Circumstances that select or change the penalty frame.

[Sentencing circumstances]
General mitigating/aggravating factors if relevant.

[Additional penalties]
Supplementary penalties if present.

[Legal rules / conditions]
General applicability rules if relevant.

[Source chunks]
Original text snippets with citation labels.
```

Never pass retrieved chunks as an unstructured concatenation if graph organization is available.

---

# 9. Canonical Query Paths

## 9.1 “Tội X bị phạt thế nào?”

Traversal:

```text
Crime
→ DEFINED_IN
LawArticle
→ HAS_CLAUSE
Clause
→ HAS_PENALTY_FRAME
PenaltyFrame
→ HAS_PENALTY_TYPE
PenaltyType
```

Also retrieve:

```text
Clause → HAS_ADDITIONAL_PENALTY → AdditionalPenalty
```

---

## 9.2 “Tội X có tình tiết Y bị phạt thế nào?”

Traversal:

```text
Crime
→ DEFINED_IN
LawArticle
→ HAS_CLAUSE
Clause
→ HAS_QUALIFYING_CIRCUMSTANCE
QualifyingCircumstance matching Y

Clause
→ HAS_PENALTY_FRAME
PenaltyFrame

PenaltyFrame
→ APPLIES_WHEN
QualifyingCircumstance
```

Answer should cite the point, clause, and article.

---

## 9.3 “Tình tiết giảm nhẹ/tăng nặng nào áp dụng?”

Traversal:

```text
LawArticle 51 or 52
→ HAS_CLAUSE
Clause
→ HAS_POINT
Point
→ DESCRIBES_CIRCUMSTANCE
SentencingCircumstance
```

If a penalty frame is grounded by the query or case:

```text
SentencingCircumstance
→ AFFECTS_SENTENCING
PenaltyFrame
```

---

## 9.4 “Điểm a khoản 2 Điều 173 nghĩa là gì?”

Traversal:

```text
LawArticle_173
→ HAS_CLAUSE Clause_173_2
→ HAS_POINT Point_173_2_a
→ DESCRIBES_CIRCUMSTANCE QualifyingCircumstance_173_2_a
```

Then retrieve parent clause penalty:

```text
Clause_173_2
→ HAS_PENALTY_FRAME
PenaltyFrame_173_2
```

---

## 9.5 “Có được áp dụng án treo không?”

Traversal:

```text
LegalRule where rule_type = suspended_sentence
→ HAS_CONDITION
Condition
```

Also ground the crime and penalty frame if the query mentions a concrete crime or sentence.

---

# 10. Data Validation Checklist

Before importing to Neo4j, validate:

```text
[ ] Every node has its required id_field.
[ ] Every edge source_id and target_id exists.
[ ] Every edge follows allowed source and target node types.
[ ] No crime-article Point creates PenaltyFrame.
[ ] PenaltyType is not duplicated across crime articles.
[ ] PenaltyFrame is linked to Clause.
[ ] AdditionalPenalty is linked to Clause.
[ ] QualifyingCircumstance is linked from Point and Clause.
[ ] APPLIES_WHEN links PenaltyFrame to QualifyingCircumstance only.
[ ] SentencingCircumstance is not treated as QualifyingCircumstance.
[ ] JudicialMeasure is not merged into AdditionalPenalty.
[ ] Chunk nodes have citation_label.
[ ] Extracted nodes and edges preserve source evidence.
```

---

# 11. Neo4j Label and Relationship Naming

Use node labels exactly as ontology node type names:

```text
:LegalCode
:Part
:Chapter
:Section
:Subsection
:LawArticle
:Clause
:Point
:Crime
:PenaltyType
:PenaltyFrame
:AdditionalPenalty
:QualifyingCircumstance
:SentencingCircumstance
:Condition
:LegalRule
:JudicialMeasure
:LegalSubject
:Chunk
```

Use relationship types exactly as ontology relation names:

```text
:HAS_PART
:HAS_CHAPTER
:HAS_SECTION
:HAS_SUBSECTION
:HAS_ARTICLE
:HAS_CLAUSE
:HAS_POINT
:DEFINED_IN
:BELONGS_TO_CHAPTER
:APPLIES_TO
:DEFINES_PENALTY_TYPE
:HAS_PENALTY_FRAME
:HAS_ADDITIONAL_PENALTY
:HAS_PENALTY_TYPE
:DESCRIBES_CIRCUMSTANCE
:HAS_QUALIFYING_CIRCUMSTANCE
:HAS_SENTENCING_CIRCUMSTANCE
:APPLIES_WHEN
:AFFECTS_SENTENCING
:DESCRIBES_CONDITION
:DEFINES_LEGAL_RULE
:HAS_CONDITION
:DEFINES_JUDICIAL_MEASURE
:REPRESENTS
:MENTIONS
```

---

# 12. Recommended ID Conventions

Use deterministic IDs.

```text
LegalCode:
  BLHS_2015

Part:
  BLHS_PHAN_{part_no}

Chapter:
  BLHS_CHUONG_{chapter_no}

Section:
  BLHS_CHUONG_{chapter_no}_MUC_{section_no}

Subsection:
  BLHS_CHUONG_{chapter_no}_MUC_{section_no}_TIEUMUC_{subsection_no}

LawArticle:
  BLHS_DIEU_{article_no}

Clause:
  BLHS_DIEU_{article_no}_KHOAN_{clause_no}

Point:
  BLHS_DIEU_{article_no}_KHOAN_{clause_no}_DIEM_{point_no_upper}

Crime:
  CRIME_BLHS_{article_no}

PenaltyType:
  PENALTY_TYPE_{penalty_type_upper}

PenaltyFrame:
  PENALTY_FRAME_BLHS_{article_no}_{clause_no}_{index}

AdditionalPenalty:
  ADDITIONAL_PENALTY_BLHS_{article_no}_{clause_no}_{index}

QualifyingCircumstance:
  QUAL_CIRC_BLHS_{article_no}_{clause_no}_{point_no_upper}

SentencingCircumstance:
  SENT_CIRC_BLHS_{article_no}_{clause_no}_{point_no_upper}

Condition:
  COND_BLHS_{article_no}_{clause_no}_{point_no_upper_or_index}

LegalRule:
  RULE_BLHS_{article_no}_{clause_no}

JudicialMeasure:
  JM_BLHS_{article_no}_{clause_no}_{point_no_upper_or_index}

Chunk:
  CHUNK_BLHS_{article_no}_{unit_type}_{unit_no_or_index}
```

---

# 13. Minimal Cypher Query Examples

## 13.1 Get penalty frames of a crime

```cypher
MATCH (c:Crime {crime_id: $crime_id})-[:DEFINED_IN]->(a:LawArticle)
MATCH (a)-[:HAS_CLAUSE]->(cl:Clause)-[:HAS_PENALTY_FRAME]->(pf:PenaltyFrame)
OPTIONAL MATCH (pf)-[:HAS_PENALTY_TYPE]->(pt:PenaltyType)
RETURN c, a, cl, pf, pt
ORDER BY toInteger(cl.clause_no)
```

## 13.2 Get penalty frame for a qualifying circumstance

```cypher
MATCH (qc:QualifyingCircumstance)
WHERE qc.normalized_text CONTAINS $normalized_text
MATCH (cl:Clause)-[:HAS_QUALIFYING_CIRCUMSTANCE]->(qc)
MATCH (cl)-[:HAS_PENALTY_FRAME]->(pf:PenaltyFrame)
OPTIONAL MATCH (pf)-[:HAS_PENALTY_TYPE]->(pt:PenaltyType)
RETURN qc, cl, pf, pt
```

## 13.3 Get sentencing circumstances from Article 51 or 52

```cypher
MATCH (a:LawArticle)-[:HAS_CLAUSE]->(cl:Clause)-[:HAS_POINT]->(p:Point)
MATCH (p)-[:DESCRIBES_CIRCUMSTANCE]->(sc:SentencingCircumstance)
WHERE a.article_no IN ["51", "52"]
RETURN a, cl, p, sc
ORDER BY a.article_no, cl.clause_no, p.point_no
```

## 13.4 Retrieve source chunks for a penalty frame

```cypher
MATCH (ch:Chunk)-[:MENTIONS]->(pf:PenaltyFrame {penalty_id: $penalty_id})
RETURN ch.chunk_id, ch.text, ch.citation_label
```

---

# 14. AI Answering Policy

When generating legal answers from this KG:

```text
1. Use only retrieved KG nodes, edges, and source chunks.
2. Always cite article/clause/point labels when making legal claims.
3. Do not give absolute legal conclusions if the facts are incomplete.
4. Distinguish legal information from legal advice.
5. Prefer “có thể liên quan”, “theo quy định được trích xuất”, “cần thêm dữ kiện” when facts are uncertain.
6. Do not invent article numbers, penalty ranges, or circumstances.
7. If no supporting chunk exists, say that the system does not have enough grounded evidence.
```

Recommended answer structure:

```text
1. Trả lời ngắn
2. Căn cứ pháp lý
3. Phân tích theo graph
4. Lưu ý về dữ kiện còn thiếu
5. Nguồn trích dẫn
```

---

# 15. Summary for AI Model

This project builds a Vietnamese Criminal Law KG for GraphRAG. The ontology is centered on the formal legal hierarchy and criminal-law semantics. The most important modeling choices are:

```text
- LawArticle, Clause, and Point preserve the legal text structure.
- Crime is defined by LawArticle.
- PenaltyFrame is extracted from Clause.
- AdditionalPenalty is separate from PenaltyFrame.
- PenaltyType is catalog-level only.
- QualifyingCircumstance comes from crime-article points and selects a penalty frame.
- SentencingCircumstance comes mainly from Article 51 and 52 and affects sentencing but does not create a new frame.
- JudicialMeasure is not a penalty.
- Chunk is for retrieval and citation, not for replacing legal graph logic.
```

The safest reasoning pattern is:

```text
Question → retrieve chunks → ground to KG nodes → expand through whitelisted legal relations → organize context → generate grounded answer with citation.
```
