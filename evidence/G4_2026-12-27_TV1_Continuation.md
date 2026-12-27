# ATTT-30 — bằng chứng phiên tiếp tục G4 TV1, 27/12/2026

## Công việc thực hiện

- Tách đường gọi P1 mặc định khỏi tiến trình Gateway: `tv1/agent/worker.py` nhận đúng `prompt` và `snapshot` qua stdin JSON giới hạn 8 KiB; `tv1/agent/process.py` chạy worker bằng lệnh cố định, bỏ biến môi trường lab và giới hạn thời gian 3 giây. Gateway vẫn kiểm envelope/policy độc lập sau worker. Không cấp token/DB hoặc tool khác cho P1.
- P2 kiểm cấu trúc phản hồi lỗi 4xx, mã lỗi và `attempt_id` của lần POST; phản hồi sai trả `UNKNOWN`, ghi `SUBMIT_UNKNOWN`, không retry 4xx. Nếu API đã trả 201 nhưng kho intent không đánh dấu được kết quả, P2 cũng trả `UNKNOWN` và ghi sự kiện đối soát. Hợp đồng lỗi cần TV2 xác nhận vì OpenAPI dự thảo vẫn cho phép `attempt_id=null`.
- Thêm 7 pytest instances cho biên subprocess, timeout/input sai/metadata IPC, phản hồi 4xx sai và lỗi kho intent sau POST. Cập nhật README, `docs/decision_log.md` (G4-11/G4-12) và bản đối chiếu giao diện `docs/TV1_Integration_Interface_Review.md`.

## Kiểm thử và môi trường

| Kiểm tra | Kết quả thật | Phạm vi |
|---|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\G4_2026-12-27_tv1_continuation.xml` | **67 passed**, 7.85 s, exit 0 | Python 3.12, unit/contract/mock offline; 60 ca từ phiên trước + 7 ca mới |
| `.\.venv\Scripts\python.exe -m tv1.demo` | Exit 0; proposal mới 201, replay 200, giới hạn/allowlist bị chặn, `MOCK ONLY` | Không có thanh toán hoặc API TV2 thật |
| `docker image ls` | Chỉ thấy image PostgreSQL 18/17, SQL Server và pgAdmin; không có `python:3.12-slim` | Không pull/build image hoặc tạo container P1 |

## Tiến độ và blocker

G4.03 tiến thêm ở biên tiến trình; worker host Windows chưa được cô lập mạng hoặc filesystem ở mức OS. `compose.yaml` có `network_mode: none`, nhưng image nền Python chưa có và container P1 riêng chưa chạy. G4.04 tiến thêm ở kiểm response 4xx; SQLite intent store vẫn là lựa chọn pilot, demo mặc định in-memory. G4.02 có bản đối chiếu giao diện, chưa chốt với TV2/TV3. G4.05–07 chưa chạy vì thiếu hợp đồng/địa chỉ HTTPS sandbox cố định, IAM/audit/approval/control thật và dữ liệu DB đủ gate.

Docker API và digest image `postgres:18` đã được xác minh ở phiên trước; ACL `secrets/` còn quyền đọc kế thừa rộng nên không tạo secret/khởi chạy PostgreSQL 18. Server minor, role, migration và persistence vẫn chưa kiểm. D06 vẫn là đề xuất. Ba DOCX nguồn giữ nguyên; 36 mã chính thức vẫn `NOT_RUN`. Không nghiệm thu G4/NV02/NV03 từ mock.
