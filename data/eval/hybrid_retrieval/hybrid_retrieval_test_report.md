# Hybrid Retrieval Test Report

Generated at: `2026-05-13T22:48:04`

Summary: **10/10** queries succeeded.

## Q01 - penalty_lookup

**Query:** Trộm cắp tài sản bị phạt bao nhiêu năm?

**Expected hint:** Điều 173, các khoản hình phạt chính

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q01.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Trộm cắp tài sản bị phạt bao nhiêu năm? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q01.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_173_CLAUSE_3` | clause | Khoản 3 Điều 173 Bộ luật Hình sự 2015 | 0.03083491 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_173_CLAUSE_4` | clause | Khoản 4 Điều 173 Bộ luật Hình sự 2015 | 0.03055037 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_173_ARTICLE` | article | Điều 173 Bộ luật Hình sự 2015 | 0.03021354 | ['bm25', 'dense'] |
| 4 | `CHUNK_BLHS_173_CLAUSE_2` | clause | Khoản 2 Điều 173 Bộ luật Hình sự 2015 | 0.02920635 | ['bm25', 'dense'] |
| 5 | `CHUNK_SEM_PENALTY_FRAME_PENALTY_5CB9B4EC703EC92D` | semantic_penalty_frame | Khoản 4 Điều 173 Bộ luật Hình sự 2015 | 0.02721214 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_BLHS_173_CLAUSE_3`: Khoản 3 Điều 173. 3. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 07 năm đến 15 năm : a) Chiếm đoạt tài sản trị giá từ 200.000.000 đồng đến dưới 500.000.000 đồng; b) Trộm cắp tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng nhưng thuộc một trong 
- `CHUNK_BLHS_173_CLAUSE_4`: Khoản 4 Điều 173. 4. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 12 năm đến 20 năm : a) Chiếm đoạt tài sản trị giá 500.000.000 đồng trở lên; b) Trộm cắp tài sản trị giá từ 200.000.000 đồng đến dưới 500.000.000 đồng nhưng thuộc một trong các trường hợp quy đ
- `CHUNK_BLHS_173_ARTICLE`: Điều 173. Tội trộm cắp tài sản Khoản 1 Điều 173. 1. Người nào trộm cắp tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06
- `CHUNK_BLHS_173_CLAUSE_2`: Khoản 2 Điều 173. 2. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm : a) Có tổ chức; b) Có tính chất chuyên nghiệp; c) Chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng; d) Dùng thủ đoạn xảo quyệt, nguy hiểm; đ) Hành hun
- `CHUNK_SEM_PENALTY_FRAME_PENALTY_5CB9B4EC703EC92D`: Khoản 4 Điều 173 Bộ luật Hình sự 2015 quy định khung hình phạt: thì bị phạt tù từ 12 năm đến 20 năm. Khung này áp dụng khi có một trong các tình tiết định khung: Chiếm đoạt tài sản trị giá 500.000.000 đồng trở lên; Trộm cắp tài sản trị giá từ 200.000.000 đồng đến dưới 500.000.000

---

## Q02 - qualified_penalty_lookup

**Query:** Trộm cắp có tổ chức thì bị xử lý thế nào?

