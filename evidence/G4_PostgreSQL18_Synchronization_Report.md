# ATTT-30 — G4 PostgreSQL 18 Environment Synchronization Report

**Thời điểm kiểm:** 27/12/2026, UTC+07. **Phạm vi:** repository Starter V0.1.0 của TV1. **Kết luận:** cấu hình và kế hoạch G4 đã đồng bộ ở mức offline; **hạ tầng database, tích hợp và nghiệm thu G4 vẫn BLOCKED/NOT RUN**. Việc người dùng báo đã nâng cấp PostgreSQL trên máy không được coi là bằng chứng server ATTT-30 đang chạy.

## 1. Môi trường trước và sau đồng bộ

| Nội dung | Trước phiên này | Sau phiên này |
|---|---|---|
| D06 | G1/G3 ghi PostgreSQL 17; G4-08 đề xuất 18.7 nhưng chưa xác minh | G4-09 đề xuất PostgreSQL major 18; minor, digest và server thực tế chờ xác minh/phê duyệt. G4-08 giữ như lịch sử |
| Docker image | `compose.db.yaml` tham chiếu `postgres:18`, không có digest đã xác minh | Giữ tag dự kiến, thêm `pull_policy: never` để không tự tải/nâng cấp; chỉ pin digest sau khi đọc được Docker API |
| DB stack | Cấu hình riêng đã có nhưng chưa chạy | Giữ container `attt30-postgres18`, DB `attt30_db`, network `attt30-network`, volume `attt30_pg18_data` tại `/var/lib/postgresql`, bind `127.0.0.1:5433:5432`; không tạo tài nguyên mới |
| Healthcheck | `pg_isready` mặc định qua socket trong container | `pg_isready` chỉ định TCP 127.0.0.1:5432; đây là readiness, không phải kiểm mật khẩu |
| DB smoke | Gắn cứng kỳ vọng server `18.7` | In `server_version` và `server_version_num`, yêu cầu major 18, ghi minor thực tế khi kết nối thành công; chưa kết nối được |
| Kế hoạch/tài liệu | Kế hoạch G4 cũ chưa phản ánh lần kiểm Python 3.12 và môi trường PostgreSQL đã nâng cấp | Thêm gate ENV-01–06, runbook, delta kiến trúc, README và nhật ký D06; DOCX G1–G3 giữ nguyên |

## 2. Phiên bản và trạng thái được quan sát

| Đối tượng | Bằng chứng phiên này | Trạng thái |
|---|---|---|
| Docker CLI | `docker --version`: 29.4.2 | PASS phiên bản CLI |
| Docker Compose CLI | `docker compose version`: v5.1.3 | PASS phiên bản CLI |
| Docker Desktop / Docker API | Pipe `dockerDesktopLinuxEngine` tồn tại; `docker info --format` trả `permission denied` | **BLOCKED**; không suy ra daemon hoạt động hay quyền đã được sửa |
| PostgreSQL client `psql` | Không tìm thấy trong PATH bằng `Get-Command` | NOT AVAILABLE trong PATH; không xác minh phiên bản client này |
| Psycopg | Import trong venv Python 3.12.0: 3.2.10; `pip check` đạt | PASS cài đặt/import; **kết nối DB BLOCKED** |
| Docker image `postgres:18` | Docker API bị từ chối; không đọc được image ID, RepoDigests hay minor từ binary | **BLOCKED**. Image ID `6ffe8a1f493d` và 18.7 là thông tin người dùng cung cấp trước đó, không được xác minh lại |
| Database server ATTT-30 | Không có phiên SQL thành công | **NOT RUN**; major/minor thực tế và trạng thái chạy chưa biết |
| Docker containers/networks/volumes | Không gọi tiếp API sau lỗi quyền; chưa kiểm được xung đột tên | **BLOCKED**; không tạo, xóa hoặc tái sử dụng tài nguyên Docker nào |
| Ports 1433/5432/5433 | `netstat -ano -p tcp` không trả dòng khớp trong phiên; kết quả có thể bị giới hạn bởi môi trường | Chưa kết luận cổng trống hay trạng thái SQL Server/PostgreSQL khác; kiểm lại trên host trước bind |
| Secrets ACL | `secrets/` có 0 tệp; ACL không protected, còn quyền kế thừa `Authenticated Users` Modify và `Users` Read/Execute | **FAIL gate ACL**; không tạo mật khẩu và không khởi động Compose |

