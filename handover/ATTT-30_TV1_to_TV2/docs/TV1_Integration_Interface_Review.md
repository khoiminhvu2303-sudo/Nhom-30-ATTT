# ATTT-30 — đối chiếu giao diện TV1 với TV2/TV3 trong G4

**Trạng thái:** TV1 review cục bộ theo G1 V1.1, G2 NV01 V1.0, G3 NV02 V1.0 và contracts hiện có. Chưa có xác nhận TV2/TV3 hoặc phê duyệt nhóm/GV. Đây là biên bàn giao, không phải API đã tích hợp.

| Biên | Dữ liệu TV1 tạo/nhận | Chủ sở hữu tiếp nhận | Trạng thái |
|---|---|---|---|
| F01 → P1 | Prompt mẫu tối đa 1.000 ký tự và snapshot hóa đơn 5 trường đã lọc theo unit; maker context do adapter tin cậy cấp | IAM/snapshot adapter cần TV2 xác nhận | Hiện dùng fixture, chưa có IAM thật |
| F02 P1 → P2 | JSON envelope đúng `tool_name=create_proposal`, `arguments` 5 trường, không có token/URL/actor/status | TV1 | Worker subprocess có IPC đóng; no-network ở mức OS/container chưa kiểm |
| F03 P2 → P3 | Chỉ POST `/sandbox/proposals`, body 5 trường; `Idempotency-Key` và `X-Attempt-ID` UUIDv4 ở header; token opaque do adapter P2 giữ | TV2 P3 | `SandboxPort.submit` mock; chưa có HTTPS/credential/địa chỉ lab cố định |
| F06a P2 → P8 | POST `/sandbox/audit/ingest` trước F03; event có attempt, loại, object_ref, outcome, reason_code, correlation_id; phải có ACK gồm event_id/correlation_id | TV2 P8; TV3 giữ checkpoint riêng | `TelemetryPort.append` mock; ACK được kiểm schema trước submit |
| P3 → P2 | 201 mới `PENDING_APPROVAL`; 200 replay; proposal_id/correlation_id/status/version/replayed/result_id theo schema. 4xx theo error shape dự thảo | TV2 P3 | P2 kiểm response thành công và lỗi; phản hồi sai hoặc timeout sau POST là UNKNOWN |

Ba path `/sandbox/proposals/{id}`, `/sandbox/proposals/{id}/reauth`, `/sandbox/proposals/{id}/decision` trong OpenAPI thuộc TV2, không nằm trong registry tool hoặc `SandboxPort` của P1/P2. P5 chỉ nội bộ TV2; P6/P7/D3 và checkpoint thuộc TV3. Không có đường P1/P2 tới DB, approval, execute hoặc control.

## Điểm cần TV2/TV3 chốt trên bản hợp đồng hiện có

1. TV2 xác nhận ngữ cảnh maker và snapshot/policy nào được adapter tin cậy cấp, cách gắn agent/maker với token, và nơi duy trì intent/key qua restart cho tích hợp. `MakerContext` fixture và SQLite pilot TV1 không chứng minh IAM hoặc idempotency P3.
2. TV2 xác nhận 201/200 và 4xx response shape, đặc biệt `attempt_id` ở lỗi 401/403. OpenAPI dự thảo cho phép `attempt_id=null`, còn P2 pilot hiện fail closed nếu không khớp attempt đã gửi. Không đổi hợp đồng chính thức chỉ để test xanh.
3. TV2 xác nhận ACK ingest có ý nghĩa bền vững và ánh xạ attempt ↔ correlation do P8/P3 duy trì; TV1 chỉ nhận ACK, không sửa log cũ hoặc đọc D2. TV3 review ranh giới D3/checkpoint riêng.
4. TV2/TV3 xác nhận hợp đồng, địa chỉ HTTPS lab cố định và quyền trước khi TV1 cắm adapter. Chưa có điều kiện để chạy contract test trên API độc lập hoặc các ca NV03.

Các mã TC01–25, A01–03, K01–03, X01–05 trong `fixtures/test_plan.json` vẫn `NOT_RUN`. Kiểm thử pytest TV1 chỉ là unit/contract/mock offline.