**Expected hint:** Điểm a khoản 2 Điều 173, phạt tù 02 đến 07 năm

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q02.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Trộm cắp có tổ chức thì bị xử lý thế nào? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q02.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_173_ARTICLE` | article | Điều 173 Bộ luật Hình sự 2015 | 0.03083491 | ['bm25', 'dense'] |
| 2 | `CHUNK_SEM_CRIME_BLHS_173` | semantic_crime | Điều 173 Bộ luật Hình sự 2015 | 0.03009207 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_173_CLAUSE_2` | clause | Khoản 2 Điều 173 Bộ luật Hình sự 2015 | 0.03001792 | ['bm25', 'dense'] |
| 4 | `CHUNK_BLHS_173_CLAUSE_1` | clause | Khoản 1 Điều 173 Bộ luật Hình sự 2015 | 0.02825871 | ['bm25', 'dense'] |
| 5 | `CHUNK_SEM_PENALTY_FRAME_PENALTY_47817D128C1C3721` | semantic_penalty_frame | Khoản 2 Điều 173 Bộ luật Hình sự 2015 | 0.02685652 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_BLHS_173_ARTICLE`: Điều 173. Tội trộm cắp tài sản Khoản 1 Điều 173. 1. Người nào trộm cắp tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06
- `CHUNK_SEM_CRIME_BLHS_173`: Tội trộm cắp tài sản được quy định tại Điều 173 Bộ luật Hình sự 2015. Điều luật này gồm 5 khoản, có 5 khung hình phạt chính và 13 tình tiết định khung được trích xuất trong KG.
- `CHUNK_BLHS_173_CLAUSE_2`: Khoản 2 Điều 173. 2. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 02 năm đến 07 năm : a) Có tổ chức; b) Có tính chất chuyên nghiệp; c) Chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng; d) Dùng thủ đoạn xảo quyệt, nguy hiểm; đ) Hành hun
- `CHUNK_BLHS_173_CLAUSE_1`: Khoản 1 Điều 173. 1. Người nào trộm cắp tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm : a) Đã bị xử
- `CHUNK_SEM_PENALTY_FRAME_PENALTY_47817D128C1C3721`: Khoản 2 Điều 173 Bộ luật Hình sự 2015 quy định khung hình phạt: thì bị phạt tù từ 02 năm đến 07 năm. Khung này áp dụng khi có một trong các tình tiết định khung: Có tổ chức; Có tính chất chuyên nghiệp; Chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng; Dùng 

---

## Q03 - penalty_lookup

**Query:** Cướp tài sản bị phạt thế nào theo Bộ luật Hình sự?

**Expected hint:** Điều 168

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q03.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Cướp tài sản bị phạt thế nào theo Bộ luật Hình sự? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q03.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_171_CLAUSE_1` | clause | Khoản 1 Điều 171 Bộ luật Hình sự 2015 | 0.02957165 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_173_ARTICLE` | article | Điều 173 Bộ luật Hình sự 2015 | 0.01639344 | ['dense'] |
| 3 | `CHUNK_SEM_CRIME_BLHS_168` | semantic_crime | Điều 168 Bộ luật Hình sự 2015 | 0.01639344 | ['bm25'] |
| 4 | `CHUNK_BLHS_168_ARTICLE` | article | Điều 168 Bộ luật Hình sự 2015 | 0.01612903 | ['dense'] |
| 5 | `CHUNK_SEM_CRIME_BLHS_171` | semantic_crime | Điều 171 Bộ luật Hình sự 2015 | 0.01612903 | ['bm25'] |

Top previews:

- `CHUNK_BLHS_171_CLAUSE_1`: Khoản 1 Điều 171. 1. Người nào cướp giật tài sản của người khác, thì bị phạt tù từ 01 năm đến 05 năm.
- `CHUNK_BLHS_173_ARTICLE`: Điều 173. Tội trộm cắp tài sản Khoản 1 Điều 173. 1. Người nào trộm cắp tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06
- `CHUNK_SEM_CRIME_BLHS_168`: Tội cướp tài sản được quy định tại Điều 168 Bộ luật Hình sự 2015. Điều luật này gồm 6 khoản, có 6 khung hình phạt chính và 15 tình tiết định khung được trích xuất trong KG.
- `CHUNK_BLHS_168_ARTICLE`: Điều 168. Tội cướp tài sản Khoản 1 Điều 168. 1. Người nào dùng vũ lực, đe dọa dùng vũ lực ngay tức khắc hoặc có hành vi khác làm cho người bị tấn công lâm vào tình trạng không thể chống cự được nhằm chiếm đoạt tài sản, thì bị phạt tù từ 03 năm đến 10 năm. Khoản 2 Điều 168. 2. Phạ
- `CHUNK_SEM_CRIME_BLHS_171`: Tội cướp giật tài sản được quy định tại Điều 171 Bộ luật Hình sự 2015. Điều luật này gồm 5 khoản, có 5 khung hình phạt chính và 16 tình tiết định khung được trích xuất trong KG.

---

## Q04 - penalty_lookup

**Query:** Lừa đảo chiếm đoạt tài sản bị phạt bao nhiêu năm?

**Expected hint:** Điều 174

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q04.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Lừa đảo chiếm đoạt tài sản bị phạt bao nhiêu năm? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q04.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_174_ARTICLE` | article | Điều 174 Bộ luật Hình sự 2015 | 0.03076923 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_170_ARTICLE` | article | Điều 170 Bộ luật Hình sự 2015 | 0.02857726 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_355_ARTICLE` | article | Điều 355 Bộ luật Hình sự 2015 | 0.02778314 | ['bm25', 'dense'] |
| 4 | `CHUNK_BLHS_174_CLAUSE_3` | clause | Khoản 3 Điều 174 Bộ luật Hình sự 2015 | 0.01639344 | ['dense'] |
| 5 | `CHUNK_SEM_CRIME_BLHS_174` | semantic_crime | Điều 174 Bộ luật Hình sự 2015 | 0.01639344 | ['bm25'] |