Không có lệnh nào tác động SQL Server 2022, Nâu Coffee, PostgreSQL 17 hoặc dữ liệu dự án khác. Không thay Firewall/phần mềm bảo mật, không pull/upgrade lại PostgreSQL, không push GitHub, không deploy Render.

## 3. Rà soát cấu hình và ownership

- `compose.yaml` của pilot TV1 vẫn tách biệt, `network_mode: none`. `compose.db.yaml` chỉ mô tả database ATTT-30. `docker compose -f compose.db.yaml config --quiet` đạt exit 0; lệnh này chỉ xác minh cú pháp, không chứng minh image/port/daemon/server.
- `.env.example` tiếp tục chỉ có `ATTT_MODE=offline_mock`; `docs/db.env.example` chứa host loopback, port 5433, DB và `attt30_app` cho adapter tương lai của TV2/TV3, không có mật khẩu. P1 không nhận cấu hình hoặc credential DB.
- `initdb/10-app-role.sh` được rà soát, giữ nguyên: Docker entrypoint tạo admin từ `POSTGRES_USER`; script chỉ chạy khi volume mới trống và tạo app role tách quyền trong schema `app`. Quyền thực tế chưa kiểm chứng. Không có migration D1–D3 trong Starter TV1; migration nghiệp vụ và tách quyền schema phải do TV2/TV3 thiết kế, review và kiểm trên bản sao lab. Không tự tạo schema nghiệp vụ thay họ hoặc gắn volume PostgreSQL 17.
- `requirements-db-smoke.txt` giữ `psycopg[binary]==3.2.10`; không nâng thư viện. `db_smoke.py` được cập nhật để đọc phiên bản server thực tế thay vì mặc định 18.7.
- `docs/PostgreSQL18_Architecture_Alignment.md` ghi delta đối với G1/G2/G3 mà không sửa ba DOCX gốc. Hash SHA-256 của cả ba DOCX khớp `evidence/pilot_manifest.json`. Mọi mã P1–P8, D1–D3, F01–F08 và phân công giữ nguyên.

## 4. Kết quả kiểm thử và tích hợp

| Kiểm tra | Kết quả thực tế | Phạm vi |
|---|---|---|
| Baseline TV1 | **PASS** 49/49, 0.39s, exit 0 | pytest unit/contract/mock, Python 3.12.0 |
| Regression TV1 sau đồng bộ | **PASS** 49/49, 0.40s, exit 0 | Cùng phạm vi offline; không phải test DB |
| Demo P1/P2 | **PASS** exit 0, `MOCK ONLY` | Tạo proposal giả lập, mock audit; không có payment execution |
| Compose syntax | **PASS** exit 0 | `docker compose config --quiet`, không dùng Docker API |
| Python syntax / dependencies | **PASS** `py_compile`, `pip check` exit 0 | Psycopg 3.2.10 import được; pytest 9.0.2, jsonschema 4.26.0, PyYAML 6.0.3 |
| DB smoke | **BLOCKED**: exit 1 `FileNotFoundError` vì secret files không tồn tại | Dừng trước khi kết nối; không phải lỗi PostgreSQL server |
| PostgreSQL auth/roles | **NOT RUN** | Cần ACL an toàn, Docker API và server ATTT-30 |
| Persistence sau restart | **NOT RUN** | Không có container ATTT-30 được xác minh để restart |
| AI Agent + Tool Gateway thật | **NOT RUN** | Mới có P1/P2 offline và test double |
| Approval Workflow, Audit Interface thật | **NOT RUN** | Thuộc TV2/TV3; chưa có endpoint/hợp đồng tích hợp được xác nhận |
| 36 ca hệ thống chính thức | **NOT RUN**: 36/36 vẫn `formal_status=NOT_RUN` | Không suy PASS từ 49 pytest mock |

