# ATTT-30 | Giai đoạn 4 – Kế hoạch triển khai NV02 TV1 bằng Codex

**Trạng thái:** Pilot offline 0.1.0 đã được tạo và chạy tại môi trường tạo gói. Chuẩn kỹ thuật mục tiêu: G1 V1.1, G2 NV01 V1.0, G3 NV02 V1.0. Các phê duyệt nhóm/GV vẫn chưa có minh chứng.

## A. Mục tiêu và trách nhiệm

TV1 hiện thực hóa P1/P2: đọc yêu cầu mẫu và snapshot hóa đơn đã lọc, sinh envelope `create_proposal`, kiểm quyền/schema/policy, gửi proposal qua cổng cố định tới API sandbox; không tự phê duyệt hoặc thanh toán. TV2 hiện thực P3–P5 và P8, kiểm tra độc lập ở API; TV3 P6/P7/D3 và giữ checkpoint độc lập. Giai đoạn 4 không thay thế Giai đoạn 5 (NV03).

## B. Gói bàn giao hiện có

| Thành phần | Tệp | Trạng thái |
|---|---|---|
| G1–G3 | `docs/*.docx` | Nguồn gốc được kèm, không sửa |
| Tool, envelope, event, ACK, response | `contracts/*.schema.json` | JSON Schema 2020-12; meta-validation đã chạy |
| Hợp đồng REST | `contracts/openapi.yaml` | 5 path, tham chiếu file cục bộ kiểm được; chưa xác nhận TV2/3, chưa validate đầy đủ OpenAPI bằng validator chuyên dụng |
| Chính sách, fixture, test plan | `fixtures/` | 8 hóa đơn đúng G3; policy v1/v2, 5 danh tính mẫu, 10 prompt/fixture descriptor; 36 mã NOT_RUN, 3 biến thể riêng |
| P1 | `tv1/agent/simulator.py` | Parser quy tắc chạy được |
| P2 | `tv1/gateway/` | Gateway offline, ports, policy, intent/key in-memory |
| Mock API/Audit | `tests/integration/mock_ports.py` | Test double không có HTTP/DB/thực thi; không phải module TV2/3 |
| Môi trường | `Dockerfile`, `compose.yaml`, `compose.db.yaml`, `requirements-dev.txt`, `requirements-db-smoke.txt` | Python 3.12.0 và Compose config đã kiểm; Docker API/DB server còn BLOCKED. DB stack riêng, chưa khởi chạy |
| Kiểm thử | `tests/`, `evidence/` | 49 pytest instances đạt lại trên Python 3.12.0; chỉ offline unit/contract/mock, 36 ca chính thức NOT_RUN |

## C. Lộ trình thực hiện bằng Codex

| Mốc | Công việc | Điều kiện ra |
|---|---|---|
| G4.01 | Giải nén, mở repo, kiểm Python 3.12/Git, tạo venv, chạy test/demo offline | Kết quả thực tế trên máy TV1; không lỗi cài; ghi phiên bản, không đổi tường lửa |
| G4.02 | Review contracts/schema/fixtures với G1–G3; xử lý điểm khác biệt; TV2/TV3 thống nhất hợp đồng | Chốt 5 path, request/response, HTTP, mã lỗi, telemetry ACK; không thay đổi mã gốc |
| G4.03 | Hoàn thiện P1 parser, snapshot adapter, tách P1 khỏi P2 | P1 chỉ thấy snapshot đã lọc; không token, DB, mạng; kiểm dữ liệu không đáng tin; không cấp chức năng ngoài proposal |
| G4.04 | Hoàn thiện P2: strict JSON và Unicode, đóng schema, registry, policy snapshot, quyền maker, hạn mức, dữ liệu hóa đơn; kho intent/key bền vững | Fail closed; không gửi khi ACK thiếu; retry giữ nguyên key sau restart; không tạo key mới khi UNKNOWN |
| G4.05 | Cắm adapter HTTPS vào API sandbox do TV2 cung cấp, sau phê duyệt hợp đồng | Endpoint cố định, chứng thư TLS lab xác minh, không proxy/redirect, timeouts và response limit; tách credential telemetry; không công khai cổng hoặc truy cập ngoài lab |
| G4.06 | Review chéo với TV2/TV3: kiểm P3 độc lập, P4/P5, D3, P8, đồng bộ commit và scope | Test contract thực trên API sandbox; chứng minh token/deny/audit/approval thật trước khi nghiệm thu |
| G4.07 | Chuẩn bị G5: Test Plan NV03 và manifest | 36 mã giữ nguyên; lưu kết quả từng config phù hợp, ≥3 lượt độc lập; không tính mock vào kết quả chính thức |

G4.05–07 phụ thuộc module TV2/TV3 và xác nhận nhóm. Khi chưa có địa chỉ lab/credential lab hợp lệ thì **không tự dựng endpoint bên ngoài, không đoán API hoạt động**. Có thể tiếp tục củng cố offline pilot.

### Các yêu cầu triển khai bắt buộc cần rà soát

