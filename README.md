# BLHS Legal GraphRAG V2

Ứng dụng tra cứu Bộ luật Hình sự theo **bản hợp nhất 135/VBHN-VPQH năm 2025**. Mỗi trích dẫn dẫn đến đoạn văn và trang PDF của bản đã chọn. Ứng dụng không xác định văn bản áp dụng cho một vụ việc hay một ngày cụ thể.

[Kiến trúc và cấu hình](v2/README.md) · [Mốc tái lập thí nghiệm](v2/MILESTONE.md) · [Kết quả nghiên cứu](research/README.md) · [Kiểm tra nguồn](research/CORPUS.md)

## Cài đặt lần đầu trên Windows x64

Dùng Git, Python 3.10.20 và Node.js 22.23.1 với npm 10.9.8. Chọn đường dẫn ngắn hoặc bật hỗ trợ đường dẫn dài trên Windows. Nếu đã có mã nguồn, bắt đầu từ bước tạo môi trường trong thư mục gốc của nhánh V2. Các lệnh dưới đây dùng PowerShell.

```powershell
git clone --branch codex/evidence-first-v2 https://github.com/hadd24667/Vietnam-Legal-GraphRAG.git
Set-Location Vietnam-Legal-GraphRAG
git rev-parse HEAD
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r v2/requirements-win-py310.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m v2 --prepare
Push-Location frontend
npm.cmd ci
npm.cmd run build:v2
Pop-Location
.\.venv\Scripts\python.exe -m v2
```

Lần chuẩn bị đầu tiên cần mạng, vài GB dung lượng và thời gian lập chỉ mục trên CPU. Chương trình tải hai PDF chính thức, kiểm tra mã băm và lấy BGE-M3 ở phiên bản đã cố định. Không cần Docker hoặc Neo4j để chạy V2. Nếu dùng nền tảng khác, xem [các phiên bản phụ thuộc trực tiếp](research/requirements.txt). Tệp khóa ở trên chỉ dành cho Windows x64 và CPython 3.10.

## Tra cứu

Mở [giao diện](http://127.0.0.1:8102) hoặc [kiểm tra API](http://127.0.0.1:8102/api/health). Trong **Cài đặt**, chọn **Tra cứu tại máy** để đọc trích đoạn mà không gửi câu hỏi cho nhà cung cấp. Có thể thử “Trích điểm đ khoản 2 Điều 174”. Cấu hình nhà cung cấp ở máy cá nhân nếu cần sinh câu trả lời. Lịch sử được lưu cục bộ, không mã hóa. Chỉ chạy dịch vụ trên máy cá nhân.

Các lần sau chỉ cần chạy `.\.venv\Scripts\python.exe -m v2`. Khi sửa giao diện, chạy lại `npm.cmd run build:v2` trong `frontend` và khởi động lại dịch vụ.

## Vai trò của đồ thị

V2 ưu tiên tra cứu trực tiếp theo điều, khoản, điểm và kết hợp BM25 với BGE-M3 cho câu hỏi mở. Chế độ **Tự động** chỉ ưu tiên liên kết khi câu hỏi yêu cầu theo dẫn chiếu. Có thể so sánh **Chỉ tìm theo câu hỏi** với **Theo dẫn chiếu** trên cùng một tập ứng viên.

Trong [thí nghiệm với ngân sách 512 token](research/TRANSFER_RESULTS.md), ưu tiên dẫn chiếu tăng số câu có đủ căn cứ từ 18/24 lên 20/24. Cả hai trường hợp cải thiện đều đã có căn cứ trong 20 ứng viên đầu. Trên bộ câu hỏi bên ngoài, cả hai cách đều tìm đúng số điều ở 128/156 câu. Đây là kết quả trên dữ liệu phát triển với cấu hình nghiên cứu. V2 dùng ngân sách khác và chưa được thẩm định độc lập về độ chính xác pháp lý.

## Hệ thống đối chứng

Dùng [hướng dẫn gốc tại 04c48f0](https://github.com/hadd24667/Vietnam-Legal-GraphRAG/blob/04c48f055037ed3b5c3c93f8ba0fc94c4c183f19/README.md) cho giao diện và dịch vụ cũ. Các tệp Docker, tài liệu trong `md/` và hướng dẫn trong `backend/` mô tả hệ thống cũ. Không dùng mật khẩu mẫu Neo4j cho dịch vụ thật. Để tái lập kết quả đối chứng từ nhánh V2, xem [quy trình chạy lại](research/README.md#reproduce-the-baseline).
