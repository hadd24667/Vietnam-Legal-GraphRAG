# BLHS GraphRAG — BE + FE Build Context (Modern Light Blue UI)

> Mục tiêu: dùng file này làm **context + vibe prompt** cho Copilot / Claude / Cursor / VS Code AI để xây dựng giai đoạn **Backend + Frontend** cho hệ thống hỏi đáp pháp luật BLHS bằng GraphRAG.

---

## 1. Bối cảnh hiện tại

Dự án hiện đã có **online pipeline chạy end-to-end thành công**:

```text
Hybrid Retrieval
→ Graph Grounding
→ Graph Expansion
→ Collect Context
→ Organize Context
→ Answer Generation
```

Kết quả đã đạt được:

- Truy vấn mẫu: `Trộm cắp có tổ chức thì bị xử lý thế nào?`
- Hệ thống xác định đúng:
  - Điều 173
  - Khoản 2
  - Điểm a
  - Tình tiết: `Có tổ chức`
- Context được chọn đúng:
  - `[1]` Điểm a khoản 2 Điều 173
  - `[2]` Khoản 2 Điều 173
  - `[3]` Semantic penalty frame
  - `[4]` Khoản 5 Điều 173
- LLM Groq trả lời tốt, thời gian nhanh (~ dưới 1 giây trong test gần nhất)

Ví dụ answer hiện tại:

```text
Trộm cắp có tổ chức [1] sẽ bị xử lý theo khung hình phạt từ 02 năm đến 07 năm tù [2].
Ngoài ra, người phạm tội còn có thể bị phạt tiền từ 5.000.000 đồng đến 50.000.000 đồng [4].
```

---

## 2. Mục tiêu giai đoạn này

Bây giờ cần xây dựng thành **một hệ thống hoàn chỉnh có Backend + Frontend**.

### Mục tiêu cụ thể

1. Tạo **Backend FastAPI** để expose pipeline thành API.
2. Tạo **Frontend hiện đại, đẹp, dễ nhìn**, phù hợp demo và mở rộng sau này.
3. FE phải hỗ trợ:
   - nhập câu hỏi pháp luật
   - hiển thị answer
   - hiển thị citations
   - hiển thị debug info / context / timing
4. Thiết kế UI theo phong cách:
   - **xanh dương nhạt hiện đại**
   - **trắng sạch**
   - **một số màu phụ họa nhẹ**
   - cảm giác chuyên nghiệp, công nghệ, đáng tin cậy, tối giản, dễ đọc

---

## 3. Trạng thái pipeline hiện tại

Pipeline CLI hiện có thể xem như nguồn chân lý:

```text
scripts/retrieval/run_online_graphrag_blhs.py
```

Pipeline này tạo:

```text
data/runtime/{request_id}/
  retrieval.json
  grounding.json
  expansion.json
  context.json
  organized_context.json
  answer.json
  final_response.json
```

`final_response.json` là output chính để Backend trả cho Frontend.

---

## 4. Kiến trúc hệ thống mong muốn

```text
Frontend (React / Next.js)
  ↓
Backend API (FastAPI)
  ↓
GraphRAG Service
  ↓
run_online_graphrag_blhs.py
  ↓
Intermediate JSON artifacts
  ↓
final_response.json
```

---

## 5. Kiến trúc Backend đề xuất

## Công nghệ

- Python
- FastAPI
- Pydantic
- Uvicorn
- subprocess (giai đoạn đầu)
- Có thể refactor dần sang import function sau

## Cấu trúc thư mục đề xuất

```text
backend/
  app/
    main.py
    config.py
    schemas.py

    routers/
      chat.py
      health.py
      models.py

    services/
      graphrag_service.py
      process_runner.py

    utils/
      paths.py
      response_mapper.py
      errors.py
```

## API tối thiểu

### `GET /api/health`

Trả về trạng thái backend:

```json
{
  "status": "ok"
}
```

### `GET /api/models`

Trả về provider và model khả dụng:

