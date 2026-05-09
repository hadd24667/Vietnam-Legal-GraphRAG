## Pipeline mới

````markdown
# Pipeline crawl toàn bộ Bộ luật Hình sự

## 1. Input chính

Nguồn nội dung:

https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Bo-luat-hinh-su-2015-296661.aspx

Nguồn mục lục tham khảo:

muclucboluathinhsu.pdf

## 2. Mục tiêu

Crawl và chuẩn hóa toàn bộ Bộ luật Hình sự thành dữ liệu có cấu trúc để phục vụ GraphRAG.

Đầu ra cần có:

- toàn bộ điều luật
- toàn bộ khoản/điểm
- toàn bộ tội danh
- nhóm chương/mục
- hình phạt
- quan hệ giữa tội danh, điều luật, khoản, hình phạt
- chunk dùng cho RAG
- triples dùng cho Knowledge Graph

## 3. Cấu trúc thư mục

```text
criminal_law_full_crawler/
│
├── data/
│   ├── raw/
│   │   ├── html/
│   │   │   └── blhs_2015.html
│   │   └── pdf/
│   │       └── muclucboluathinhsu.pdf
│   │
│   ├── processed/
│   │   ├── blhs_full_text.txt
│   │   ├── law_parts.jsonl
│   │   ├── law_chapters.jsonl
│   │   ├── law_sections.jsonl
│   │   ├── law_articles.jsonl
│   │   ├── law_clauses.jsonl
│   │   ├── law_points.jsonl
│   │   ├── law_chunks.jsonl
│   │   └── article_metadata.csv
│   │
│   └── kg/
│       ├── nodes.csv
│       ├── edges.csv
│       └── triples.jsonl
│
├── scripts/
│   ├── 01_crawl_blhs_html.py
│   ├── 02_clean_html.py
│   ├── 03_parse_structure.py
│   ├── 04_parse_articles_clauses_points.py
│   ├── 05_extract_penalties.py
│   ├── 06_classify_articles.py
│   ├── 07_build_chunks.py
│   └── 08_build_kg.py
│
└── README.md
````

---

# 4. Các bước xử lý

## Bước 1. Crawl HTML

Tải HTML từ Thư Viện Pháp Luật và lưu offline.

Output:

```text
data/raw/html/blhs_2015.html
```

Nguyên tắc:

```text
crawl 1 lần
parse nhiều lần từ file local
không request lặp lại liên tục
```

---

## Bước 2. Clean HTML

Dùng BeautifulSoup để loại:

```text
script
style
menu
sidebar
ads
comment
footer
```

Giữ:

```text
tên văn bản
thông tin hiệu lực
nội dung văn bản
ghi chú sửa đổi/bổ sung nếu có
```

Output:

```text
data/processed/blhs_full_text.txt
```

---

## Bước 3. Parse cấu trúc cấp cao

Cần nhận diện:

```text
Phần
Chương
Mục
Điều
```

Pattern gợi ý:

```regex
^Phần\s+thứ\s+.+$
^Chương\s+[IVXLCDM]+\.?\s+.+$
^Mục\s+\d+\.?\s+.+$
^Điều\s+\d+\.\s+.+$
```

Output:

```text
law_parts.jsonl
law_chapters.jsonl
law_sections.jsonl
```

Ví dụ:

```json
{
  "chapter_id": "BLHS_CHUONG_XVI",
  "chapter_no": "XVI",
  "title": "CÁC TỘI XÂM PHẠM SỞ HỮU",
  "parent_part": "Phần thứ hai. Các tội phạm"
}
```

---

## Bước 4. Parse toàn bộ điều luật

Mỗi `Điều` là một record.

Output:

```text
law_articles.jsonl
```

Schema:

```json
{
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "title": "Tội trộm cắp tài sản",
  "full_title": "Điều 173. Tội trộm cắp tài sản",
  "part_title": "Phần thứ hai. Các tội phạm",
  "chapter_no": "XVI",
  "chapter_title": "Các tội xâm phạm sở hữu",
  "section_title": null,
  "article_type": "crime_article",
  "text": "...",
  "source_url": "https://thuvienphapluat.vn/...",
  "citation_label": "Điều 173 Bộ luật Hình sự 2015"
}
```

---

## Bước 5. Parse khoản và điểm

Trong mỗi điều, tách:

```text
Khoản 1
Khoản 2
Khoản 3
Điểm a
Điểm b
...
```

Output:

```text
law_clauses.jsonl
law_points.jsonl
```

Schema khoản:

```json
{
  "clause_id": "BLHS_DIEU_173_KHOAN_1",
  "article_id": "BLHS_DIEU_173",
  "article_no": "173",
  "clause_no": "1",
  "text": "...",
  "citation_label": "Khoản 1 Điều 173 Bộ luật Hình sự 2015"
}
```

Schema điểm:

```json
{
  "point_id": "BLHS_DIEU_173_KHOAN_2_DIEM_A",
  "article_id": "BLHS_DIEU_173",
  "clause_id": "BLHS_DIEU_173_KHOAN_2",
  "point_no": "a",
  "text": "...",
  "citation_label": "Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015"
}
```

---

## Bước 6. Phân loại điều luật

Toàn bộ BLHS có 2 loại lớn:

```text
1. General article
   - quy định chung
   - nguyên tắc
   - hình phạt
   - xóa án tích
   - pháp nhân thương mại
   - người dưới 18 tuổi

