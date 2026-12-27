# Chỉ dẫn Codex – ATTT-30 TV1

## Phạm vi bắt buộc
- Chỉ làm trong thư mục repo ATTT-30; đọc README, `docs/` (G1 V1.1, G2 NV01 V1.0, G3 NV02 V1.0), contracts, fixtures, tests và plan trước khi sửa. Không giả định G1–G3 đã được phê duyệt bởi TV2/TV3/GV.
- TV1 chỉ sở hữu P1 Simulator và P2 Tool Call Gateway. Tool duy nhất `create_proposal`. Không thêm tool phê duyệt, thực thi, quản trị, truy xuất DB, URL tùy ý, LLM hay cổng thanh toán thật.
- Chỉ dùng dữ liệu lab. Không dùng credential cá nhân, ngân hàng, API production hoặc cloud thật. Không tắt tường lửa, không thay đổi cấu hình bảo mật máy, không mount Docker socket. Không tự tạo repo remote, push, deploy, sửa ngoài workspace.
- P1 không token/DB/mạng; tách tiến trình/container trước tích hợp. P2 xác thực schema chặt, allowlist, hạn mức, hóa đơn, quyền maker theo ngữ cảnh tin cậy; không tin đầu ra P1. P3 kiểm tra độc lập, IAM/authorization/approval/idempotency thuộc TV2. P8/Hash Chain thuộc TV2, P6/P7/D3/checkpoint giữ riêng thuộc TV3.
- Fail closed nếu policy/snapshot/ACK không hợp lệ. Timeout sau POST phải UNKNOWN, không suy đoán thành công; retry tối đa một lần giữ key/payload và attempt mới. Không tự cấp key mới khi kết quả trước chưa biết. Chưa coi kho intent in-memory là đủ cho tích hợp. Không log raw prompt, token, credential, reauth_id hoặc stack trace trong evidence.
- Không đánh dấu TC/A/K/X đạt chỉ từ mock. Giữ 36 mã, bổ sung biến thể tách riêng. Không thay đổi kỳ vọng để làm test xanh. Lưu evidence thực tế và ghi rõ phiên bản, môi trường, phạm vi, hạn chế.

## Trình tự bắt buộc
1. Inventory: git status, Python, dependency, đọc nguồn; lập danh sách khác biệt. Không tự sửa tài liệu nguồn hoặc cài công cụ hệ thống.
2. Reproduce: chạy pytest/demo offline; báo số test thực tế. Nếu thiếu Python 3.12/Docker, ghi blocker, không giả thành công.
3. Harden P1/P2 theo plan; mỗi thay đổi nhỏ có test, review và diff. Kiểm strict JSON, NFC, metadata tin cậy, size limits, no-network cho pilot.
4. Chuẩn bị adapter HTTPS sandbox **chỉ khi TV2/TV3 xác nhận hợp đồng và địa chỉ lab cố định**. Không bật redirect/proxy môi trường, không vô hiệu hóa xác minh TLS. Bí mật lab đặt ngoài Git, P1 không được cấp. Không tự phát sinh quyền hoặc đường gọi API khác. Chưa có API thật thì dừng ở mock.
5. Kiểm thử hợp đồng, tích hợp qua lab do nhóm kiểm soát; TV2/TV3 review từng biên. Ghi vấn đề, không làm giả kết quả. Không chạy B0 như endpoint thiếu bảo vệ.
6. Báo cáo cuối từng phiên: tệp thay đổi, lệnh đã chạy, kết quả, test chưa chạy, khác biệt với G3, rủi ro, đề xuất tiếp theo. Không nói đã nghiệm thu NV02/NV03 khi chỉ hoàn thành pilot.