```json
{
  "providers": {
    "groq": [
      "llama-3.3-70b-versatile",
      "llama-3.1-8b-instant"
    ],
    "ollama": [
      "qwen2.5:7b"
    ]
  }
}
```

### `POST /api/chat`

Request:

```json
{
  "query": "Trộm cắp có tổ chức thì bị xử lý thế nào?",
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "max_chunks": 4,
  "debug": true
}
```

Response:

```json
{
  "success": true,
  "query": "...",
  "answer": "...",
  "citations": [...],
  "focus_summary": {...},
  "selected_chunks": [...],
  "timing": {...},
  "provider": "groq",
  "model": "llama-3.3-70b-versatile"
}
```

---

## 6. Kiến trúc Frontend đề xuất

## Công nghệ

- Next.js 14 hoặc React
- TypeScript
- Tailwind CSS
- Axios hoặc fetch
- Có thể dùng shadcn/ui nếu muốn UI đẹp nhanh

## Cấu trúc thư mục gợi ý

```text
frontend/
  src/
    app/
      page.tsx

    components/
      layout/
        AppHeader.tsx
        AppSidebar.tsx
        MainContainer.tsx

      chat/
        ChatInput.tsx
        AnswerPanel.tsx
        CitationPanel.tsx
        DebugPanel.tsx
        ModelSelector.tsx
        LoadingState.tsx

    services/
      api.ts

    types/
      chat.ts
```

---

## 7. UI / UX Style Guide

## Mục tiêu cảm giác giao diện

UI cần cho cảm giác:

- hiện đại
- sáng
- chuyên nghiệp
- công nghệ
- dễ đọc
- pháp lý nhưng không nặng nề
- gọn gàng và đáng tin cậy

## Tông màu chủ đạo

### Primary palette

- **Primary Blue**: `#4A90E2`
- **Soft Blue**: `#DCEEFF`
- **Light Sky Blue**: `#EAF6FF`
- **White**: `#FFFFFF`

### Accent palette

- **Mint Accent**: `#DDF7F2`
- **Lavender Accent**: `#EEF0FF`
- **Soft Cyan**: `#DFF6FF`
- **Soft Coral for warning/highlight**: `#FFE5E0`

### Neutral palette

- **Text Primary**: `#1F2937`
- **Text Secondary**: `#5B6472`
- **Border**: `#D9E6F2`
- **Panel Background**: `#F8FBFF`

## Gradient gợi ý

Có thể dùng các gradient nhẹ:

```css
background: linear-gradient(135deg, #EAF6FF 0%, #FFFFFF 55%, #F4FAFF 100%);
```

hoặc cho hero / header:

```css
background: linear-gradient(135deg, #DCEEFF 0%, #F7FBFF 50%, #EAF6FF 100%);
```

## Font / typography

- Ưu tiên font sans-serif hiện đại:
  - Inter
  - Geist
  - Plus Jakarta Sans

### Gợi ý hierarchy

- Title lớn: bold, rõ ràng
- Subtitle: medium
- Body text: dễ đọc
- Citation text: nhỏ hơn, gọn, nền nhẹ

---

## 8. Bố cục giao diện đề xuất

## Layout tổng thể

```text
+-------------------------------------------------------------------+
| Header                                                            |
| BLHS Legal GraphRAG Assistant   [Provider] [Model]                |
+-------------------------------------------------------------------+
| Main Area                                                         |
|                                                                   |
|  +-------------------------+  +--------------------------------+  |
|  | Left Panel              |  | Right Panel                    |  |
|  | - Query examples        |  | Answer                         |  |
|  | - Focus summary         |  | Citations                      |  |
|  | - Timing                |  | Debug panel (collapsible)      |  |
|  +-------------------------+  +--------------------------------+  |
|                                                                   |
|  Bottom: Chat Input                                               |
+-------------------------------------------------------------------+
```

## Bản tối giản hơn cho MVP