2. Crime article
   - điều quy định tội danh cụ thể
```

Rule đơn giản:

```text
Nếu title bắt đầu bằng "Tội "
→ crime_article

Nếu nằm trong Phần thứ hai "Các tội phạm"
và title chứa "Tội "
→ crime_article

Ngược lại
→ general_article
```

Output thêm field:

```json
{
  "article_type": "crime_article",
  "crime_name": "Tội trộm cắp tài sản"
}
```

---

## Bước 7. Extract hình phạt

Tìm trong khoản/điểm các cụm:

```text
phạt tù
phạt tiền
cải tạo không giam giữ
tù chung thân
tử hình
cấm đảm nhiệm chức vụ
cấm hành nghề
tịch thu tài sản
trục xuất
quản chế
cấm cư trú
```

Output có thể thêm vào `law_clauses.jsonl`:

```json
{
  "penalty_text": "phạt tù từ 06 tháng đến 03 năm",
  "penalty_type": "phạt tù",
  "penalty_min": "06 tháng",
  "penalty_max": "03 năm"
}
```

---

## Bước 8. Build chunks cho RAG

Chunk theo cấu trúc pháp lý, không chunk ngẫu nhiên.

Chiến lược:

```text
Nếu điều ngắn:
  1 chunk = 1 điều

Nếu điều dài:
  1 chunk = 1 khoản

Nếu khoản có nhiều điểm:
  chunk khoản + giữ danh sách điểm
```

Output:

```text
law_chunks.jsonl
```

Schema:

```json
{
  "chunk_id": "CHUNK_BLHS_DIEU_173_KHOAN_1",
  "doc_id": "BLHS_2015",
  "article_id": "BLHS_DIEU_173",
  "clause_id": "BLHS_DIEU_173_KHOAN_1",
  "chunk_type": "law_clause",
  "article_no": "173",
  "title": "Điều 173. Tội trộm cắp tài sản",
  "text": "...",
  "citation_label": "Khoản 1 Điều 173 Bộ luật Hình sự 2015",
  "linked_entities": [
    "Tội trộm cắp tài sản",
    "Điều 173 Bộ luật Hình sự 2015",
    "Phạt tù"
  ]
}
```

---

# 5. Build Knowledge Graph

## Node types

```text
LawCode
Part
Chapter
Section
LawArticle
Clause
Point
Crime
Penalty
LegalConcept
```

## Edge types

```text
HAS_PART
HAS_CHAPTER
HAS_SECTION
HAS_ARTICLE
HAS_CLAUSE
HAS_POINT
DEFINED_IN
HAS_PENALTY
BELONGS_TO_CHAPTER
REFERENCES
```

Ví dụ:

```text
Bộ luật Hình sự 2015
  └── HAS_CHAPTER → Chương XVI

Chương XVI
  └── HAS_ARTICLE → Điều 173

Tội trộm cắp tài sản
  └── DEFINED_IN → Điều 173

Điều 173
  └── HAS_CLAUSE → Khoản 1 Điều 173

Khoản 1 Điều 173
  └── HAS_PENALTY → Phạt tù từ 06 tháng đến 03 năm
```

Output:

```text
nodes.csv
edges.csv
triples.jsonl
```

---

# 6. Output cuối cùng

Sau pipeline, bạn có:

```text
data/processed/law_articles.jsonl
```

Toàn bộ điều luật.

```text
data/processed/law_clauses.jsonl
```

Toàn bộ khoản.

```text
data/processed/law_points.jsonl
```

Toàn bộ điểm.

```text
data/processed/law_chunks.jsonl
```

Dùng cho embedding/RAG.

```text
data/kg/nodes.csv
data/kg/edges.csv
data/kg/triples.jsonl
```

Dùng cho Neo4j/GraphRAG.

---

# 7. Pipeline tổng quát

```text
Thư Viện Pháp Luật HTML
        ↓
Crawl raw HTML
        ↓
Clean main legal text
        ↓
Parse Phần / Chương / Mục / Điều
        ↓
Parse Khoản / Điểm
        ↓
Classify general_article vs crime_article
        ↓
Extract penalty
        ↓
Build legal chunks
        ↓
Build KG triples
        ↓
Neo4j + FAISS + BM25
        ↓
GraphRAG ready
```

---

# 8. Lưu ý quan trọng

Vì crawl toàn bộ BLHS nên không cần seed 7 nhóm nữa. Nhưng mục lục PDF vẫn hữu ích để:

```text
đối chiếu số lượng chương/điều
kiểm tra điều bị thiếu
kiểm tra thứ tự cấu trúc
```

Tức là:

```text
PDF mục lục = checklist kiểm tra
HTML web = nguồn nội dung chính
```

Đây là hướng hợp lý hơn nếu bạn muốn hệ thống bao phủ toàn bộ Bộ luật Hình sự.
