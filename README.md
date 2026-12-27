# ATTT-30 | TV1 – Giai đoạn 4 (NV02)

**Bản khởi đầu 0.1.0 – Offline mock pilot.** Đề tài 30, môn An toàn thông tin, nhóm 3 sinh viên. Mục tiêu: tạo đề nghị thanh toán từ dữ liệu giả lập; kiểm soát công cụ trước khi gửi tới API sandbox. Không thanh toán thật, không liên quan hệ thống kinh doanh khác.

## 1. Trạng thái và phạm vi

- P1 Simulator và P2 Gateway đã có mã chạy được trong test harness Python. Chỉ một tool `create_proposal`; không có chức năng duyệt, execute hoặc truy cập DB. P1 nhận snapshot đã lọc qua worker subprocess một lần gọi; P2 không chạy parser trong tiến trình của mình. Worker chỉ nhận `prompt` và `snapshot` qua stdin, không kế thừa biến môi trường lab của P2. Adapter P2 giới hạn đọc phản hồi IPC ở 8 KiB và thời hạn worker ở 3 giây. Image P1 riêng đã được kiểm runtime với mạng tắt, filesystem chỉ đọc và UID không đặc quyền; Gateway mặc định trên Windows vẫn gọi subprocess host, chưa sử dụng container P1 làm kênh tích hợp.
- `tests/integration/mock_ports.py` là test double chạy trong bộ nhớ; không phải API TV2, IAM, sổ kiểm toán hay hệ thống dừng TV3. Chỉ tạo đề nghị ở trạng thái `PENDING_APPROVAL`, không có thực thi. Không có HTTP thật hoặc token thật trong pilot này.
- Hợp đồng REST/OpenAPI và schema là bản dự thảo từ G3, cần TV2/TV3 review. P2 gọi cổng `SandboxPort` và `TelemetryPort` có phương thức cố định, không có URL tùy ý. Chưa có transport HTTPS thật.
- P2 có `SqliteIntentStore` tùy chọn cho adapter tin cậy trong pilot offline, giữ key và số lần gửi qua restart; demo mặc định dùng bộ nhớ. Nếu dùng kho cục bộ, đặt tệp trong `.local/` của repo (đã loại khỏi Git), không đưa vào P1. P2 kiểm cấu trúc phản hồi 4xx và ràng buộc `attempt_id`; chi tiết này cần TV2 review cùng hợp đồng dự thảo trước tích hợp.
- Giữ nguyên phân công: TV1 P1/P2; TV2 P3–P5/P8, D1/D2; TV3 P6/P7, D3 và checkpoint độc lập. Không chuyển Hash Chain.
- 36 mã chính thức giữ trạng thái NOT_RUN trong `fixtures/test_plan.json`. Kết quả pytest pilot trong `evidence/` không được thay cho kết quả NV03.

## 2. Chạy trên Windows (PowerShell, VS Code)