```text
+-----------------------------------------------------------+
| Header                                                    |
+-----------------------------------------------------------+
| Query input                                               |
| [ Trộm cắp có tổ chức thì bị xử lý thế nào? ] [Ask]       |
+-----------------------------------------------------------+
| Answer panel                                              |
| ...                                                       |
+-----------------------------------------------------------+
| Citation panel                                            |
| [1] ...                                                   |
| [2] ...                                                   |
+-----------------------------------------------------------+
| Debug panel (collapse/expand)                             |
+-----------------------------------------------------------+
```

---

## 9. Thành phần giao diện cần có

## 9.1 Header

Hiển thị:

- tên hệ thống: `BLHS Legal GraphRAG Assistant`
- subtitle nhỏ: `Vietnamese Criminal Law QA with grounded citations`
- model selector
- provider selector

## 9.2 Chat Input

- textarea hoặc input lớn
- placeholder:
  - `Nhập câu hỏi pháp luật, ví dụ: Trộm cắp có tổ chức thì bị xử lý thế nào?`
- nút `Ask`
- nút `Clear`
- có trạng thái loading

## 9.3 Answer Panel

- card lớn, nền trắng
- shadow nhẹ
- bo góc mềm
- answer hiển thị đẹp
- citation [1], [2], [4] có thể click được

## 9.4 Citation Panel

Mỗi citation hiển thị dạng card nhỏ:

- citation id
- citation label
- role
- preview text

Ví dụ:

```text
[1] Điểm a khoản 2 Điều 173 Bộ luật Hình sự 2015
Role: qualifying_circumstance
Preview: Điểm a khoản 2 Điều 173. a) Có tổ chức;
```

## 9.5 Debug Panel

Collapse mặc định.

Hiển thị:

- focus_summary
- selected_chunks
- timing
- provider/model
- request_id

## 9.6 Empty state

Khi chưa có câu hỏi:

- icon nhẹ
- câu mô tả:
  - `Nhập câu hỏi pháp luật để bắt đầu tra cứu bằng GraphRAG.`

## 9.7 Loading state

- skeleton UI hoặc spinner đẹp
- text:
  - `Đang truy xuất căn cứ pháp lý và sinh câu trả lời...`

---

## 10. Quy tắc UI quan trọng

1. Giao diện **không rối**
2. Khoảng trắng thoáng
3. Card bo góc mềm
4. Shadow nhẹ, không nặng
5. Màu xanh dương nhạt là chủ đạo
6. Citation phải dễ nhìn và dễ click
7. Debug panel nên ẩn/hiện được
8. Mobile responsive cơ bản
9. Tránh dùng màu quá chói
10. Ưu tiên trải nghiệm đọc answer và evidence

---

## 11. Chức năng tối thiểu cần hoàn thành

### Backend MVP

- [ ] `GET /api/health`
- [ ] `GET /api/models`
- [ ] `POST /api/chat`
- [ ] gọi được `run_online_graphrag_blhs.py`
- [ ] parse `final_response.json`
- [ ] trả JSON chuẩn cho frontend

### Frontend MVP

- [ ] form nhập query
- [ ] chọn provider/model
- [ ] gửi request đến backend
- [ ] hiện loading
- [ ] hiển thị answer
- [ ] hiển thị citations
- [ ] hiển thị debug panel
- [ ] UI đẹp theo tông màu yêu cầu

---

## 12. Response contract frontend nên dùng

TypeScript type gợi ý:

```ts
export type Citation = {
  citation_id: string;
  chunk_id: string;
  role: string;
  citation_label: string;
  source_id?: string;
  article_no?: string;
  clause_no?: string;
  point_no?: string | null;
  text_preview?: string;
  used_in_answer?: boolean;
};

export type FocusSummary = {
  article_no?: string;
  clause_no?: string;
  point_no?: string;
  circumstance?: string;
  circumstance_id?: string;
  circumstance_citation?: string;
  legal_focus_label?: string;
};

export type SelectedChunk = {
  chunk_id: string;
  role: string;
  chunk_type?: string;
  citation_label?: string;
  article_no?: string;
  clause_no?: string;
  point_no?: string | null;
  selection_reason?: string;
  score?: number;
  adjusted_score?: number;
  text_preview?: string;
};

export type ChatResponse = {
  success: boolean;
  query: string;
  answer: string;
  citations: Citation[];
  focus_summary?: FocusSummary;
  selected_chunks?: SelectedChunk[];
  provider: string;
  model: string;
  request_id: string;
  timestamp?: string;
  timing?: Record<string, number>;
  debug?: unknown;
};
```