Top previews:

- `CHUNK_BLHS_174_ARTICLE`: Điều 174. Tội lừa đảo chiếm đoạt tài sản Khoản 1 Điều 174. 1. Người nào bằng thủ đoạn gian dối chiếm đoạt tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì bị phạt cải tạo không gia
- `CHUNK_BLHS_170_ARTICLE`: Điều 170. Tội cưỡng đoạt tài sản Khoản 1 Điều 170. 1. Người nào đe dọa sẽ dùng vũ lực hoặc có thủ đoạn khác uy hiếp tinh thần người khác nhằm chiếm đoạt tài sản, thì bị phạt tù từ 01 năm đến 05 năm. Khoản 2 Điều 170. 2. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt
- `CHUNK_BLHS_355_ARTICLE`: Điều 355. Tội lạm dụng chức vụ, quyền hạn chiếm đoạt tài sản Khoản 1 Điều 355. 1. Người nào lạm dụng chức vụ, quyền hạn chiếm đoạt tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 100.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì
- `CHUNK_BLHS_174_CLAUSE_3`: Khoản 3 Điều 174. 3. Phạm tội thuộc một trong các trường hợp sau đây, thì bị phạt tù từ 07 năm đến 15 năm: a) Chiếm đoạt tài sản trị giá từ 200.000.000 đồng đến dưới 500.000.000 đồng; b) Chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng nhưng thuộc một trong
- `CHUNK_SEM_CRIME_BLHS_174`: Tội lừa đảo chiếm đoạt tài sản được quy định tại Điều 174 Bộ luật Hình sự 2015. Điều luật này gồm 5 khoản, có 6 khung hình phạt chính và 13 tình tiết định khung được trích xuất trong KG.

---

## Q05 - comparison

**Query:** Tội lạm dụng tín nhiệm chiếm đoạt tài sản khác gì lừa đảo chiếm đoạt tài sản?

