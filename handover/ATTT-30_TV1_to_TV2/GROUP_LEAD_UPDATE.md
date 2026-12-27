# Báo cáo ngắn gửi nhóm trưởng — TV1 ATTT-30

TV1 đã đóng gói payload F02/F03, 5 schema JSON, OpenAPI, ví dụ response/error F03 và event/ACK F06, cùng mã P1/P2, fixtures và bộ test để TV2 tiếp nhận. Gói gồm `TEST_CASE_MATRIX.csv`, báo cáo, JUnit XML và manifest SHA-256; có ZIP bàn giao riêng.

Kiểm thử trực tiếp từ thư mục gói trên Windows/Python 3.12: 67/67 pytest offline PASS; demo mock PASS. Đây là unit/contract/mock, không phải kết quả 36 ca NV03. P1 đã tách subprocess; P2 kiểm phản hồi 4xx theo attempt và ghi `SUBMIT_UNKNOWN` khi kết quả sau POST không chắc chắn.

Cần TV2/TV3 chốt F03/F06, maker/IAM, ACK/correlation và endpoint HTTPS sandbox cố định; còn xác minh no-network P1 ở mức container, PostgreSQL 18 khi ACL secrets đạt và kiểm thử hệ thống chính thức. D06 vẫn là đề xuất. G4 đang triển khai, chưa nghiệm thu.
