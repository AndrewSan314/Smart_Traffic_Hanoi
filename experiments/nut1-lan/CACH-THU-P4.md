# Cách thử P4 ở nút 1

Ghi tối 17/12/2026, trước khi chạy lượt nào của P4.

**Điểm yếu cần sửa (đã tính lại từ 20 bộ xe 2001–2020):** với P3, hai hướng A→D và C→A chỉ chiếm 12,3% số xe nhưng gánh 57,1% thời gian chờ và 94,2% nhóm 5% xe chờ lâu nhất.

**Giữ nguyên của P3:** sức thoát theo tỷ lệ xe máy, số làn hiệu dụng, 5 giây mất khi đổi pha, tầm nhìn 15 s. Chỉ đổi cách đếm xe `q` của từng hướng. Các ý thử:

| Mã | Ý | Mức thử |
|---|---|---|
| m | Nhớ xe còn sót từ lượt xanh trước: q + β·min(còn sót, q) | 25, 50, 100% |
| w | Tăng điểm theo thời gian hướng đó chưa được xanh, đầy ở 120 s | 50, 100% |
| a | Pha đang xanh: đếm cả xe đang chạy sẽ tới vạch trong T giây | 5, 10 s |
| x | Như a nhưng cho mọi pha | 10 s |
| b | Xe bị ô tô khác hướng chặn phía trước trong cùng làn chỉ tính ρ phần | 0, 50% |

**Bước 1, phát triển:** bộ xe 1201–1210 (đã dùng để chọn P3), mức xe chính `base~s90`. Thử từng ý riêng, rồi ghép các ý tốt nhất; ghi lại mọi bản đã thử. Những bản khá nhất thử thêm mức đông xe `load130~s90`.

**Chọn 1 bản duy nhất:** chờ trung bình ở mức chính thấp nhất, trong số bản có P95 ở mức chính không cao hơn P3 và chờ trung bình khi đông xe không cao hơn P3. Không có bản nào đạt thì dừng, báo là không cải thiện được.

**Bước 2, xác nhận:** 20 bộ xe mới 3001–3020, chưa dùng ở đâu, số bộ cố định; mức chính và mức đông xe; P4 với P3, G2P, Max-Pressure, đèn cố định. Phép so chính: P4 trừ P3, chờ trung bình mọi xe, mức chính, khoảng tin cậy 95% theo từng bộ xe. Chỉ nói P4 tốt hơn nếu cả khoảng nằm dưới 0. Không sửa P4 sau khi xem bước 2. Bộ 1301–1320 vẫn đóng.

**Kiểm tra code:** bản P4 tắt hết các ý phải ra đúng kết quả P3 cũ.

## Bổ sung sau vòng 1 (ghi trước khi chạy vòng 2)

Vòng 1 trên 1201–1210: các ý m, w, a, x, b đều không hơn P3 rõ rệt (tốt nhất a5 −2,0 s [−5,1; +1,1], m25 −1,2 s [−3,3; +0,8]). Đầy đủ ở `python ket_qua_p4.py thu`.

**Vòng 2, mã k (kế hoạch):** mỗi lượt quyết định, liệt kê các kế hoạch "giữ pha này d0 giây, rồi pha p1 trong d1 giây, rồi pha p2", ước tính tổng thời gian chờ trong H giây tới, rồi làm bước đầu của kế hoạch tốt nhất và tính lại sau 5 giây. Ước tính theo từng làn: xe ra lần lượt, ô tô chưa được xanh thì chặn ô tô sau nó, xe máy lách được. Thời gian mỗi xe qua vạch lấy từ đường sức thoát đã đo của P3 (1/μ theo tỷ lệ xe máy gần như thẳng, suy ra ô tô 2,1 s, xe máy 0,5 s), không đo thêm.
Tham số thử: H = 45, 60, 90 s; n = hệ số chậm của xe rẽ trái phải nhường (100, 150, 200%); u = trọng số cho xe đã chờ lâu (0, 50, 100% sau 120 s). Cách chọn và bước xác nhận giữ nguyên như trên.

Chạy thử 1 bộ xe (1201): kế hoạch thuần k45/k60/k90 chờ 62 s, kém P3 (41 s), vì nó chỉ lo phần xe kịp qua trong H giây, bỏ đói hướng rẽ trái. Thêm tham số z = giá của xe còn sót cuối kế hoạch (mỗi hướng của mỗi làn: số xe × thời gian xả / 2 / 0,33; nhân z%).

Soi dự đoán trên bộ 1201: mô hình đoán 307 xe A→D qua được trong 5 s giữ xanh, thực tế 24; C→A đoán 284, thực tế 123. Sửa mô hình: xe máy đang chờ cũng chiếm chỗ (bề ngang v% làn, ô tô 70%), xe máy sau chỉ lách được khi còn chỗ, ô tô sau không vượt được ai. Thêm tham số v (30, 50, 100).

Thử 18 mức trên 1201–1203: H dài (80) và z>0 kém; tốt nhất H=45, u=200 (36,6 s so với P3 41,9 s). Từ đây bỏ z, chạy quanh mức đó trên đủ 10 bộ 1201–1210.

Đủ 10 bộ 1201–1210: k30u200 37,2 s, k45u200 37,6 s, P3 41,4 s; các mức lân cận đều thấp hơn P3. Vòng cuối: k20, k25, u100, u300, n150, v30, v100 quanh k30u200; sau đó 3 bản tốt nhất ở mức chính thử mức đông xe rồi chốt theo quy tắc chọn ở trên.

Mức đông xe, 1201–1210: k25u200 +1,0 s, k30u200 +2,3 s, k30u300 +3,6 s so với P3 (đều trong sai số), chưa đạt điều kiện 'không cao hơn P3'. Thử tiếp các bản đã có số ở mức chính, thấp hơn P3: k45u200, k45n150u200, k45u100, k30u100, k20u200.

8 bản đã thử ở mức đông xe đều không đạt (tốt nhất k25u200 +1,0 s). Giả thuyết: mô hình chỉ thấy xe trong tầm 254 m, bỏ qua xe sẽ tới thêm nên coi nhẹ hướng đi thẳng đông xe. Thêm tham số r: giả định dòng xe tới trong H giây tới giống r giây vừa qua (phát lại đúng các xe đã thấy xuất hiện). Thử r=120 với k25, k30, k45 u200 ở cả hai mức xe.

r120 không giúp (đông xe +2,4 đến +3,1 s). Soi hàng xe: mức chính hiếm khi quá 250 xe đứng chờ quanh nút, mức đông thường 300–450, lúc đó hàng dài quá tầm nhìn 254 m nên kế hoạch thiếu thông tin. Vòng chót: h = khi tổng xe đứng chờ vượt ngưỡng thì trả quyền về P3, còn lại tìm kế hoạch. Thử h200, h250, h300 trên k25u200 và h250 trên k30u200. Sau vòng này dừng chỉnh dù kết quả thế nào.

## Chốt (trước khi sinh bộ xe 3001–3020)

Theo quy tắc chọn, bản cuối là `p4-k25n200v50u200h300`: nhìn trước 25 s, xe chờ càng lâu càng nặng điểm (tới gấp khoảng 2,7 lần), khi quanh nút có quá 300 xe đứng chờ thì trả quyền về P3. Không chỉnh nữa. Chấm xác nhận: 20 bộ 3001–3020, `base~s90` và `load130~s90`, so với p3-15, g2p, mp, webster.