---

## 13. Prompt dùng cho Copilot / Claude / Cursor

Dùng prompt sau trong VS Code:

```text
Read this entire file: BLHS_BE_FE_BUILD_CONTEXT.md.

You are helping me build the Backend + Frontend phase for my BLHS Legal GraphRAG system.

Current status:
- The online GraphRAG pipeline already works through:
  hybrid retrieval → graph grounding → graph expansion → collect context → organize context → answer generation
- The orchestrator script is:
  scripts/retrieval/run_online_graphrag_blhs.py
- It outputs final_response.json and intermediate JSON artifacts.

Your task:
Build a clean, modern system with:
1. FastAPI backend
2. React or Next.js frontend
3. Beautiful UI using light blue + white + soft accent colors

Requirements:
- Backend must expose:
  - GET /api/health
  - GET /api/models
  - POST /api/chat
- Backend should call the existing orchestrator first (subprocess approach is acceptable for MVP).
- Frontend should contain:
  - Header
  - Chat input
  - Answer panel
  - Citation panel
  - Debug panel
- The UI must look modern, bright, clean, and easy to read.
- Use a light blue modern palette with white background and soft supporting colors.
- Keep the code modular and production-friendly.
- Do not rewrite the existing GraphRAG pipeline unnecessarily.
- Preserve Vietnamese UTF-8 text correctly.

Implementation order:
1. Propose the folder/file structure.
2. Implement backend MVP first.
3. Then implement frontend MVP.
4. Then improve styling and UX.

When generating code:
- Use clear file names
- Use TypeScript for frontend
- Use Tailwind CSS for frontend styling
- Add comments where useful
- Make sure the API contract matches final_response.json
```

---

## 14. Thứ tự triển khai khuyến nghị

### Stage A — Backend MVP

Làm trước:

```text
backend/app/main.py
backend/app/schemas.py
backend/app/services/graphrag_service.py
```

### Stage B — Frontend MVP

Làm tiếp:

```text
frontend/src/app/page.tsx
frontend/src/components/chat/ChatInput.tsx
frontend/src/components/chat/AnswerPanel.tsx
frontend/src/components/chat/CitationPanel.tsx
frontend/src/components/chat/DebugPanel.tsx
frontend/src/services/api.ts
```

### Stage C — Polish UI

Sau khi chạy end-to-end ổn, làm đẹp UI:

- gradient nền nhẹ
- hover effect cho cards
- better loading state
- responsive spacing
- highlight citation clicked
- collapsible debug panel

---

## 15. Success Criteria

Giai đoạn này được coi là hoàn thành khi:

1. User mở frontend
2. User nhập câu hỏi pháp luật
3. Frontend gọi backend `/api/chat`
4. Backend chạy pipeline và trả kết quả
5. Frontend hiển thị:
   - answer
   - citations
   - focus_summary
   - timing
6. UI đẹp, dễ nhìn, đúng tông màu yêu cầu
7. Trải nghiệm đủ tốt để demo

---

## 16. Ghi chú cuối

Đây là giai đoạn chuyển từ **research pipeline** sang **interactive system**.

Ưu tiên hiện tại:
- chạy được end-to-end trên web
- UI rõ ràng, đẹp, sáng
- backend ổn định
- giữ khả năng debug tốt

Không cần quá phức tạp ngay từ đầu.
Hãy làm **MVP đẹp, sạch, chạy được** trước, rồi tối ưu dần.
