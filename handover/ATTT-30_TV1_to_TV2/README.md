# ATTT-30 — TV1 → TV2, gói bàn giao G4 offline

Gói này xuất trực tiếp từ mã TV1 hiện tại. Chỉ có tool `create_proposal`, dữ liệu hóa đơn giả lập và test offline. Không có token, API thật, PostgreSQL runtime hay chức năng duyệt/thực thi. D06 vẫn là đề xuất.

## Thành phần TV2 nhận

- `examples/f02_envelope.json`: envelope P1 → P2; `examples/f03_body.json`: body 5 trường P2 → P3. Hai tệp được sinh bằng parser/snapshot fixture của repo và kiểm schema.
- `contracts/`: 5 JSON Schema và OpenAPI 3.1 dự thảo 5 path. F03 chỉ dùng `POST /sandbox/proposals` ở TV1; F06 dùng `POST /sandbox/audit/ingest` qua telemetry adapter, không là tool P1.
- `examples/f03_response_201.json`, `f03_error_403.json`, `f06_event.json`, `f06_ack.json`: ví dụ sinh từ mock, không phải phản hồi TV2/P8 thật.
- `tv1/`, `fixtures/`, `tests/`: mã P1/P2 và bộ kiểm thử liên quan; `TEST_CASE_MATRIX.csv` phân biệt 67 pytest offline với 36 mã NV03 và 3 biến thể chưa chạy.
- `HANDOVER_REPORT.md`, `docs/TV1_Integration_Interface_Review.md`, `evidence/` và `manifest.sha256`: phạm vi, điểm cần xác nhận và bằng chứng.

## Chạy độc lập trên Windows PowerShell

Giải nén ZIP; mở PowerShell tại thư mục `ATTT-30_TV1_to_TV2` được giải nén. Dùng Python 3.12. Dependency trực tiếp được pin trong `requirements-dev.txt`; một máy sạch cần cài gói từ nguồn được nhóm cho phép, gói này không kèm wheelhouse.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\tv2_local_pytest.xml
.\.venv\Scripts\python.exe -m tv1.demo
```

Nếu Python launcher không tìm thấy 3.12, dùng đường dẫn tuyệt đối của Python 3.12 để tạo venv; không đổi kỳ vọng test. Test không cần Docker, PostgreSQL hoặc mạng trong runtime. `tests/conftest.py` chặn socket trong tiến trình pytest; worker P1 là subprocess host, chưa chứng minh cách ly mạng ở mức OS/container.

`manifest.sha256` chứa SHA-256 của từng tệp trong gói, trừ chính manifest. Trong PowerShell có thể kiểm một tệp bằng `Get-FileHash -Algorithm SHA256 -LiteralPath <path>` rồi so với dòng tương ứng. Không đưa `.venv` hoặc secret vào ZIP.

## Quy ước tích hợp cần TV2/TV3 xác nhận

F03: body đúng 5 trường; `Idempotency-Key` giữ nguyên theo intent, `X-Attempt-ID` mới cho mỗi POST, đều UUIDv4; token opaque lab ở adapter P2, không nằm trong body/P1. 201 mới `PENDING_APPROVAL`, 200 replay. P2 pilot đòi `attempt_id` đúng ở phản hồi 4xx, trong khi OpenAPI dự thảo cho phép null: TV2 cần chốt điểm này.

F06: P2 cần ACK `event_id`/`correlation_id` hợp lệ trước F03; P8 TV2 phải xác nhận ý nghĩa bền vững và ánh xạ attempt/correlation. TV3 giữ D3 và checkpoint riêng. Chỉ cắm HTTPS sau khi hợp đồng, endpoint lab cố định, TLS và quyền đã được xác nhận. Không coi 67 pytest hoặc ví dụ mock là 36 ca hệ thống đã đạt.