**Expected hint:** Điều 175 và Điều 174

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q05.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Tội lạm dụng tín nhiệm chiếm đoạt tài sản khác gì lừa đảo chiếm đoạt tài sản? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q05.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_SEM_CRIME_BLHS_175` | semantic_crime | Điều 175 Bộ luật Hình sự 2015 | 0.03105441 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_175_ARTICLE` | article | Điều 175 Bộ luật Hình sự 2015 | 0.03100962 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_175_CLAUSE_1` | clause | Khoản 1 Điều 175 Bộ luật Hình sự 2015 | 0.02869353 | ['bm25', 'dense'] |
| 4 | `CHUNK_BLHS_174_ARTICLE` | article | Điều 174 Bộ luật Hình sự 2015 | 0.02843889 | ['bm25', 'dense'] |
| 5 | `CHUNK_BLHS_175_CLAUSE_1_POINT_A` | point | Điểm a khoản 1 Điều 175 Bộ luật Hình sự 2015 | 0.01639344 | ['dense'] |

Top previews:

- `CHUNK_SEM_CRIME_BLHS_175`: Tội lạm dụng tín nhiệm chiếm đoạt tài sản được quy định tại Điều 175 Bộ luật Hình sự 2015. Điều luật này gồm 5 khoản, có 5 khung hình phạt chính và 8 tình tiết định khung được trích xuất trong KG.
- `CHUNK_BLHS_175_ARTICLE`: Điều 175. Tội lạm dụng tín nhiệm chiếm đoạt tài sản Khoản 1 Điều 175. 1. Người nào thực hiện một trong những hành vi sau đây chiếm đoạt tài sản của người khác trị giá từ 4.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 4.000.000 đồng nhưng đã bị xử phạt vi phạm hành chính về hàn
- `CHUNK_BLHS_175_CLAUSE_1`: Khoản 1 Điều 175. 1. Người nào thực hiện một trong những hành vi sau đây chiếm đoạt tài sản của người khác trị giá từ 4.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 4.000.000 đồng nhưng đã bị xử phạt vi phạm hành chính về hành vi chiếm đoạt hoặc đã bị kết án về tội này hoặc về
- `CHUNK_BLHS_174_ARTICLE`: Điều 174. Tội lừa đảo chiếm đoạt tài sản Khoản 1 Điều 174. 1. Người nào bằng thủ đoạn gian dối chiếm đoạt tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng thuộc một trong các trường hợp sau đây, thì bị phạt cải tạo không gia
- `CHUNK_BLHS_175_CLAUSE_1_POINT_A`: Điểm a khoản 1 Điều 175. a) Vay, mượn, thuê tài sản của người khác hoặc nhận được tài sản của người khác bằng các hình thức hợp đồng rồi dùng thủ đoạn gian dối chiếm đoạt tài sản đó hoặc đến thời hạn trả lại tài sản mặc dù có điều kiện, khả năng nhưng cố tình không trả;

---

## Q06 - sentencing_circumstance_lookup

**Query:** Tình tiết giảm nhẹ trách nhiệm hình sự gồm những gì?

**Expected hint:** Điều 51

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q06.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Tình tiết giảm nhẹ trách nhiệm hình sự gồm những gì? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q06.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_84_ARTICLE` | article | Điều 84 Bộ luật Hình sự 2015 | 0.03201844 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_51_ARTICLE` | article | Điều 51 Bộ luật Hình sự 2015 | 0.03177806 | ['bm25', 'dense'] |
| 3 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_51_1_T` | semantic_sentencing_circumstance | Điểm t khoản 1 Điều 51 Bộ luật Hình sự 2015 | 0.03021354 | ['bm25', 'dense'] |
| 4 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_51_1_A` | semantic_sentencing_circumstance | Điểm a khoản 1 Điều 51 Bộ luật Hình sự 2015 | 0.02987737 | ['bm25', 'dense'] |
| 5 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_51_1_R` | semantic_sentencing_circumstance | Điểm r khoản 1 Điều 51 Bộ luật Hình sự 2015 | 0.02921109 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_BLHS_84_ARTICLE`: Điều 84. Các tình tiết giảm nhẹ trách nhiệm hình sự áp dụng đối với pháp nhân thương mại Khoản 1 Điều 84. 1. Các tình tiết sau đây là tình tiết giảm nhẹ trách nhiệm hình sự: a) Đã ngăn chặn hoặc làm giảm bớt tác hại của tội phạm; b) Tự nguyện sửa chữa, bồi thường thiệt hại hoặc k
- `CHUNK_BLHS_51_ARTICLE`: Điều 51. Các tình tiết giảm nhẹ trách nhiệm hình sự Khoản 1 Điều 51. 1. Các tình tiết sau đây là tình tiết giảm nhẹ trách nhiệm hình sự: a) Người phạm tội đã ngăn chặn hoặc làm giảm bớt tác hại của tội phạm; b) Người phạm tội tự nguyện sửa chữa, bồi thường thiệt hại hoặc khắc phụ
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_51_1_T`: Điểm t khoản 1 Điều 51 Bộ luật Hình sự 2015 quy định tình tiết giảm nhẹ: Người phạm tội tích cực giúp đỡ các cơ quan có trách nhiệm phát hiện hoặc điều tra tội phạm.
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_51_1_A`: Điểm a khoản 1 Điều 51 Bộ luật Hình sự 2015 quy định tình tiết giảm nhẹ: Người phạm tội đã ngăn chặn hoặc làm giảm bớt tác hại của tội phạm.
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_51_1_R`: Điểm r khoản 1 Điều 51 Bộ luật Hình sự 2015 quy định tình tiết giảm nhẹ: Người phạm tội tự thú.

---

## Q07 - sentencing_circumstance_lookup

**Query:** Tình tiết tăng nặng trách nhiệm hình sự gồm những gì?

