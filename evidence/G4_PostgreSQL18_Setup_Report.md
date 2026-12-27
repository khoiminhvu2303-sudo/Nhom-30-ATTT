# ATTT-30 — G4 PostgreSQL 18 setup report

**Ngày kiểm tra:** 27/12/2026 (UTC+07)  
**Repository:** `D:\Thiên\Năm 3\HK1\An toàn thông tin\ATTT-30_G4_TV1_Starter_0.1.0\ATTT-30_G4_TV1`  
**Kết luận:** **BLOCKED đối với khởi chạy và nghiệm thu PostgreSQL 18.7**. Docker API trả `permission denied`; thư mục bí mật trên Windows vẫn kế thừa quyền đọc rộng sau các lệnh chỉnh ACL. Không tạo container, network hoặc volume mới.

## 1. CODEX TASK 001 — kiểm định Starter

- Đã đọc `AGENTS.md`, `README.md`, `G4_Codex_Implementation_Plan.md`, `docs/decision_log.md`, ba hồ sơ DOCX G1 V1.1/G2 NV01 V1.0/G3 NV02 V1.0, cùng contracts, fixtures và tests. Ba SHA-256 DOCX khớp `evidence/pilot_manifest.json`; không ghi đè hồ sơ Word.
- Gói có 6 tệp contracts (5 schema JSON và một OpenAPI), 8 tệp fixtures, 7 tệp tests, mã TV1 P1/P2; thư mục TV2/TV3 chỉ có placeholder. OpenAPI dự thảo có 5 path; test contract kiểm JSON Schema và local refs. Fixture có 8 hóa đơn. Cả 36 mã kiểm thử chính thức vẫn `NOT_RUN`, thêm 3 biến thể G3 cũng `NOT_RUN`.
- `git status` trả `fatal: not a git repository`. Starter đúng là gói chưa `git init`; không tạo commit/remote/push.
- Python 3.12.0 đã xác minh. Tạo `.venv` riêng và cài đúng `jsonschema==4.26.0`, `pytest==9.0.2`, `PyYAML==6.0.3`; thêm riêng `psycopg[binary]==3.2.10` cho DB smoke. `pip check`: không có yêu cầu phụ thuộc bị hỏng. Không nâng phiên bản dependency trực tiếp hiện có.
- Chạy lại pytest lần đầu: **49 passed in 0.95s**, exit 0; demo offline exit 0. Sau thay đổi cấu hình/tài liệu, hồi quy: **49 passed in 0.42s**, exit 0. XML và log mới trong `evidence/`.
- Phạm vi 49 pytest: unit 39, contract 3, mock integration 7 theo manifest pilot. Đây là kiểm thử offline/in-memory, không phải kiểm thử PostgreSQL, API TV2/TV3 độc lập hay 36 ca hệ thống/NV03. Không đổi trạng thái các mã chính thức.

**Khác biệt hợp đồng cần nhóm duyệt:** D06 trong G1/G3 và mô tả G2 vẫn là PostgreSQL 17; đề xuất 18.7 chỉ ghi ở nhật ký mới. Pilot dùng `jsonschema` thay Pydantic, P1/P2 cùng tiến trình, intent/key trong bộ nhớ, test double chia sẻ helper với P2; chưa có API, IAM, D1–D3, audit/approval/executor thật. Địa chỉ lab và hợp đồng TV2/TV3 chưa được xác nhận; không thực hiện bước HTTPS hay Render.

## 2. G4-DB01 — môi trường