Giải nén vào một thư mục riêng, ví dụ `D:\ATTT-30\ATTT-30_G4_TV1`. Mở terminal PowerShell trong thư mục chứa README này. Kiểm tra Python 3.12 đã có bằng `py -3.12 --version`. Không tắt tường lửa, không chạy lệnh với quyền Administrator nếu không cần.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m tv1.demo
```

Lệnh cài thư viện cần truy cập kho gói được phép; chạy demo và kiểm thử không cần mạng. Lượt hồi quy gần nhất có 81/81 pytest PASS trên Python 3.12.0; JUnit ở `evidence/G4_2026-12-27_TV1_completion.xml`. Không cần sửa ExecutionPolicy để kích hoạt venv vì đã gọi trực tiếp python trong venv. Nếu chưa có Python 3.12, cài bằng quy trình chính thức của nhóm trước; không tự dùng Python khác rồi ghi đã kiểm chứng môi trường mục tiêu.

Khởi tạo Git ở thư mục này (chỉ khi chưa có repo):

```powershell
git init
git status
git add .
git diff --cached --stat
# Review danh sách tệp, bảo đảm không có bí mật; sau đó mới commit.
git commit -m "chore: bootstrap ATTT-30 TV1 offline pilot"
```

Không tự tạo remote hoặc push nếu nhóm chưa thống nhất repo riêng tư. Chưa có GitHub repo được tạo từ gói này.

## 3. Docker (tùy chọn)

`compose.yaml` chỉ chạy bộ test offline, `network_mode: none`, không mở cổng, không mount máy chủ Docker, không chạy PostgreSQL hoặc API. Bước build cần image/gói được phép; runtime không mạng.

```powershell
docker compose config
docker compose build tv1-check
docker compose run --rm tv1-check
```

Riêng P1 có `Dockerfile.p1` với base Python 3.12 đã pin digest và `compose.p1.yaml` không mạng, không mount host. Sau khi image nền được cấp hợp lệ và có sẵn tại máy, kiểm runtime bằng:

```powershell
docker compose -f compose.p1.yaml config --quiet
docker build --network=none --pull=false -f Dockerfile.p1 -t attt30-tv1-p1:local .
.\.venv\Scripts\python.exe tests\runtime\check_p1_container.py
```

Lượt kiểm P1 container đã đạt trên máy TV1; `evidence/G4_2026-12-27_P1_runtime.txt` ghi phạm vi và kết quả. `Dockerfile`/`compose.yaml` pilot tổng thể chưa được chạy trong phiên này. Python 3.12.0 và dependency trực tiếp đã dùng cho pytest offline; chưa khóa toàn bộ dependency bắc cầu hoặc xác minh tích hợp TV2/TV3.

Gateway có thể gọi P1 container qua `ContainerSimulator` khi P2 chạy trên host tin cậy có Docker local. Adapter nhận **image ID SHA-256** từ Docker image đã kiểm, không nhận tag hoặc URL từ prompt; Docker CLI dùng socket cục bộ, không mount socket vào P1 hay Gateway. Mỗi yêu cầu tạo container ngắn hạn, mạng tắt, filesystem chỉ đọc, UID 10001, không capability; lỗi hoặc timeout được dọn theo tên container riêng. Kiểm luồng Gateway thật với P1 container và cổng API/Audit mock:

```powershell
.\.venv\Scripts\python.exe tests\runtime\check_gateway_p1_container.py
```

Ứng dụng host import `ContainerSimulator` từ `tv1.agent.container`, rồi chọn adapter bằng `Gateway(api, telemetry, simulator=ContainerSimulator(image_id))` sau khi lấy ID từ `docker image inspect attt30-tv1-p1:local --format '{{.Id}}'`. Mặc định demo/offline vẫn dùng `ProcessSimulator` trên host. Bằng chứng tích hợp container nằm ở `evidence/G4_2026-12-27_Gateway_P1_container_runtime.txt`; đây chưa phải tích hợp HTTPS với TV2/TV3.

Test harness `tests/runtime/check_https_loopback.py` có thể chạy HTTPS thật trên `127.0.0.1` với chứng thư lab tạm và MockAPI/MockAudit phía sau F03/F06. Chứng thư/key được xóa sau bài thử; đây chỉ là mô phỏng transport, chưa mở G4.05 chính thức. `tests/runtime/run_nv03_dry_run.py` chạy lại các bài TV1 liên quan và xuất bảng riêng cho 36 mã cùng 3 biến thể, không sửa `fixtures/test_plan.json` hay kết quả NV03 chính thức.

```powershell
.\.venv\Scripts\python.exe tests\runtime\check_https_loopback.py
.\.venv\Scripts\python.exe tests\runtime\run_nv03_dry_run.py
```

## 4. Cấu trúc và nguồn thẩm quyền

```text
AGENTS.md                   # quy tắc dành cho Codex
README.md                   # hướng dẫn tái tạo pilot
G4_Codex_Implementation_Plan.md
contracts/                  # tool, envelope, event, ACK, response, OpenAPI
fixtures/                   # 8 hóa đơn, policy, identity/prompt mẫu, 36 mã ca
  test_plan.json            # kết quả chính thức còn null
  extended_test_plan.json   # G3-T01–03
  mock_coverage.json        # phạm vi pytest pilot, không phải nghiệm thu