**Expected hint:** Điều 52

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q07.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Tình tiết tăng nặng trách nhiệm hình sự gồm những gì? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q07.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_52_ARTICLE` | article | Điều 52 Bộ luật Hình sự 2015 | 0.03252247 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_85_ARTICLE` | article | Điều 85 Bộ luật Hình sự 2015 | 0.03177806 | ['bm25', 'dense'] |
| 3 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_L` | semantic_sentencing_circumstance | Điểm l khoản 1 Điều 52 Bộ luật Hình sự 2015 | 0.02963126 | ['bm25', 'dense'] |
| 4 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_G` | semantic_sentencing_circumstance | Điểm g khoản 1 Điều 52 Bộ luật Hình sự 2015 | 0.02921109 | ['bm25', 'dense'] |
| 5 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_A` | semantic_sentencing_circumstance | Điểm a khoản 1 Điều 52 Bộ luật Hình sự 2015 | 0.0290404 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_BLHS_52_ARTICLE`: Điều 52. Các tình tiết tăng nặng trách nhiệm hình sự Khoản 1 Điều 52. 1. Chỉ các tình tiết sau đây mới là tình tiết tăng nặng trách nhiệm hình sự: a) Phạm tội có tổ chức; b) Phạm tội có tính chất chuyên nghiệp; c) Lợi dụng chức vụ, quyền hạn để phạm tội; d) Phạm tội có tính chất 
- `CHUNK_BLHS_85_ARTICLE`: Điều 85. Các tình tiết tăng nặng trách nhiệm hình sự áp dụng đối với pháp nhân thương mại Khoản 1 Điều 85. 1. Chỉ các tình tiết sau đây mới là tình tiết tăng nặng trách nhiệm hình sự: a) Câu kết với pháp nhân thương mại khác để phạm tội; b) Cố ý thực hiện tội phạm đến cùng; c) Ph
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_L`: Điểm l khoản 1 Điều 52 Bộ luật Hình sự 2015 quy định tình tiết tăng nặng: Lợi dụng hoàn cảnh chiến tranh, tình trạng khẩn cấp, thiên tai, dịch bệnh hoặc những khó khăn đặc biệt khác của xã hội để phạm tội.
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_G`: Điểm g khoản 1 Điều 52 Bộ luật Hình sự 2015 quy định tình tiết tăng nặng: Phạm tội 02 lần trở lên.
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_A`: Điểm a khoản 1 Điều 52 Bộ luật Hình sự 2015 quy định tình tiết tăng nặng: Phạm tội có tổ chức.

---

## Q08 - juvenile_rule_lookup

**Query:** Người dưới 18 tuổi phạm tội có được giảm nhẹ hình phạt không?

**Expected hint:** quy định đối với người dưới 18 tuổi phạm tội

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q08.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Người dưới 18 tuổi phạm tội có được giảm nhẹ hình phạt không? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q08.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_105_ARTICLE` | article | Điều 105 Bộ luật Hình sự 2015 | 0.03252247 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_91_CLAUSE_6` | clause | Khoản 6 Điều 91 Bộ luật Hình sự 2015 | 0.03154496 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_91_ARTICLE` | article | Điều 91 Bộ luật Hình sự 2015 | 0.03128055 | ['bm25', 'dense'] |
| 4 | `CHUNK_BLHS_98_ARTICLE` | article | Điều 98 Bộ luật Hình sự 2015 | 0.02932363 | ['bm25', 'dense'] |
| 5 | `CHUNK_BLHS_103_CLAUSE_1` | clause | Khoản 1 Điều 103 Bộ luật Hình sự 2015 | 0.02859477 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_BLHS_105_ARTICLE`: Điều 105. Giảm mức hình phạt đã tuyên Khoản 1 Điều 105. 1. Người dưới 18 tuổi phạm tội bị phạt cải tạo không giam giữ hoặc phạt tù, nếu có tiến bộ và đã chấp hành được một phần tư thời hạn, thì được Tòa án xét giảm; riêng đối với hình phạt tù, mỗi lần có thể giảm đến 04 năm nhưng
- `CHUNK_BLHS_91_CLAUSE_6`: Khoản 6 Điều 91. 6. Tòa án chỉ áp dụng hình phạt tù có thời hạn đối với người dưới 18 tuổi phạm tội khi xét thấy các hình phạt và biện pháp giáo dục khác không có tác dụng răn đe, phòng ngừa. Khi xử phạt tù có thời hạn, Tòa án cho người dưới 18 tuổi phạm tội được hưởng mức án nhẹ
- `CHUNK_BLHS_91_ARTICLE`: Điều 91. Nguyên tắc xử lý đối với người dưới 18 tuổi phạm tội Khoản 1 Điều 91. 1. Việc xử lý người dưới 18 tuổi phạm tội phải bảo đảm lợi ích tốt nhất của người dưới 18 tuổi và chủ yếu nhằm mục đích giáo dục, giúp đỡ họ sửa chữa sai lầm, phát triển lành mạnh, trở thành công dân c
- `CHUNK_BLHS_98_ARTICLE`: Điều 98. Các hình phạt được áp dụng đối với người dưới 18 tuổi phạm tội Khoản 1 Điều 98. 1. Cảnh cáo. Khoản 2 Điều 98. 2. Phạt tiền. Khoản 3 Điều 98. 3. Cải tạo không giam giữ. Khoản 4 Điều 98. 4. Tù có thời hạn.
- `CHUNK_BLHS_103_CLAUSE_1`: Khoản 1 Điều 103. 1. Khi xét xử cùng một lần người dưới 18 tuổi phạm nhiều tội thì Tòa án quyết định hình phạt đối với từng tội và tổng hợp hình phạt chung theo quy định tại Điều 55 của Bộ luật này . Nếu hình phạt chung là cải tạo không giam giữ thì mức hình phạt cao nhất được áp

---

## Q09 - legal_rule_lookup

**Query:** Án treo được áp dụng khi nào?

**Expected hint:** Điều 65 hoặc điều kiện hưởng án treo

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q09.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Án treo được áp dụng khi nào? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q09.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_BLHS_65_ARTICLE` | article | Điều 65 Bộ luật Hình sự 2015 | 0.03278689 | ['bm25', 'dense'] |
| 2 | `CHUNK_BLHS_7_ARTICLE` | article | Điều 7 Bộ luật Hình sự 2015 | 0.03011775 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_65_CLAUSE_5` | clause | Khoản 5 Điều 65 Bộ luật Hình sự 2015 | 0.02957165 | ['bm25', 'dense'] |
| 4 | `CHUNK_BLHS_7_CLAUSE_2` | clause | Khoản 2 Điều 7 Bộ luật Hình sự 2015 | 0.0292735 | ['bm25', 'dense'] |
| 5 | `CHUNK_BLHS_65_CLAUSE_3` | clause | Khoản 3 Điều 65 Bộ luật Hình sự 2015 | 0.02911605 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_BLHS_65_ARTICLE`: Điều 65. Án treo Khoản 1 Điều 65. 1. Khi xử phạt tù không quá 03 năm, căn cứ vào nhân thân của người phạm tội và các tình tiết giảm nhẹ, nếu xét thấy không cần phải bắt chấp hành hình phạt tù, thì Tòa án cho hưởng án treo và ấn định thời gian thử thách từ 01 năm đến 05 năm và thự
- `CHUNK_BLHS_7_ARTICLE`: Điều 7. Hiệu lực của Bộ luật hình sự về thời gian Khoản 1 Điều 7. 1. Điều luật được áp dụng đối với một hành vi phạm tội là điều luật đang có hiệu lực thi hành tại thời điểm mà hành vi phạm tội được thực hiện. Khoản 2 Điều 7. 2. Điều luật quy định một tội phạm mới, một hình phạt 
- `CHUNK_BLHS_65_CLAUSE_5`: Khoản 5 Điều 65. 5. Trong thời gian thử thách, nếu người được hưởng án treo cố ý vi phạm nghĩa vụ theo quy định của Luật thi hành án hình sự 02 lần trở lên, thì Tòa án có thể quyết định buộc người đó phải chấp hành hình phạt tù của bản án đã cho hưởng án treo. Trường hợp thực hiệ
- `CHUNK_BLHS_7_CLAUSE_2`: Khoản 2 Điều 7. 2. Điều luật quy định một tội phạm mới, một hình phạt nặng hơn, một tình tiết tăng nặng mới hoặc hạn chế phạm vi áp dụng án treo, miễn trách nhiệm hình sự, loại trừ trách nhiệm hình sự, miễn hình phạt, giảm hình phạt, xóa án tích và quy định khác không có lợi cho 
- `CHUNK_BLHS_65_CLAUSE_3`: Khoản 3 Điều 65. 3. Tòa án có thể quyết định áp dụng đối với người được hưởng án treo hình phạt bổ sung nếu trong điều luật áp dụng có quy định hình phạt này.