| Hạng mục | Kết quả thực tế |
|---|---|
| Docker CLI | 29.4.2 |
| Docker Compose CLI | v5.1.3 |
| Docker API | **BLOCKED**: `permission denied while trying to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine` khi chạy `docker info` / `docker version` |
| PostgreSQL 18.7 / image ID `6ffe8a1f493d` | Chỉ là thông tin đầu vào từ người dùng; chưa xác minh độc lập trong phiên này |
| Repository digest `postgres:18` | Chưa đọc được vì Docker API bị từ chối; `compose.db.yaml` vẫn tham chiếu tag, chưa pin digest |
| Docker Desktop, container/network/volume hiện có | Không thể xác minh qua API; không giả định tên trống và không tạo tài nguyên |
| Cổng 5433 | `netstat -ano -p tcp` không trả dòng chứa `:5433` tại lúc kiểm tra; `Get-NetTCPConnection` bị từ chối do CIM, nên cần kiểm lại ngay trước khi bind |
| Tài nguyên | 24 logical processors hiển thị; ổ D còn khoảng 289.0 GB. RAM hệ thống không đọc được vì CIM bị từ chối |
| SQL Server 2022, PostgreSQL 17, Nâu Coffee | Không truy cập, dừng, sửa hoặc di chuyển |

## 3. G4-DB02/03 — cấu hình và kiểm thử DB

- `compose.db.yaml` riêng biệt dùng `postgres:18`, tên container `attt30-postgres18`, DB `attt30_db`, network `attt30-network`, volume mới `attt30_pg18_data` tại `/var/lib/postgresql`, bind loopback `127.0.0.1:5433:5432`, `pg_isready` healthcheck và `POSTGRES_PASSWORD_FILE`. `docker compose -f compose.db.yaml config --quiet` đạt, exit 0. Cấu hình chưa được chạy.
- `initdb/10-app-role.sh` dự kiến tạo tài khoản quản trị `attt30_admin` tách `attt30_app`. Tài khoản ứng dụng chỉ có CONNECT, USAGE và DML mặc định trong schema `app`, không có superuser/createdb/createrole/replication/CREATE schema. Chưa kiểm chứng quyền thực tế vì chưa có server.
- `init_secrets.py` tạo hai mật khẩu ngẫu nhiên 256-bit, không in hoặc nhận mật khẩu từ dòng lệnh. `.gitignore` và `.dockerignore` đã loại `secrets/`. Lần thử tạo tệp thành công nhưng ACL của thư mục/tệp vẫn kế thừa `BUILTIN\Users` và `Authenticated Users` dù `Set-Acl`/`icacls` báo thành công. **Đã xóa chính xác hai tệp vừa tạo**; `secrets/` hiện có 0 tệp. Trình tạo đã được sửa để từ chối tạo tệp nếu ACL vẫn kế thừa hoặc đọc rộng. Không đưa bí mật vào Git, log hay báo cáo.
- Psycopg 3.2.10 import được trên Python 3.12; `pip check` đạt. `db_smoke.py` chuẩn bị kiểm 18.7, từ chối mật khẩu sai, quyền ứng dụng, ghi marker giả lập và đọc lại sau restart. **Chưa chạy DB smoke, chưa kiểm xác thực, quyền hoặc lưu trữ sau restart.** `pg_isready` không được coi là kiểm xác thực.
- Cần kiểm tra xung đột tên container/network/volume, cổng, digest và ACL trước `docker compose up`. Không dùng chung volume PostgreSQL 17/18.

## 4. G4-DB04/05 — tài liệu và hồi quy

- `docs/decision_log.md` thêm G4-08: **đề xuất** D06 từ PostgreSQL 17 sang 18.7; chờ nhóm xác nhận, smoke test và kiểm Render. README và `.env.example` dẫn tới runbook/config DB; `docs/db.env.example` chỉ có thông số không bí mật cho adapter TV2/TV3, không cấp DB cho P1.
- `docs/PostgreSQL18_Runbook.md` ghi preflight, bí mật, start, smoke, restart và điều kiện trước Render. Tính tương thích Render **chưa xác minh**: cần kiểm phiên bản PostgreSQL được cung cấp, extension, TLS/kết nối, backup/restore, roles, network và chi phí qua cấu hình dịch vụ chính thức trước khi triển khai. Không deploy.
- Hồi quy TV1 sau thay đổi: **49/49 pytest passed**, exit 0. Không có kiểm thử database/system chính thức được ghi PASS.

## 5. Tệp thay đổi và dung lượng

