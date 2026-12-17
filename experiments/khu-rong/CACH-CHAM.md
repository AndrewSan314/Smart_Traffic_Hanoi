# Cách chấm trên mạng rộng (ghi trước khi chạy seed 21–30, 16/12/2026)

- Bộ xe chấm: 21–30, chưa từng dùng để chỉnh mạng, lịch đèn hay luật. Bộ 11–13 đặt lịch đèn cố định; 11, 12 dùng để thử phần nối.
- Xe vào trong 900 s, chạy tới 1.800 s. Xanh 10–60 s, vàng 3 s, đỏ chung 2 s, quyết định mỗi 5 s cho mọi luật.
- Chỉ số chính: thời gian chờ trung bình của mọi xe, gồm cả lúc chờ vào mạng và xe chưa tới nơi.
- Chỉ số phụ: P95, tỷ lệ tới nơi, xe khảo sát (đi qua nút 1), số xe bị SUMO nhấc sau 300 s, thời gian một nhánh có xe chờ mà không được xanh lâu nhất.
- So chính: P3 (`p3-15+120`) với G2P (`g2p+120`), Max-Pressure (`mp+120`) và lịch cố định (`fixed`), chênh lệch theo từng bộ xe, khoảng tin cậy 95%.
- Ràng buộc `+120`: hàng xe đứng chờ quá 120 s phải được xanh ở lượt quyết định kế tiếp, như nhau cho mọi luật thích nghi. Lý do thêm: ở bộ 11, 12 luật gốc để một số nhánh chờ 400–995 s. Bản gốc vẫn chạy và báo cáo.
- P3 giữ nguyên tham số đã chọn ở nút 1. Không chỉnh thêm trên mạng này.
- Giới hạn: chỉ nút 1 có số xe thật. Đây là phép thử phụ trong kịch bản giả định.
