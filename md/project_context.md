# ĐỀ TÀI: Hệ thống trợ lý tư vấn pháp lý tiếng Việt dựa trên kiến trúc GraphRAG

---

## 1.Giới thiệu đề tài

Trong bối cảnh chuyển đổi số và sự phát triển của trí tuệ nhân tạo, nhu cầu tiếp cận thông tin pháp lý một cách nhanh chóng, chính xác và dễ hiểu ngày càng tăng cao. Tuy nhiên, hệ thống văn bản pháp luật Việt Nam hiện nay có khối lượng lớn, cấu trúc phức tạp và khó tiếp cận đối với người dùng phổ thông.

Đề tài này hướng đến việc xây dựng một hệ thống trợ lý tư vấn pháp lý tiếng Việt, có khả năng:
- Hiểu truy vấn ngôn ngữ tự nhiên
- Truy xuất thông tin pháp lý liên quan
- Sinh câu trả lời có căn cứ pháp luật

Hệ thống sử dụng kiến trúc **GraphRAG (Graph-based Retrieval Augmented Generation)** nhằm kết hợp:
- Biểu diễn tri thức dạng đồ thị (Knowledge Graph)
- Truy xuất thông tin (Retrieval)
- Sinh ngôn ngữ tự nhiên bằng mô hình ngôn ngữ lớn (LLM)

---

## 2.Mục tiêu đề tài

### 2.1 Mục tiêu tổng quát
Xây dựng hệ thống trợ lý tư vấn pháp lý tiếng Việt dựa trên GraphRAG, có khả năng hỗ trợ người dùng tra cứu và hiểu thông tin pháp lý một cách hiệu quả.

### 2.2 Mục tiêu cụ thể
- Thu thập và xây dựng tập dữ liệu pháp lý tiếng Việt
- Xây dựng đồ thị tri thức pháp lý (Legal Knowledge Graph)
- Thiết kế cơ chế truy xuất kết hợp giữa văn bản và đồ thị
- Tích hợp mô hình ngôn ngữ để sinh câu trả lời
- Đảm bảo câu trả lời có trích dẫn và có thể giải thích

---

## 3. Phạm vi đề tài

### 3.1 Domain lựa chọn
Đề tài tập trung vào **Luật Hình sự Việt Nam**, cụ thể là một tập con gồm các tội danh phổ biến.

### 3.2 Phạm vi nội dung
- Khoảng 15–25 tội danh tiêu biểu
- Các điều luật liên quan trong Bộ luật Hình sự
- Một số án lệ hoặc bản án thực tế

### 3.3 Phạm vi hệ thống
Hệ thống hỗ trợ:
- Trả lời câu hỏi pháp lý cơ bản
- So sánh các tội danh
- Tra cứu hình phạt
- Gợi ý điều luật liên quan

Không bao gồm:
- Tư vấn pháp lý chuyên sâu thay thế luật sư
- Bao phủ toàn bộ hệ thống pháp luật Việt Nam

---

## 4. Dữ liệu sử dụng

### 4.1 Nguồn dữ liệu
- Văn bản luật (Bộ luật Hình sự, nghị định, thông tư)
- Án lệ và bản án
- Tài liệu giải thích pháp luật

### 4.2 Thành phần dữ liệu
- Điều luật
- Tội danh
- Hình phạt
- Hành vi vi phạm
- Tình huống pháp lý (case)

### 4.3 Đặc điểm dữ liệu
- Văn bản dài, nhiều cấu trúc phân cấp (chương, điều, khoản)
- Ngôn ngữ chuyên ngành pháp lý
- Có nhiều mối quan hệ giữa các thực thể

---

## 5. Hướng tiếp cận

### 5.1 Knowledge Graph
- Biểu diễn các thực thể pháp lý dưới dạng node
- Biểu diễn mối quan hệ giữa các thực thể dưới dạng edge

Ví dụ:
- Tội danh → Điều luật
- Điều luật → Hình phạt
- Vụ án → Áp dụng điều luật

---

### 5.2 Retrieval Augmented Generation (RAG)
- Truy xuất các đoạn văn bản liên quan từ dữ liệu
- Cung cấp làm ngữ cảnh cho mô hình ngôn ngữ

---

### 5.3 GraphRAG
- Kết hợp truy xuất ngữ nghĩa (semantic retrieval)
- Mở rộng thông tin dựa trên đồ thị tri thức
- Tổ chức lại ngữ cảnh trước khi đưa vào mô hình sinh

---

## 6. Ý nghĩa đề tài

### 6.1 Về mặt học thuật
- Ứng dụng GraphRAG trong miền pháp lý tiếng Việt
- Kết hợp giữa NLP, Knowledge Graph và LLM

### 6.2 Về mặt thực tiễn
- Hỗ trợ người dùng tra cứu pháp luật dễ dàng hơn
- Giảm thời gian tìm kiếm thông tin
- Tăng khả năng tiếp cận pháp luật

---

## 7. Thách thức

- Thiếu dataset pháp lý tiếng Việt chuẩn
- Văn bản pháp luật phức tạp, khó xử lý
- Khó trích xuất quan hệ chính xác
- Đảm bảo tính đúng đắn của câu trả lời
- Tránh hallucination từ mô hình ngôn ngữ

---

## 8.Định hướng phát triển

- Mở rộng thêm các lĩnh vực pháp luật khác
- Cải thiện độ chính xác của Knowledge Graph
- Tối ưu retrieval và reasoning
- Phát triển giao diện người dùng thân thiện
- Tích hợp multi-turn conversation

---

## 9. Kết luận

Đề tài hướng đến việc xây dựng một hệ thống trợ lý pháp lý thông minh, tận dụng sức mạnh của GraphRAG để cung cấp thông tin pháp luật chính xác, có cấu trúc và dễ hiểu. Đây là một hướng tiếp cận tiềm năng trong việc ứng dụng AI vào lĩnh vực pháp lý tại Việt Nam.

---