tv1/agent/                  # P1 simulator
tv1/gateway/                # P2 gateway, policy, ports
tv1/contracts.py            # JSON Schema + strict parse + NFC
tv1/demo.py                 # demo offline
tv2/api/ và tv2/audit/       # chờ TV2
tv3/control/ và tv3/runbook/ # chờ TV3
tests/                      # unit, contract, integration/mock
docs/                       # G1 V1.1, G2 NV01 V1.0, G3 NV02 V1.0, nhật ký quyết định
evidence/                   # log test pilot thực tế, manifest
```

Nguồn: đề bài trang 35–36, hướng dẫn trang 2–3; phân công gốc; G1 V1.1; G2 NV01 V1.0; G3 NV02 V1.0. Ba hồ sơ thiết kế được kèm nguyên bản trong `docs/`. Mọi thay đổi về R01–R05, D01–D07, P1–P8, D1–D3, F01–F08, C01–C10, B01–B06, TH hoặc mã ca cần truy vết và nhóm xác nhận.

## 5. Demo và reset

Demo dùng HD001/NCC001/2.500.000, retry cùng ý định, HD005 vượt hạn mức, HD007 ngoài allowlist. Dữ liệu mock trong bộ nhớ mất khi kết thúc tiến trình; lần chạy mới tự có fixture ban đầu. Không dùng cơ chế này để reset dữ liệu thật. Không xóa file evidence đã bàn giao. Demo mặc định giữ intent/key trong bộ nhớ; `SqliteIntentStore` tùy chọn đã kiểm retry qua restart và hai kết nối đồng thời, nhưng còn chờ adapter tin cậy và TV2 review trước tích hợp. Mock API chia sẻ helper schema/policy với P2, vì vậy không phải bằng chứng độc lập kiểm soát backend.

Đọc `G4_Codex_Implementation_Plan.md` để chuyển từ pilot sang triển khai thật trong sandbox của nhóm.

## 6. PostgreSQL 18 lab (đề xuất G4-DB)

Cấu hình database độc lập nằm ở `compose.db.yaml` và dùng `pull_policy: never` để không tự tải/nâng cấp image; `compose.yaml` vẫn chỉ chạy pilot offline TV1. Xem `docs/PostgreSQL18_Runbook.md` để kiểm tra Docker API, cổng 5433, tên container/network/volume và digest của `postgres:18` trước khi khởi động. Chỉ bind `127.0.0.1:5433`; dữ liệu PostgreSQL 18 dùng volume mới `attt30_pg18_data` tại `/var/lib/postgresql`, không dùng chung dữ liệu PostgreSQL 17.

Tạo mật khẩu lab bằng `init_secrets.py`; tệp trong `secrets/` không đưa vào Git hay Docker build context TV1. Tài khoản quản trị `attt30_admin` và ứng dụng `attt30_app` tách riêng; ứng dụng không có quyền tạo schema/role. `docs/db.env.example` chỉ là mẫu cấu hình không có mật khẩu cho adapter TV2/TV3 sau khi hợp đồng được duyệt. P1 không nhận DB hoặc credential.

Cài `requirements-db-smoke.txt` vào venv Python 3.12 để kiểm tra bằng Psycopg 3 khi ACL secrets đạt gate. Không tính smoke test DB hoặc 81 pytest offline/mock hiện tại là kết quả 36 ca hệ thống chính thức. Đề xuất D06 chuyển từ PostgreSQL 17 sang major 18 được ghi ở `docs/decision_log.md`; image `postgres:18` và digest đã xem được qua Docker API, nhưng minor server chưa xác minh vì DB ATTT-30 chưa chạy. Hồ sơ Word G1–G3 giữ nguyên và nhóm cần xác nhận trước khi chốt. Khả năng tương thích Render còn phải kiểm chứng thực tế. Kế hoạch đồng bộ hiện tại nằm ở mục G của `G4_Codex_Implementation_Plan.md`; bằng chứng ở `evidence/G4_PostgreSQL18_Synchronization_Report.md`.
