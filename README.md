# Vietnam Legal GraphRAG

Ứng dụng tra cứu **Bộ luật Hình sự theo bản hợp nhất 135/VBHN-VPQH năm 2025**. Nhánh `main` chạy hệ thống V2 với giao diện tiếng Việt, sách luật tương tác, sơ đồ dẫn chiếu và câu trả lời có thể đối chiếu từng đoạn với trang PDF gốc.

[Hướng dẫn cài từ đầu](docs/huong-dan.html) · [Kiến trúc V2](v2/README.md) · [Giao diện](frontend/README.md) · [Đánh giá chính thức](evaluation/README.md) · [Nghiên cứu V2 đóng băng](docs/research-v2.html)

Tải các tệp HTML bằng **Download raw file** trên GitHub rồi mở bằng trình duyệt. Báo cáo nghiên cứu V2 đóng băng mô tả mốc `be7ea81`. Hướng dẫn cài đặt dùng nhánh `main`.

## Đánh giá chính thức

[Báo cáo đầy đủ](evaluation/REPORT.md) · [Báo cáo HTML tương tác](evaluation/report.html) · [Dữ liệu và kết quả gốc](evaluation/runs/dec14/) · [Hướng dẫn tái lập và so sánh phiên bản mới](evaluation/README.md)

Mốc [evaluation-v1.0](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/evaluation-v1.0/evaluation) cố định [bộ 260 câu hỏi](evaluation/bench/v1.json) và [quy trình đánh giá](evaluation/PROTOCOL.md). Thí nghiệm so sánh V1 (`04c48f0`) với V2.1 Legal Atlas (`f8e7bca`). Mỗi phiên bản mới lưu kết quả vào thư mục riêng để so sánh theo từng câu hỏi.

| Phép đo | V1 | V2.1 |
|---|---:|---:|
| Tìm thấy điều luật được gắn nhãn trong ngữ cảnh cuối cùng của 156 câu hỏi tư vấn | 94/156 | 116/156 |
| Đủ các đoạn luật cần thiết trên 24 câu hỏi về dẫn chiếu và đối chứng | 1/24 | 17/24 |
| Đạt cả bốn tiêu chí về nội dung, độ đầy đủ, căn cứ và tính hữu ích | 0/14 | 7/14 |

Trong 37 câu tư vấn mà V2.1 tìm đúng còn V1 bỏ sót, 29 câu đã có điều luật cần tìm trong bốn kết quả đầu của V1. V2.1 cũng mất 15 câu V1 tìm được. Trên 12 câu cần liên kết ngầm, ưu tiên dẫn chiếu trực tiếp ở cùng mức trần 1.024 token giúp tăng số câu đủ căn cứ từ 6 lên 10. Trong ứng dụng, chế độ tự động chỉ tăng từ 5 lên 6.

Kết quả còn phụ thuộc vào phiên bản văn bản, cách chia đoạn, chọn ngữ cảnh và kiểm tra đầu ra. Sáu trong bảy câu trả lời đạt của V2.1 là trích đoạn. Đây là đánh giá trên tập phát triển với một bên chấm, chưa có thẩm định pháp lý độc lập.

Kiểm tra lại kết quả đã lưu bằng Python 3.10. Hai lệnh này chạy ngoại tuyến, không cần mô hình hay Neo4j.

```powershell
python -B -m unittest evaluation.test_score -v
python -B -m evaluation.verify evaluation/runs/dec14
```

## Chạy lần đầu trên Windows x64

Cài Git, CPython 3.10 x64, Node.js 22 và npm. Môi trường đã kiểm tra dùng Python 3.10.20, Node.js 22.23.1 và npm 10.9.8. Nếu chưa có đúng Python, xem cách tạo môi trường bằng uv trong [hướng dẫn](docs/huong-dan.html). Dùng PowerShell và đường dẫn ngắn để tránh giới hạn độ dài tên tệp.

```powershell
git clone --branch main https://github.com/hadd24667/Vietnam-Legal-GraphRAG.git "$HOME\blhs"
Set-Location "$HOME\blhs"
git rev-parse HEAD
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r v2/requirements-win-py310.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m v2 --prepare
```

Chạy từng lệnh và xử lý lỗi trước khi tiếp tục. Tệp khoá dành riêng cho Windows x64 và CPython 3.10. Các phiên bản thư viện trực tiếp nằm ở [research/requirements.txt](research/requirements.txt).

- Git chứa dữ liệu đối chứng V1, bản kê nguồn V2 và [dữ liệu sách luật](frontend/src/components/chat/readings.json). Không cần chạy crawler.
- `--prepare` tải hai [PDF chính thức](research/sources.py), kiểm tra SHA-256, biên soạn kho V2 rồi tải BGE-M3 theo phiên bản đã cố định và tạo hoặc kiểm tra chỉ mục trên CPU. Lần đầu cần Internet, thời gian xử lý và vài GB đĩa trống. Kho V2 và ma trận nằm trong `data/runtime/research/`. Mô hình dùng bộ nhớ đệm Hugging Face.
- Luật 86/2025/QH15 được dùng để đối chiếu sửa đổi. Ứng dụng chỉ phục vụ một bản hợp nhất. Không cần Docker, Neo4j hay khoá dịch vụ AI để tra cứu tại máy.

Dựng giao diện sau khi chuẩn bị xong dữ liệu, từ thư mục gốc vừa tạo.

```powershell
Push-Location frontend
npm.cmd ci
npm.cmd run build:v2
Pop-Location
.\.venv\Scripts\python.exe -m v2
```