Bằng chứng mới: `G4_sync_baseline.txt/.xml`, `G4_sync_regression.txt/.xml`, `G4_sync_demo.txt`, `G4_sync_db_smoke_blocked.txt` trong `evidence/`. Không lưu prompt thô, token, mật khẩu hoặc secret vào các log này.

## 5. Tệp thay đổi, tài nguyên tái sử dụng và lệnh chính

**Sửa:** `G4_Codex_Implementation_Plan.md`, `compose.db.yaml`, `db_smoke.py`, `README.md`, `docs/PostgreSQL18_Runbook.md`, `docs/decision_log.md`.

**Tạo:** `docs/PostgreSQL18_Architecture_Alignment.md`, sáu tệp bằng chứng `G4_sync_*` nêu trên và báo cáo này. **Rà soát, giữ nguyên:** `.env.example`, `docs/db.env.example`, `initdb/10-app-role.sh`, `requirements-db-smoke.txt`, `compose.yaml`, mã TV1, fixture và ba DOCX gốc. Starter chưa có `.git`; `git status` trả `not a git repository`, nên không có Git diff/commit.

**Tài nguyên tái sử dụng đã xác minh:** venv Python 3.12, dependency pin hiện có, mã/fixture/test pilot, cấu hình database riêng sẵn có. **Docker image/container/volume/network tái sử dụng:** chưa xác minh được; không khẳng định image 18 được dùng trong phiên này.

```powershell
docker --version
docker compose version
docker info --format '{{json .ServerVersion}}'  # permission denied
Get-Command psql,pg_isready -ErrorAction SilentlyContinue
netstat -ano -p tcp | Select-String ':(1433|5432|5433)\s'
icacls <repo>\secrets
.\.venv\Scripts\python.exe -c "import psycopg; print(psycopg.__version__)"
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\G4_sync_baseline.xml
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\G4_sync_regression.xml
.\.venv\Scripts\python.exe -m tv1.demo
docker compose -f .\compose.db.yaml config --quiet
.\.venv\Scripts\python.exe .\db_smoke.py write  # BLOCKED trước kết nối
.\.venv\Scripts\python.exe -m pip check
```

## 6. D06, rủi ro và điều kiện sẵn sàng

**D06:** G1/G3 và mô tả G2 vẫn là nguồn gốc PostgreSQL 17. G4-08 (18.7) là đề xuất lịch sử chưa được xác nhận bằng server. G4-09 đề xuất baseline major 18, giữ minor/digest mở tới khi có bằng chứng image và truy vấn SQL; chờ nhóm duyệt. Không ghi đè hồ sơ G1–G3.

**Rủi ro còn lại:** Docker API bị từ chối; ACL secret đọc rộng; cổng/tên resource chưa kiểm được; digest và minor server chưa biết; role/migration D1–D3 chưa được TV2/TV3 review; không có tích hợp IAM/Approval/Audit thật; khả năng tương thích Render chưa xác minh. Không có cơ sở nghiệm thu G4 hay chạy 36 ca chính thức.

**Sẵn sàng:** TV1 có thể tiếp tục G4.03–04 **offline** với P1/P2 và 49 test baseline. Database/integration **chưa sẵn sàng**. Điều kiện mở gate: chủ máy cấp quyền Docker API theo quy trình thông thường; xác minh ACL an toàn trước tạo secret; kiểm image tag/RepoDigest, tên tài nguyên và port; pin digest; khởi chạy riêng stack ATTT-30; truy vấn server version thực, kiểm auth/role/Psycopg và dữ liệu giả sau restart; TV2/TV3 xác nhận hợp đồng, migration và kiểm thử độc lập. Chỉ khi đủ các điều kiện đó mới cân nhắc 36 ca hệ thống và nghiệm thu.