**Tạo mới trong repo:** `compose.db.yaml`, `init_secrets.py`, `initdb/10-app-role.sh`, `db_smoke.py`, `requirements-db-smoke.txt`, `docs/PostgreSQL18_Runbook.md`, `docs/db.env.example`, `evidence/G4_2026-12-27_pytest.xml`, `evidence/G4_2026-12-27_pytest.txt`, `evidence/G4_2026-12-27_demo.txt`, `evidence/G4_2026-12-27_regression.xml`, `evidence/G4_2026-12-27_regression.txt`, `evidence/G4_2026-12-27_pip_freeze.txt`, báo cáo này. Tạo `.venv/` và thư mục `secrets/` rỗng; cả hai bị loại khỏi Git.

**Chỉnh sửa:** `README.md`, `.env.example`, `docs/decision_log.md`. Không chỉnh sửa `compose.yaml` pilot, mã P1/P2, fixture/test plan hoặc DOCX G1–G3.

`.venv/`: 3.110 tệp, 41.020.591 byte (~39,1 MiB). 14 tệp mới kể cả báo cáo: 35.461 byte; chênh lệch ba tệp chỉnh sửa chưa tính vào con số này. Docker storage phát sinh từ thao tác của phiên này: không có container/network/volume được tạo; dung lượng image/volume hiện có không đọc được vì Docker API bị từ chối. Cache pip ngoài repo không đo trong thống kê này.

## 6. Lệnh chính đã thực hiện

```powershell
git -C <repo> status --short
docker --version
docker info --format '{{json .ServerVersion}}'   # permission denied
docker compose version
docker version --format '{{json .Client.Version}}'  # API permission denied
netstat -ano -p tcp | Select-String ':5433'
py -3.12 --version                         # trả "No installed Python found!"
& 'C:\Users\thientran\AppData\Local\Programs\Python\Python312\python.exe' --version  # 3.12.0
& 'C:\Users\thientran\AppData\Local\Programs\Python\Python312\python.exe' -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-db-smoke.txt
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\G4_2026-12-27_pytest.xml
.\.venv\Scripts\python.exe -m tv1.demo
docker compose -f compose.db.yaml config --quiet
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml=evidence\G4_2026-12-27_regression.xml
.\.venv\Scripts\python.exe -m pip check
```

Đã dùng `Get-FileHash`, kiểm ACL bằng `Get-Acl`/`icacls` và kiểm kích thước tệp. Không chạy `docker compose up`, `docker restart`, `docker prune`, thao tác SQL Server/PostgreSQL 17, Render hoặc GitHub.

## 7. Điều kiện nghiệm thu và bước tiếp theo

1. Chủ máy xác nhận Docker Desktop đang dùng Linux engine đúng ngữ cảnh và cấp quyền Docker API bằng quy trình Windows thông thường; mở phiên mới rồi kiểm `docker info`. Không thử vượt quyền.
2. Xác minh ACL thư mục `secrets/` trên host thực, không có quyền đọc rộng; chạy `init_secrets.py` và xác nhận không in/commit mật khẩu. Kiểm cổng 5433, tên container/network/volume và repository digest; pin digest vào `compose.db.yaml`.
3. Chỉ khi sạch xung đột và secrets an toàn: `docker compose -f compose.db.yaml up -d`, kiểm health/status; dùng `db_smoke.py write`, restart đúng container ATTT-30, `db_smoke.py read` để xác minh dữ liệu bền vững. Ghi phiên bản server 18.7, xác thực và quyền ứng dụng thực tế, dung lượng volume mới.
4. Chạy hồi quy 49 pytest sau DB smoke và lưu bằng chứng. Nhóm xác nhận cập nhật D06 cùng khả năng tương thích với hợp đồng TV2/TV3; không sửa hồ sơ Word gốc.
5. TV1 có thể tiếp tục hoàn thiện P1 Simulator/P2 Tool Call Gateway **offline** theo plan. Việc tách tiến trình, kho intent/key bền vững và adapter HTTPS chỉ chuyển sang tích hợp sau khi hợp đồng/địa chỉ sandbox, IAM, audit ACK và trách nhiệm TV2/TV3 được xác nhận. 36 ca NV03 vẫn NOT_RUN.
