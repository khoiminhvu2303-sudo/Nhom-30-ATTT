# ATTT-30 — Kết quả phần triển khai độc lập TV1, G4.03–G4.04

Ngày 27/12/2026. Phạm vi: P1/P2 với dữ liệu lab, API/Audit mock; không thực hiện nghiệp vụ thanh toán. Kế thừa baseline 78/78, không sửa ba DOCX gốc, schema/OpenAPI hay ZIP bàn giao TV2.

## Công việc và bằng chứng

Đã thêm `ContainerSimulator` để Gateway host gọi P1 container qua stdin/stdout. Adapter chỉ nhận image ID SHA-256 do host tin cậy cung cấp, buộc Docker endpoint là socket cục bộ, dùng `--pull=never`, `--network=none`, filesystem chỉ đọc, UID 10001, không capability, no-new-privileges, giới hạn bộ nhớ/PID; không mount host hoặc Docker socket, không chuyển biến môi trường host vào P1. Giữ giới hạn IPC 8192 byte và 3 giây từ adapter P1 hiện có. Container ngắn hạn `--rm`; lỗi/timeout dọn theo tên ngẫu nhiên của chính yêu cầu. Gateway mặc định vẫn dùng subprocess host cho pilot offline; sử dụng container là lựa chọn tường minh của host.

Thời hạn 3 giây áp cho trao đổi worker; bước xác minh Docker socket cục bộ và dọn container có timeout riêng. Quyền Docker của host P2 cần được nhóm xác nhận trước khi dùng ngoài pilot local.

Đường gọi **Gateway → P1 container thực → envelope F02 → policy/audit/API mock** đã PASS. Bài runtime còn kiểm dữ liệu không hợp lệ, image thiếu và timeout đều dừng trước POST; không còn container P1 dư sau bốn lần gọi. Đây là bằng chứng tích hợp P1/P2 tại máy TV1, khác với bài kiểm P1 container độc lập cũ; chưa có API TV2/TV3, IAM hay HTTPS. Chi tiết ở `G4_2026-12-27_Gateway_P1_container_runtime.txt`; bằng chứng cách ly image cũ ở `G4_2026-12-27_P1_runtime.txt`.

**Hồi quy cuối:** 81/81 pytest PASS trên Python 3.12.0, gồm 65 unit, 3 contract, 13 mock integration; 0 fail/error/skip. Demo mock PASS, một proposal `PENDING_APPROVAL`, bốn event mock, không thực thi. Lệnh, kết quả ở `G4_2026-12-27_TV1_completion.txt`; JUnit ở `G4_2026-12-27_TV1_completion.xml`. Git không có trong PATH của phiên PowerShell, nên không có `git status`/diff/commit để báo cáo.

**Tệp mã sửa/thêm phiên này:** `tv1/agent/process.py`, `tv1/agent/container.py`, `tests/unit/test_simulator_gateway.py`, `tests/runtime/check_gateway_p1_container.py`. **Tài liệu/bằng chứng:** `README.md`, `docs/decision_log.md` (G4-15), `docs/TV1_TV2_Post_Handover_Delta.md` và bốn tệp evidence mới. ZIP 52 tệp giữ SHA-256 `4b38c418e0c8dacdfc5c9d15dd0558ba3937243d8b028cf30d650f23b29f5ac8`.

## Đối chiếu G4.03

| Tiêu chí kế hoạch | Trạng thái | Căn cứ/giới hạn |
|---|---|---|
| Prompt mẫu ≤1000 ký tự, snapshot chỉ trường hóa đơn đã lọc; không lấy maker từ prompt | PASS | Parser, policy và test unit; container nhận IPC chỉ `prompt`/`snapshot` |
| Chỉ envelope F02 `create_proposal`, schema đóng; P2 kiểm lại đầu ra | PASS | Unit, contract và Gateway→container runtime |
| P1 không token, DB, mạng, quyền đặc biệt hoặc host mount | PASS | Image tối thiểu, runtime P1 độc lập và cờ runtime tích hợp; không truyền env host |
| Giới hạn IPC 8 KiB/3 giây, lỗi fail closed và thu hồi container | PASS | Unit và bài Gateway→container gồm image thiếu/timeout, kiểm container dư |
| Triển khai cùng topology, quyền Docker host và biên IAM/snapshot của nhóm | BLOCKED_EXTERNAL | Cần TV2/TV3 thống nhất topology và nguồn ngữ cảnh tin cậy trước hệ tích hợp |

## Đối chiếu G4.04

| Tiêu chí kế hoạch | Trạng thái | Căn cứ/giới hạn |
|---|---|---|
| Strict JSON, Unicode NFC, schema đóng, tool registry chỉ `create_proposal` | PASS | Unit/contract offline; không đổi F02/F03/F06 |
| Policy, allowlist, hạn mức 5 triệu, hóa đơn và snapshot | PASS | Kiểm với fixture/policy lab; policy không được mở rộng allowlist |
| Maker context và snapshot thẩm quyền từ IAM/TV2 | BLOCKED_EXTERNAL | Hiện dùng fixture context; không suy ra IAM thật từ mock |
| ACK trước POST, fail closed khi ACK/snapshot/policy lỗi | PASS | Unit/mock; F06 ACK bền vững và mapping attempt/correlation thực cần TV2 xác nhận |
| Kho intent/key bền vững, đồng thời và retry giữ key qua restart | PASS | SQLite pilot và test hai kết nối/restart; idempotency/transaction thẩm quyền P3 thuộc TV2 |
| Timeout, phản hồi lỗi 4xx theo attempt, phản hồi lớn/sai và `SUBMIT_UNKNOWN` | PASS | Unit/mock; F03 thực và giới hạn byte ở transport HTTPS còn chờ TV2 |
| F03/F06 thực, IAM và snapshot từ TV2/TV3 | BLOCKED_EXTERNAL | Chưa có xác nhận hợp đồng và cổng sandbox chính thức |

Không có tiêu chí TV1 độc lập bị FAIL trong các bài đã chạy. HTTPS/TV2/TV3, PostgreSQL server smoke, 36 ca NV03 và ba biến thể G3 là **NOT_RUN**; không lấy PASS offline/mock/runtime để suy ra nghiệm thu hệ thống.

## Kết luận và điều kiện chuyển G4.05

Phần mã và kiểm thử **TV1 có thể hoàn thành độc lập** cho G4.03/G4.04 đã hoàn thành; dừng mở rộng chức năng. Để chuyển G4.05 cần TV2/TV3 xác nhận F03 response/error, F06 ACK và attempt/correlation, maker/IAM, snapshot/policy tin cậy, idempotency P3, topology/quyền Docker host P2; đồng thời cấp endpoint HTTPS sandbox cố định, TLS và credential lab phù hợp. TV3 còn review D3/checkpoint. PostgreSQL 18 chưa chạy server smoke vì ACL `secrets/` chưa đạt gate; không sửa ACL hoặc tạo secret. D06 vẫn là đề xuất. Không nghiệm thu G4/NV03.
