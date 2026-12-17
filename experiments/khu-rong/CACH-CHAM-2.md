# Cách chấm lần 2: 20 bộ xe mới, thêm MPLight thường

Ghi sáng 17/12/2026, **trước khi chạy bất kỳ lượt nào trên bộ xe 31–50**. Lúc này đã biết kết quả trên bộ 21–30 với 3 lần học.

- **Bộ xe chấm:** 31–50, sinh bằng `traffic.py`, chưa từng dùng ở đâu. Cố định 20 bộ, không chạy thêm sau khi xem kết quả.
- **Số lần học:** cố định 3 (khởi tạo 1701–1703) cho mọi mô hình. Năm loại cũ dùng đúng bản đã có và đã chọn trong `hoc/chon.json`, không học lại; chỉ `mplight+120` học mới.
- **Mô hình:** `mplight+120` (MPLight thường, chỉ nhìn áp lực hàng xe, mới thêm), `g2p-mplight` (gốc, không giới hạn 120 s), `g2p-mplight+120`, `p3-mplight+120`, `g2p-lien+120`, `p3-lien+120`. Cùng mạng, cùng phần thưởng, cùng 36 lượt trên bộ 101–112. Chọn lượt 24 hoặc 36 trên bộ 201–204. Không chỉnh siêu tham số.
- **Luật:** `fixed`, `g2p+120`, `mp+120`, `p3-15+120`.
- **Chỉ số chính:** thời gian chờ trung bình mọi xe, chênh lệch theo từng bộ xe, khoảng tin cậy 95%, sau khi lấy trung bình 3 lần học.
- **So chính:** (1) P3-nối với đèn cố định, luật G2P, G2P-MPLight gốc, G2P-nối, MPLight; (2) P3-MPLight với G2P-MPLight và MPLight.
- **Kết quả lần này thay cho bộ 21–30 ở các số chính trong slide**, dù cao hay thấp hơn. Bộ 21–30 vẫn giữ và ghi là lần chấm 1.
- **Báo cáo đủ** mọi mô hình, mọi lần học và mọi phép so ở trên. Chưa hiệu chỉnh cho việc so nhiều cặp.

**Thay đổi lúc 13 giờ ngày 17/12/2026:** bản trước của tệp này định học 6 lần mỗi loại. Nhóm rút về 3 lần để kịp thời gian. Lúc đổi, các lần học 4–6 mới qua 1–2 trên 36 lượt và chưa có lượt nào chạy trên bộ xe 31–50, nên thay đổi này không dựa vào kết quả.