- F01/F02/C01/C02/C08: IAM của TV2 cấp ngữ cảnh đã xác thực cho adapter; maker không được tự khai từ prompt. P1 nhận snapshot đã lọc theo unit; chỉ output envelope 2 trường, tool duy nhất.
- F03/C02/C04: body chỉ 5 trường; headers Idempotency-Key/X-Attempt-ID UUIDv4; token opaque lab gắn maker do adapter quản. P2 và P3 kiểm riêng. Policy max cố định 5 triệu; policy có thể thu hẹp. Dữ liệu ngoài phạm vi từ chối.
- F06/C05/C07/C08: event tối thiểu và ACK trước POST; không raw prompt, token, credential, reauth_id; sau POST lỗi ghi UNKNOWN, đối soát bằng P8. Correlation ID thẩm quyền do TV2 sinh; mapping attempt riêng, không sửa log cũ.
- F04/F05/C03/C04: phê duyệt Maker–Checker, re-auth 5 phút một lần; P5 nội bộ; không cấp cho P1/P2. TV2 đảm bảo transaction/unique và chính sách tại commit. Đề xuất một kết quả hiệu lực/hóa đơn G2-03 vẫn cần nhóm xác nhận.
- F07/F08/C06/C09/C10: TV3 quản D3; TV2 kiểm và đồng bộ commit, dừng/thu hồi; token 15 phút. Sau phục hồi không tự thực thi. Không dùng mock để chứng minh kill switch/thu hồi thật.
- Pilot limits G3: prompt ≤1000 ký tự, request ≤8 KiB, response ≤64 KiB; connect 2s, read 5s, tối đa 1 retry; rate 30 POST/phút theo maker+agent ở API. P1/P2 offline đã giới hạn prompt/envelope; transport HTTP, response byte cap, timeout thực và rate limit chưa triển khai.

## D. Prompt sử dụng trực tiếp trong Codex (phiên 1)

```text
Bạn đang làm việc trong repository ATTT-30_G4_TV1 của đồ án An toàn thông tin đề tài 30, chỉ phạm vi TV1 / P1-P2. Đọc AGENTS.md, README.md, G4_Codex_Implementation_Plan.md, toàn bộ 3 hồ sơ DOCX G1 V1.1, G2 NV01 V1.0, G3 NV02 V1.0 trong docs/, contracts/, fixtures/ và tests/ trước khi thay đổi. Dùng tài liệu mới nhất để chi tiết hóa nhưng không đổi R01-R05, D01-D07, P1-P8, D1-D3, F01-F08, C01-C10, B01-B06, 24 mã TH và 36 mã kiểm thử gốc.

Thực hiện G4.01-G4.02 trước: kiểm git status, Python 3.12, venv và dependency; chạy pytest và demo offline. Kiểm các schema, OpenAPI, fixture; so sánh với hồ sơ, lập bảng khác biệt và blocker. Nếu Python 3.12 hoặc Docker chưa có thì báo rõ, không tự cài công cụ hệ thống, không sửa tường lửa. Không đẩy repo, deploy hay dùng mạng ngoài lab trong runtime. Không khai báo kết quả NV03 từ pytest mock.

Sau khi tái tạo thành công, cải thiện P1/P2 theo G4.03-G4.04: parser chỉ nhận mẫu, snapshot đúng phạm vi, strict JSON/NFC, tool duy nhất create_proposal, schema đóng, allowlist, hạn mức, invoice, audit ACK trước submit, fail closed, UNKNOWN khi mất phản hồi, key bền vững theo maker + ý định nghiệp vụ, retry tối đa một lần giữ key, không tự tạo key mới. Thêm tests cho từng thay đổi và lưu log test thật. Không tạo chức năng phê duyệt/thực thi/API nghiệp vụ/hash chain/kill switch thay TV2-TV3. Không cắm adapter HTTPS khi nhóm chưa xác nhận hợp đồng và địa chỉ sandbox cố định.

Bàn giao: tóm tắt tệp đã thay đổi, kiểm tra diff, lệnh đã chạy, số test đạt/thất bại, test chính thức chưa chạy, các điểm chưa phù hợp G3, blocker TV2/TV3, đề xuất mốc tiếp theo. Giữ nguyên các DOCX nguồn; cập nhật docs/decision_log.md cho mọi quyết định. Chỉ sử dụng dữ liệu giả lập.
```

## E. Điều kiện chuyển sang Giai đoạn 5

- [x] TV1 chạy lại 49 pytest offline trên Python 3.12.0 và ghi phiên bản dependency trực tiếp.
- [ ] Xác minh Docker image/server PostgreSQL 18, minor version và repository digest; khóa image sau khi xác minh.
- [ ] Chốt hợp đồng F03/F06/F07/F08 với TV2, TV3; phê duyệt G1–G3 được lưu riêng.
- [ ] Tách thực thi P1/P2; xác nhận giới hạn mạng/credential, quyền và transport TLS.
- [ ] P2 có kho intent/key bền vững, ACK kiểm toán, correlation; test lỗi, retry, restart.
- [ ] P3–P5/P8 của TV2 và P6/P7 của TV3 đã tích hợp; chạy contract test độc lập.
- [ ] Bản code được review; log đã lọc; README tái tạo, seed/fixture và quy trình reset bản sao được xác nhận.
- [ ] NV03 có Test Plan và trường dữ liệu kết quả theo G1; 36 mã thực nghiệm chạy đúng cấu hình và bằng chứng. Không điền giả PASS.

