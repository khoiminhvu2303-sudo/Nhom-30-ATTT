# Nhật ký quyết định – G4.0.1

| ID | Quyết định/giới hạn | Căn cứ | Trạng thái |
|---|---|---|---|
| G4-01 | Pilot offline P1/P2 và test doubles, không dựng backend TV2/TV3 | G3 tr.12, phạm vi TV1 | Đã hiện thực cục bộ |
| G4-02 | JSON Schema + kiểm kiểu Python nghiêm ngặt thay Pydantic cho pilot, bảo toàn hợp đồng 5 trường | G3 tr.3 | Cần TV2 review trước tích hợp |
| G4-03 | `envelope`, `proposal.response`, `audit.ack` schema tách file; OpenAPI 3.1 dùng local refs; response reauth tối thiểu `reauth_id` là đề xuất; reason `OK`, `PAYLOAD_TOO_LARGE`, `SUBMIT_UNKNOWN` là mã mở rộng adapter | G3 tr.3,6–9 | Cần review TV2/3 |
| G4-04 | Mock dùng fixture identity, không token; P1/P2 chung tiến trình; intent/key in-memory, một retry mỗi invocation; không đủ cho production hoặc restart | G3 tr.2,4,8,12 | Phải thay adapter tin cậy, kho key bền vững và tách process trước tích hợp |
| G4-05 | D06 target 3.12, PostgreSQL 17; runtime thực tế tác giả Python 3.13.5, không Docker; dependency trực tiếp pin, image chưa pin digest | G1/G3 | Chưa verify target |
| G4-06 | 49 pytest pilot instances, formal 36 mã giữ NOT_RUN; test coverage chi tiết tách file | G1 tr.7–9, G3 tr.10–11 | Đã chạy pilot; NV03 chưa chạy |
| G4-07 | G2-03/G3-T01: unique kết quả hiệu lực mỗi hóa đơn không hiện thực mock; TV2 chốt constraint và ca kiểm thử | G2 tr.10,16; G3 tr.5,11 | Chờ phê duyệt và triển khai |
| G4-08 | Đề xuất D06 dùng PostgreSQL 18.7 cho lab ATTT-30, volume và quyền riêng; giữ hồ sơ G1–G3 nguyên bản. Chưa xác minh server/digest hoặc tương thích Render do Docker API bị từ chối | G1 D06; G2 SP02; G3 D06; G4-DB01–05 | Đề xuất, chờ nhóm xác nhận và smoke test |
| G4-09 | Đồng bộ D06 theo môi trường được báo đã nâng cấp: đề xuất major PostgreSQL 18; minor/digest/server thực tế chưa xác minh. Tái dùng image tại chỗ nếu đạt, không nâng cấp lặp; giữ stack ATTT-30 riêng. G4-08 là đề xuất lịch sử 18.7, chưa phải phiên bản đã chạy | G4-ENV; G1–G3 D06; báo cáo đồng bộ | Đề xuất cập nhật, chờ Docker API/ACL, smoke và phê duyệt nhóm |
| G4-10 | TV1 thêm kho intent SQLite cục bộ tùy chọn cho pilot offline để giữ key/payload và số lần POST qua restart; mặc định demo/mock vẫn dùng bộ nhớ. Đây là lưu trạng thái adapter P2, không thay PostgreSQL 18 của backend, không chứng minh idempotency của TV2/P3 | G3 mục 8.1; G4.04; kiểm thử offline phiên 27/12/2026 | Đã hiện thực cục bộ; cần TV2/TV3 review trước tích hợp |
| G4-11 | Gateway gọi P1 qua worker subprocess cố định, chỉ chuyển prompt mẫu và snapshot đã lọc bằng JSON, không kế thừa biến môi trường lab. Runtime Windows chưa cưỡng chế no-network ở mức OS; không coi đây là bằng chứng cách ly container | G3 mục 12.1; G4.03 | Đã hiện thực biên tiến trình cục bộ; còn kiểm no-network container |
| G4-12 | P2 chỉ nhận phản hồi lỗi 4xx có đủ trường theo OpenAPI dự thảo và `attempt_id` đúng lần POST; phản hồi sai trả UNKNOWN, không retry tự động | G3 mục 4.2/9; G4.04 | Đã hiện thực cục bộ; cần TV2 xác nhận hợp đồng lỗi trước tích hợp |

Không có phê duyệt nhóm/GV được giả định. Không thay đổi nội dung các hồ sơ nguồn.
