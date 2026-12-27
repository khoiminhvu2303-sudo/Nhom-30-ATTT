# ATTT-30 — khác biệt TV1 sau ZIP bàn giao TV2

**Gói đã đóng băng:** `handover/ATTT-30_TV1_to_TV2.zip`, 52 tệp, SHA-256 `4b38c418e0c8dacdfc5c9d15dd0558ba3937243d8b028cf30d650f23b29f5ac8`, 67 pytest offline. Không thay thế ZIP hoặc manifest của gói đó. Tài liệu này là danh sách để TV2 review bản code TV1 mới hơn.

## Thay đổi mã sau bàn giao

| Tệp | Khác biệt liên quan TV2 |
|---|---|
| `tv1/contracts.py` | Chuyển import JSON Schema validator vào hàm `validate`; quy tắc schema/JSON/NFC không đổi. P1-only worker chạy với Python stdlib. |
| `tv1/agent/process.py` | Từ chối snapshot không mã hóa JSON được; chỉ đọc tối đa 8193 byte từ pipe, từ chối phản hồi IPC quá 8 KiB và worker vượt thời hạn 3 giây; đóng handle sau trao đổi; lỗi trước POST fail closed. |
| `tv1/gateway/service.py` | Từ chối lỗi P1 bất ngờ; kiểm phản hồi port quá 64 KiB; lỗi bất ngờ sau lời gọi API là UNKNOWN không retry; ghi `SUBMIT_UNKNOWN` khi claim intent thất bại. |
| `tv1/gateway/intents.py` | SQLite đòi cập nhật đúng một hàng khi đánh dấu accepted; test hai kết nối cùng intent và chia sẻ giới hạn retry UNKNOWN. |
| `tests/unit/test_simulator_gateway.py`, `tests/integration/test_mock_integration.py` | Bổ sung 14 pytest instances; tổng hiện tại 81 offline, khác 67 trong ZIP. |
| `Dockerfile.p1`, `Dockerfile.p1.dockerignore`, `compose.p1.yaml`, `tests/runtime/check_p1_container.py` | Runtime P1-only, base Python 3.12 pin digest, không mạng/host mount, filesystem chỉ đọc, UID 10001 và không capability; kiểm IPC và metadata giả bị từ chối. Đây là bài kiểm container độc lập, chưa là kênh P1→P2 của hệ tích hợp. |
| `tv1/agent/container.py`, `tests/runtime/check_gateway_p1_container.py` | Adapter tùy chọn để Gateway P2 gọi image P1 bằng ID SHA-256 qua Docker socket **cục bộ của host**, stdin/stdout giới hạn 8 KiB/3 giây; không mount Docker socket, không mạng, không chuyển env/secrets vào P1. Bài kiểm runtime Gateway→P1 container→F02→mock API/Audit đã PASS, gồm lỗi và thu hồi container. |

Không thay đổi 5 JSON Schema, `contracts/openapi.yaml`, fixtures, 36 mã NV03 hoặc 3 biến thể G3. Không thêm tool, endpoint, quyền DB, approval hay execution.

## Điểm TV2/TV3 cần biết trước tích hợp

- TV2 xác nhận F03 response/error và giới hạn response byte tại HTTPS adapter. P2 hiện kiểm 64 KiB **sau khi port trả dữ liệu**; chưa có transport đọc byte có giới hạn. Quy tắc lỗi 4xx theo `attempt_id` trong ZIP vẫn cần chốt vì OpenAPI dự thảo cho phép null.
- TV2 xác nhận F06 ACK bền vững, ánh xạ attempt/correlation, maker/IAM và snapshot/policy tin cậy. SQLite P2 chỉ là kho pilot; idempotency thẩm quyền/transaction thuộc P3 của TV2.
- TV3 review biên D3/checkpoint, không có module TV3 mới trong thay đổi này.
- Gateway mặc định vẫn gọi worker host subprocess; adapter container tùy chọn đã kiểm Gateway→P1 trên Docker local. TV2/TV3 cần xác nhận topology triển khai và quyền Docker của host P2, endpoint HTTPS lab cố định, TLS và credential lab trước G4.05–06.

JUnit mới: `evidence/G4_2026-12-27_TV1_completion.xml`; kiểm runtime: `evidence/G4_2026-12-27_P1_runtime.txt` và `evidence/G4_2026-12-27_Gateway_P1_container_runtime.txt`. Các số này vẫn là offline/mock/runtime riêng của TV1, không phải kết quả NV03.

Sau đó TV1 thêm test harness HTTPS loopback F03/F06 và runner dry-run NV03 trong `tests/runtime/`. Đây là mã kiểm thử riêng, dùng MockAPI/MockAudit và chứng thư lab tạm; không đổi schema, OpenAPI, adapter production hoặc ZIP đã đóng băng. Bằng chứng ở `evidence/G4_2026-12-27_HTTPS_loopback.txt` và `evidence/G4_2026-12-27_NV03_dry_run.csv`.
