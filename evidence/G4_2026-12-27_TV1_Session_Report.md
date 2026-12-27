# ATTT-30 — báo cáo phiên triển khai G4 TV1, 27/12/2026

## Phạm vi và nguồn

Chỉ triển khai P1 Simulator/P2 Tool Call Gateway trong repo ATTT-30 bằng dữ liệu lab. Đã đọc README, kế hoạch G4, ba DOCX G1 V1.1/G2 NV01 V1.0/G3 NV02 V1.0, contracts, fixtures, tests, decision log và hồ sơ PostgreSQL 18 đã đồng bộ. SHA-256 của cả ba DOCX khớp `evidence/pilot_manifest.json`; không sửa DOCX. D06 vẫn là đề xuất, không coi PostgreSQL 18 đã được nhóm phê duyệt.

## Công việc và sản phẩm

- G4.01: Venv hiện có là Python 3.12.0; `pip check` đạt. Baseline trước sửa: 49/49 pytest offline đạt; demo mock đạt. `git` không có trên PATH của PowerShell và thư mục không có `.git`, nên không có `git status`/diff để báo cáo; đã đọc lại từng tệp mã sửa.
- G4.02: Đối chiếu hợp đồng/fixture với G1–G3. Giữ 5 path OpenAPI dự thảo, 8 hóa đơn, 36 mã chính thức `NOT_RUN`, 3 biến thể riêng. Chưa có xác nhận hợp đồng của TV2/TV3.
- G4.03: `tv1/agent/simulator.py` từ chối snapshot sai cấu trúc hoặc có trường ngoài tập đã lọc. `tv1/gateway/policy.py` kiểm kiểu, định dạng, bản ghi trùng và chỉ chép 5 trường hóa đơn vào snapshot; policy chỉ được thu hẹp allowlist cố định NCC001/NCC002. `tv1/gateway/service.py` từ chối context maker sai kiểu trước khi dùng. Chưa tách P1 sang tiến trình/container riêng.
- G4.04: Thêm `tv1/gateway/intents.py`: `MemoryIntentStore` giữ tương thích demo/mock; `SqliteIntentStore` là lựa chọn cục bộ của adapter TV1 cho pilot offline, giữ key/fingerprint/số lần POST qua restart. Gateway ghi nhận lần gửi trước POST, chỉ cho tối đa hai lần gửi chưa rõ kết quả với cùng intent, key và payload. Không cấp key mới cho payload khác. Đây chưa phải kho của hệ thống tích hợp hoặc bằng chứng idempotency phía P3; cần TV2/TV3 review. Quyết định được ghi ở `docs/decision_log.md` mục G4-10.
- Thêm 11 pytest instances vào `tests/unit/test_simulator_gateway.py` và `tests/integration/test_mock_integration.py`: 7 trường hợp context/snapshot sai, một ca policy mở rộng allowlist và 3 trường hợp SQLite replay/conflict/UNKNOWN qua restart.

## Bằng chứng chạy thật

| Lệnh/kiểm tra | Kết quả | Giới hạn |
|---|---|---|
| `.\.venv\Scripts\python.exe --version` | Python 3.12.0 | Máy TV1 hiện tại |
| `.\.venv\Scripts\python.exe -m pip check` | Exit 0, không có dependency hỏng | Không cài/nâng cấp gói |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` trước sửa | 49 passed, exit 0 | Offline unit/contract/mock |
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\G4_2026-12-27_tv1_hardening.xml` | 60 passed, exit 0, 0.35 s | JUnit XML trong repo; không phải 36 ca hệ thống |
| `.\.venv\Scripts\python.exe -m tv1.demo` | Exit 0, `MOCK ONLY`; một proposal, bốn audit events mock | Không có payment execution |
| `docker info --format '{{json .ServerVersion}}'` | Exit 0, server Docker `29.4.2` | Docker API nay truy cập được |
| `docker image inspect postgres:18 ...` | Image ID `sha256:6ffe8a1f493d046f17c6ba72238347d9b9c63bf90d1dd385ecee394942eaf8bc`; RepoDigest `postgres@sha256:6ffe8a1f493d046f17c6ba72238347d9b9c63bf90d1dd385ecee394942eaf8bc` | Chưa xác minh server minor bằng SQL; chưa pin digest vào Compose |
| `docker compose -f compose.db.yaml config --quiet` | Exit 0 | Chỉ cú pháp; chưa chạy DB |
| `Get-Acl secrets` | Có quyền kế thừa `BUILTIN\Users` ReadAndExecute và `Authenticated Users` Modify | Không tạo secret hoặc khởi động DB |

Không có container, network hoặc volume mang tên ATTT-30 trong lần liệt kê; cổng 5433 không xuất hiện trong kết quả `netstat` ở thời điểm kiểm tra. Không truy cập hoặc thay đổi các container/volume của dự án khác. Không chạy `db_smoke.py` vì ACL secrets chưa đạt gate.

Đã kiểm tra `Dockerfile`, `compose.yaml` và image cục bộ: Compose pilot có `network_mode: none`, nhưng image nền `python:3.12-slim` chưa có tại máy. Không pull/build image hoặc tạo container trong phiên này; kiểm thử no-network riêng cho P1 chưa chạy.

## Tiến độ so với kế hoạch G4 gốc

| Mốc | Trạng thái sau phiên này |
|---|---|
| G4.01 | Tái kiểm pytest/demo/Python/dependency đạt; Git chưa khả dụng trong repo |
| G4.02 | Đã review cục bộ; chờ TV2/TV3 chốt hợp đồng và phê duyệt hồ sơ |
| G4.03 | Đã harden parser/snapshot; tách tiến trình và xác minh no-network còn thiếu |
| G4.04 | Đã thêm kho intent pilot tùy chọn và test restart; IAM/policy snapshot tin cậy, adapter runtime và kiểm tích hợp còn thiếu |
| G4.05 | Chưa chạy: thiếu hợp đồng/địa chỉ lab cố định và credential lab được xác nhận |
| G4.06 | Chưa chạy: chưa có API/audit/approval/control thật của TV2/TV3 |
| G4.07 | Giữ Test Plan 36 mã `NOT_RUN`; chưa có lượt thử hệ thống chính thức |
| G4-ENV | Docker API và image digest đã xác minh; ACL secrets chặn khởi chạy PostgreSQL 18; server version/role/persistence chưa thử |

## Khác biệt G3 và việc cần tiếp tục

P1/P2 vẫn cùng tiến trình; fixture context chưa phải IAM đã xác thực; kho SQLite chỉ là lựa chọn pilot TV1, mock API/Audit không độc lập; transport HTTPS, TLS, response byte cap và timeout thực chưa có. G3/D06 ghi PostgreSQL 17, còn PostgreSQL 18 là đề xuất G4 chưa phê duyệt. TV2/TV3 cần xác nhận hợp đồng F03/F06, địa chỉ sandbox cố định, quyền và dữ liệu policy/snapshot tin cậy. Sau khi ACL secrets đạt, mới chạy DB stack ATTT-30 riêng, truy vấn minor server, kiểm role và persistence. Không đánh dấu nghiệm thu G4/NV02/NV03 từ bằng chứng mock.
