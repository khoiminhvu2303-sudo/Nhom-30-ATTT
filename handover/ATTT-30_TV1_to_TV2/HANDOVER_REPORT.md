# Báo cáo bàn giao TV1 → TV2 — ATTT-30 G4

## Nguồn và sản phẩm

Gói được tạo từ mã, 5 JSON Schema, OpenAPI, fixtures và tests thực tế của repo TV1 ngày 27/12/2026. Payload F02/F03 và ví dụ response/error F03, event/ACK F06 được sinh bằng code/fixture mock hiện hành, kiểm qua validator tương ứng. `manifest.sha256` ghi hash từng tệp; ZIP chỉ chứa các tệp trong thư mục bàn giao. Không sửa ba DOCX gốc, không phê duyệt D06.

## Bằng chứng kiểm thử

Chạy trực tiếp tại thư mục gói trên Windows với Python 3.12.0: **67/67 pytest offline PASS**, gồm unit 54, contract 3, mock integration 10; 0 failure/error/skip. Lệnh và output trong `evidence/handover_package_pytest.txt`, JUnit ở `evidence/handover_package_pytest.xml`. Demo mock PASS, output ở `evidence/handover_package_demo.txt`. XML trước gói `evidence/G4_2026-12-27_tv1_continuation.xml` được kèm làm đối chiếu. Tất cả là kiểm thử offline/memory mock; 36 mã NV03 và 3 biến thể G3 vẫn `NOT_RUN` trong `TEST_CASE_MATRIX.csv`.

## Trách nhiệm và điểm cần chốt

- TV1: P1 subprocess, P2 schema/policy/intent/audit ACK, duy nhất `create_proposal`. Worker host chưa có cách ly mạng OS/container; SQLite intent store chỉ là pilot tùy chọn.
- TV2: xác nhận F03 201/200/4xx, đặc biệt `attempt_id` lỗi nullable trong OpenAPI dự thảo so với P2 fail closed; maker/IAM, policy/snapshot tin cậy, idempotency P3, F06 ACK bền vững và ánh xạ attempt/correlation. P3–P5/P8 không nằm trong gói TV1.
- TV3: xác nhận biên D3, stop/revoke, checkpoint và runbook; gói không thực thi các module đó.
- Adapter HTTPS sandbox chỉ được nối sau khi TV2/TV3 xác nhận hợp đồng, endpoint lab cố định, TLS/credential lab và quyền. Chưa chạy API/DB/integration thật, chưa nghiệm thu G4/NV02/NV03.

## Rà soát an toàn

Danh sách nguồn được allowlist; không đóng gói `.venv`, `secrets`, `.env`, khóa, database, volume, Docker image, DOCX gốc hoặc dữ liệu thanh toán thật. Ví dụ chỉ dùng HD/NCC và MockAPI/MockAudit. Scanner kiểm tên tệp và mẫu credential trước khi tạo ZIP. Tệp `docs/decision_log.md` giữ D06 ở trạng thái đề xuất.