---

## Q10 - circumstance_lookup

**Query:** Phạm tội nhiều lần có phải tình tiết tăng nặng không?

**Expected hint:** Điều 52 hoặc tình tiết tăng nặng liên quan phạm tội nhiều lần

**Return code:** `0`

**Output JSON:** `data\eval\hybrid_retrieval\per_query_json\Q10.json`

**Command:**
```text
C:\Users\hadd\miniconda3\envs\vku-graphrag-py310\python.exe scripts\retrieval\hybrid_retrieve_blhs.py --query Phạm tội nhiều lần có phải tình tiết tăng nặng không? --bm25-top-n 20 --dense-top-n 20 --final-top-k 10 --output-json data\eval\hybrid_retrieval\per_query_json\Q10.json
```

| Rank | Chunk ID | Type | Citation | Score | Sources |
|---:|---|---|---|---:|---|
| 1 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_G` | semantic_sentencing_circumstance | Điểm g khoản 1 Điều 52 Bộ luật Hình sự 2015 | 0.03252247 | ['bm25', 'dense'] |
| 2 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_N` | semantic_sentencing_circumstance | Điểm n khoản 1 Điều 52 Bộ luật Hình sự 2015 | 0.03201844 | ['bm25', 'dense'] |
| 3 | `CHUNK_BLHS_52_ARTICLE` | article | Điều 52 Bộ luật Hình sự 2015 | 0.03102453 | ['bm25', 'dense'] |
| 4 | `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_K` | semantic_sentencing_circumstance | Điểm k khoản 1 Điều 52 Bộ luật Hình sự 2015 | 0.0305789 | ['bm25', 'dense'] |
| 5 | `CHUNK_BLHS_85_ARTICLE` | article | Điều 85 Bộ luật Hình sự 2015 | 0.03033088 | ['bm25', 'dense'] |

