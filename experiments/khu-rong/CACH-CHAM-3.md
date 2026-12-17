# Cách chấm lần 3: gộp 3 bản đã học

Ghi tối 17/12/2026, **trước khi chạy bất kỳ lượt nào trên bộ xe 51–70**. Lúc này đã biết kết quả lần 1 (bộ 21–30) và lần 2 (bộ 31–50).

- **Vì sao thử:** ở lần 2, cùng một loại mô hình nhưng 3 lần học lệch nhau nhiều (P3-nối: 131 / 125 / 148 s).
- **Cách gộp:** ở mỗi lượt quyết định, cả 3 bản (1701–1703) cùng chấm điểm từng pha; lấy **trung bình cộng** 3 điểm rồi chọn pha hợp lệ cao nhất. Không học lại, không có tham số nào để chỉnh. Mỗi bản dùng đúng lượt đã chọn trong `hoc/chon.json`.
- **Áp dụng như nhau cho cả 6 loại mô hình:** P3-nối, P3-MPLight, G2P-MPLight, G2P-nối, MPLight, G2P-MPLight gốc (không giới hạn 120 s).
- **Bộ xe chấm:** 51–70, sinh bằng `traffic.py`, chưa dùng ở đâu. Cố định 20 bộ, không chạy thêm sau khi xem kết quả.
- **Đối chứng trên cùng bộ xe:** 3 bản P3-nối riêng lẻ (lấy trung bình), và các luật `fixed`, `g2p+120`, `mp+120`, `p3-15+120`.
- **Chỉ số chính:** thời gian chờ trung bình mọi xe, chênh theo từng bộ xe, khoảng tin cậy 95%.
- **So chính:** (1) P3-nối gộp với trung bình 3 bản P3-nối riêng lẻ; (2) P3-nối gộp với G2P-MPLight gộp. **So phụ:** P3-nối gộp với các mô hình gộp khác và các luật.
- **Dùng cho slide:** chỉ khi phép so (1) kết luận được là gộp tốt hơn. Khi đó mọi số 17 nút trên slide lấy từ lần 3, kể cả của đối thủ. Nếu không, slide giữ số lần 2.
- **Báo cáo đủ** mọi phép so trong README dù kết quả thế nào. Chưa hiệu chỉnh cho việc so nhiều cặp.
- **Kiểm tra trước khi chấm:** gộp 3 bản giống hệt nhau phải ra đúng kết quả cũ của bản đó trên bộ 31.