## F. Những giới hạn phải ghi báo cáo

Pilot gốc chạy Python 3.13.5 tại môi trường tác giả. Phiên TV1 hiện tại đã chạy 49/49 pytest offline trên Python 3.12.0; Docker API vẫn bị từ chối nên chưa xác minh image digest, minor version hoặc server PostgreSQL 18. Việc nâng cấp PostgreSQL trên máy do người dùng thông báo không chứng minh Docker API hay ACL đã sẵn sàng. Pydantic strict trong thiết kế được thay tạm bằng jsonschema và kiểm kiểu Python tường minh cho pilot; cần TV2 thống nhất tương thích, không tự đổi schema. Mock API/Audit chạy chung tiến trình, chia sẻ helper, không có IAM thật, khóa DB, Hash Chain, checkpoint, kill switch/thu hồi, executor, network/TLS thực. Kiểm soát `stopped` chỉ là cờ test double. Không kết luận chống prompt injection của LLM, không kết luận an toàn sản xuất. G3-T01 một kết quả hiệu lực/hóa đơn chưa được triển khai. Không có GitHub repo, deployment, hay số liệu thực nghiệm chính thức.

## G. Đồng bộ môi trường PostgreSQL 18 (G4-ENV, 27/12/2026)

Đây là bước **đối chiếu môi trường đã được người dùng nâng cấp**, không phải quy trình nâng cấp lần nữa. Tái sử dụng image `postgres:18` hiện có nếu Docker API xác nhận đúng image, digest và yêu cầu nhóm. Không tự `docker pull`, thay tag, sửa/xóa image hay đụng volume PostgreSQL 17. `compose.yaml` vẫn chạy pilot TV1 không mạng; `compose.db.yaml` dành riêng cho database ATTT-30, bind loopback, volume/network/container riêng.

| Gate | Việc cần xác minh | Kết quả phiên này / điều kiện ra |
|---|---|---|
| ENV-01 | Docker Desktop, quyền API, image ID/RepoDigests, container, volume, network, port 5433 | Docker CLI 29.4.2 và Compose v5.1.3 có; API `permission denied`. Dừng thao tác Docker, không suy đoán tài nguyên hay digest. |
| ENV-02 | Bí mật và ACL | `secrets/` rỗng; ACL còn kế thừa quyền đọc của Users. Không tạo hoặc chạy stack đến khi ACL an toàn được xác minh. |
| ENV-03 | Phân biệt client/image/server | Psycopg 3.2.10 import được; `psql` không có trong PATH; tag `postgres:18` là cấu hình dự kiến, không chứng minh image/server. Chỉ truy vấn server thực mới xác định minor version. |
| ENV-04 | Compose/khởi tạo/migration | Kiểm tra `docker compose -f compose.db.yaml config --quiet`; dùng image tại chỗ, DB `attt30_db`, volume `attt30_pg18_data`, role admin/app. Init script chỉ chạy với volume trống. D1–D3 và migration nghiệp vụ thuộc TV2/TV3, chưa có script được phê duyệt trong Starter TV1. |
| ENV-05 | Database smoke | Sau khi qua ENV-01/02: xác minh đăng nhập đúng/sai, role/privilege, phiên bản server major/minor, dữ liệu giả còn sau restart đúng container ATTT-30. Hiện BLOCKED. |
| ENV-06 | Hồi quy/tích hợp | Chạy 49 pytest trước và sau đồng bộ. Kiểm tra P1/P2 offline riêng; AI Agent–Gateway–Approval–Audit thực cần API/roles/ACK do TV2/TV3 xác nhận. 36 ca NV03 chỉ chạy sau khi đủ điều kiện, không suy PASS từ mock. |

D06 hiện là **đề xuất** đổi baseline từ PostgreSQL 17 sang major 18 cho lab ATTT-30. Minor version và digest phải lấy từ image và server thực tế, kiểm khả năng tương thích Psycopg/SQL/Render, rồi nhóm phê duyệt trước khi chốt. Hồ sơ DOCX G1–G3 giữ nguyên; delta kiến trúc ghi ở `docs/PostgreSQL18_Architecture_Alignment.md` và nhật ký quyết định. Mọi migration D1/D2/D3 phải do chủ sở hữu tương ứng review, có kế hoạch backup/rollback trên bản sao lab và không sửa dữ liệu dự án khác.

Nếu ENV-01/02 vẫn BLOCKED, TV1 tiếp tục công việc P1/P2 offline theo G4.03–04: strict parser/schema/policy, tách tiến trình và kho intent/key bền vững theo hợp đồng đã duyệt. Không cắm HTTPS, không dựng Approval Workflow/Audit Interface thay TV2/TV3, và không tuyên bố nghiệm thu hệ thống.