Top previews:

- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_G`: Điểm g khoản 1 Điều 52 Bộ luật Hình sự 2015 quy định tình tiết tăng nặng: Phạm tội 02 lần trở lên.
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_N`: Điểm n khoản 1 Điều 52 Bộ luật Hình sự 2015 quy định tình tiết tăng nặng: Dùng thủ đoạn , phương tiện có khả năng gây nguy hại cho nhiều người để phạm tội.
- `CHUNK_BLHS_52_ARTICLE`: Điều 52. Các tình tiết tăng nặng trách nhiệm hình sự Khoản 1 Điều 52. 1. Chỉ các tình tiết sau đây mới là tình tiết tăng nặng trách nhiệm hình sự: a) Phạm tội có tổ chức; b) Phạm tội có tính chất chuyên nghiệp; c) Lợi dụng chức vụ, quyền hạn để phạm tội; d) Phạm tội có tính chất 
- `CHUNK_SEM_SENT_CIRC_SENT_CIRC_BLHS_52_1_K`: Điểm k khoản 1 Điều 52 Bộ luật Hình sự 2015 quy định tình tiết tăng nặng: Phạm tội đối với người ở trong tình trạng không thể tự vệ được, người khuyết tật nặng hoặc khuyết tật đặc biệt nặng, người bị hạn chế khả năng nhận thức hoặc người lệ thuộc mình về mặt vật chất, tinh thần, 
- `CHUNK_BLHS_85_ARTICLE`: Điều 85. Các tình tiết tăng nặng trách nhiệm hình sự áp dụng đối với pháp nhân thương mại Khoản 1 Điều 85. 1. Chỉ các tình tiết sau đây mới là tình tiết tăng nặng trách nhiệm hình sự: a) Câu kết với pháp nhân thương mại khác để phạm tội; b) Cố ý thực hiện tội phạm đến cùng; c) Ph

---