Giữ cửa sổ chạy máy chủ. Mở [ứng dụng](http://127.0.0.1:8102) hoặc [kiểm tra API](http://127.0.0.1:8102/api/health). Cấu hình mặc định trả về `status=ok`, `edition=vbhn-135-2025` và `channel=weighted`. FastAPI phục vụ cả giao diện tĩnh lẫn API cùng cổng. Dừng bằng Ctrl+C. Lần sau chỉ cần chạy hai dòng dưới.

```powershell
Set-Location "$HOME\blhs"
.\.venv\Scripts\python.exe -m v2
```

Nếu cổng bận, thêm `--api-port 8114` và đổi cổng trên trình duyệt. Khi thay đổi giao diện, dựng lại bằng `npm.cmd run build:v2` trong `frontend` rồi khởi động lại máy chủ.

## Tra cứu và đối chiếu

| Thao tác | Kết quả |
|---|---|
| Tìm “trộm cắp tài sản” trong Mục lục | Chọn Điều 173, mở trang sách để đọc và đi tới PDF gốc. |
| Nhập “Trích điểm đ khoản 2 Điều 174” | Đọc nguyên văn cùng câu dẫn của khoản, không gọi mô hình sinh. |
| Hỏi “Giải thích Điều 59 và các khoản được dẫn chiếu” | Đối chiếu với khoản 1 và khoản 2 Điều 54. Bấm số trích dẫn để xem căn cứ và liên kết PDF. |
| Hỏi “So sánh Điều 22 và Điều 23” với mô hình sinh | Xem các điểm khác biệt, có thể kèm bảng đối chiếu. Mỗi ý có nguồn riêng. |

Bấm logo để về trang đầu. **Lịch sử** mở lại cuộc tra cứu. Bản đồ sách hiển thị 34 dẫn chiếu đã nhận diện từ 20 vị trí, có thể minh hoạ hai bước. Nhánh truy xuất trực tuyến chỉ mở rộng một bước. Sơ đồ sách không cho biết hệ thống đã dùng liên kết nào cho một câu hỏi.

## Cấu hình câu trả lời

Chọn **Tra cứu tại máy** để chỉ nhận trích đoạn. Để tạo giải thích, cấu hình 9Router, Groq hoặc Ollama theo [hướng dẫn vận hành](v2/README.md#operating-the-workspace). Với 9Router, dùng tệp `.env` ở gốc dự án theo [.env.example](.env.example), nhập đúng endpoint và mã mô hình của bạn. Khởi động lại V2, xem [danh sách mô hình](http://127.0.0.1:8102/api/models) rồi chọn nhà cung cấp trong cài đặt.

Câu hỏi mở dùng BM25 và BGE-M3. Chế độ **Tự động** ưu tiên dẫn chiếu trực tiếp khi người dùng yêu cầu hoặc khi cần giải thích hay so sánh và có liên kết phù hợp. Có thể chọn **Chỉ tìm theo câu hỏi** hoặc **Theo dẫn chiếu** để kiểm tra tác động của việc mở rộng.

Mô hình trả về từng nhận định có nguồn. Máy chủ kiểm tra phạm vi trích dẫn, câu dẫn của điểm, số liệu, vị trí điều khoản và độ bao phủ trước khi trình bày. Nếu mô hình không đủ căn cứ, ứng dụng báo thiếu dữ liệu. Khi lỗi dịch vụ hoặc không xác minh được đầu ra, ứng dụng hiển thị đoạn luật để đối chiếu.

**Giới hạn.** Kiểm tra trích dẫn không bảo đảm diễn giải đúng pháp luật. Hãy đọc nguồn trước khi sử dụng. Ứng dụng không xác định hiệu lực tại một thời điểm hoặc trách nhiệm cá nhân. Chỉ chạy trên máy cá nhân. Lịch sử lưu cục bộ, không mã hoá. Nhà cung cấp AI có thể nhận câu hỏi và các đoạn luật đã chọn.

## Kiểm thử và tái lập

Sau khi chuẩn bị dữ liệu, chạy từ gốc dự án.

```powershell
.\.venv\Scripts\python.exe -B -m unittest v2.test_app -v
```

Xem [kiểm thử Chrome](frontend/README.md), [quy trình nghiên cứu](research/README.md) và [hồ sơ mốc V2](v2/MILESTONE.md). Các kết quả công bố dùng tập phát triển và ngân sách bằng chứng riêng. Không dùng chúng làm chỉ số độ chính xác của bản ứng dụng hiện tại.

| Mốc so sánh | Git tag | Commit |
|---|---|---|
| V1 với giao diện, backend và dữ liệu đối chứng ban đầu | [v1-baseline](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/v1-baseline) | `04c48f0` |
| V2 đóng băng trước khi đổi giao diện và cách sinh câu trả lời | [v2-research-frozen](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/tree/v2-research-frozen) | `be7ea81` |

Để so sánh, lấy từng tag bằng `git clone --branch <tag> --single-branch <URL-kho> <thư-mục-riêng>`. Dùng mã, môi trường và hướng dẫn ở đúng mốc. Với V2 đóng băng, bỏ qua bước clone trong README cũ nếu đã clone từ tag. Với V1, dùng [README gốc](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/blob/04c48f055037ed3b5c3c93f8ba0fc94c4c183f19/README.md). Các hướng dẫn trong `backend/`, `md/`, các tệp Docker và tài liệu triển khai cũ ở gốc mô tả V1.
