# Khu rộng trong SUMO

Mở: `khu-rong.sumocfg` bằng sumo-gui, hoặc `python chay.py 11 gui`. Chạy không hình: `python chay.py <seed>`.
Dựng lại: `python build.py` (mạng), `python traffic.py <seed>` (xe, seed 11–15), rồi `python signals.py khu-rong.net.xml xe-11.rou.xml xe-12.rou.xml xe-13.rou.xml` (lịch đèn).

| Phần | Nguồn |
|---|---|
| Đường, làn | OSM tháng 10/2026; nút 1, 2 nhóm đã đối chiếu số làn |
| Vị trí đèn (17 nút) | OSM 13/12/2026; nút 17 từ OSM tháng 10 |
| Nút 1: số xe từng hướng, loại xe, lịch đèn 142 s | Khảo sát HUCE 2025, xe nhân 72% như mô phỏng v2 |
| Lịch đèn 16 nút còn lại | **Giả định**: chia xanh theo lượng xe của từng nhánh (công thức Webster), chu kỳ 60–120 s |
| Lượng xe từ rìa khu, sức chứa đường (`INFLOW`, `LANE`, `TURN`, `TIGHT` trong traffic.py) | **Giả định** |
| 90% xe rẽ phải ở nút 1 đi nhánh tắt | **Giả định** |
| 25% xe của nhánh Trần Thái Tông phía bắc nút 1 bắt đầu hoặc kết thúc ngay trên phố này (`LOCAL`) | **Giả định** |
| Số làn được rẽ ở vòng xuyến, Mai Dịch và vài chỗ SUMO chỉ đoán 1 làn (`LANES_USED` trong build.py) | **Suy ra** |
| Nối qua dải phân cách ở nút 18, 200 m đường thẳng thêm ở 15 cửa vào bị bản đồ cắt quá ngắn | **Suy ra / thêm vào** |

## Kiểm tra (xe vào trong 15 phút đầu, chạy 30 phút, lịch đèn cố định)

| Bộ xe | Tổng xe | Tới nơi sau 30 phút | Bị SUMO nhấc khỏi chỗ kẹt | Chờ trung bình |
|---|---|---|---|---|
| 11 | 6.588 | 95,7% | 7 | 180 s |
| 12 | 6.527 | 94,7% | 6 | 187 s |
| 13 | 6.547 | 95,9% | 5 | 169 s |
| 14 (không dùng để đặt lịch đèn) | 6.581 | 93,8% | 7 | 179 s |
| 15 (không dùng để đặt lịch đèn) | 6.536 | 90,9% | 11 | 196 s |

- Trước khi chỉnh: 16–47 xe bị nhấc, 69–77% xe tới nơi.
- Chạy tiếp bộ 11 và 15: mạng trống hẳn trước giây 2.400, không kẹt cứng.
- 12 hướng của nút 1 khớp số khảo sát × 72%, lệch dưới 1 xe.
- Còn lỗi: mỗi lần chạy có 3–8 xe dừng hẳn ở cuối đường rẽ trái giữa nút 5 dù phía trước trống, rồi bị nhấc sau 300 s.
- Chỉ nút 1 có số xe thật, nên kết quả ở 16 nút kia chỉ là kịch bản giả định.

## So sánh cách điều khiển và học tăng cường (17/12/2026)

Cách chấm ghi trước khi chạy: `CACH-CHAM.md`. Bảng đầy đủ: `KET-QUA.md` (tạo lại bằng `bang.py`).
Bộ xe: 101–112 để học, 201–204 để chọn lượt 24 hoặc 36, 21–30 để chấm. Mỗi mô hình học 3 lần (1701–1703), 36 lượt.

| Cách | Chờ trung bình 10 bộ xe (s) |
|---|---|
| Đèn cố định | 188,4 |
| Luật G2P / Max-Pressure / P3, đều có giới hạn 120 s | 156,9 / 152,1 / 149,5 |
| G2P-MPLight / G2P-nối, có giới hạn 120 s | 134,5 / 134,5 |
| P3-MPLight / **P3-nối**, có giới hạn 120 s | 124,0 / **121,2** |

- P3-nối tốt hơn đèn cố định 67,1 s (10/10) và tốt hơn G2P-nối 13,2 s (9/10, khoảng 95% từ 3,7 đến 22,7).
- Đợt bổ sung, chạy sau khi đã có kết quả đợt chính: G2P-MPLight gốc (không có giới hạn 120 s) chờ 137,8 s; P3-nối ít hơn 16,6 s (8/10, khoảng 95% từ 7,9 đến 25,2). P3-nối thêm cách học ổn định kiểu FGLight chờ 126,6 s, so với P3-nối là +5,4 s (từ −7,2 đến +18,0), chưa kết luận được.
- Chưa kết luận được: luật P3 so với luật G2P hay Max-Pressure; P3-MPLight so với G2P-MPLight; nối nút so với không nối.
- Khoảng tin cậy tính theo 10 bộ xe sau khi lấy trung bình 3 lần học, chưa hiệu chỉnh cho việc so nhiều cặp.
- Giữa chừng máy hết ổ đĩa làm hỏng tệp tạm. Mọi mô hình được học tiếp từ lượt đã lưu gần nhất (25–28), không học lại từ đầu và không bỏ lần học nào.

## Chạy lại

Tệp xe (`xe-*.rou.xml`, mỗi tệp 7 MB) không nằm trong repo. Tạo lại trước khi chạy, mã SHA-256 phải khớp mục `route` trong từng tệp kết quả ở `so-sanh/chinh/`:

```bash
uv run python experiments/khu-rong/traffic.py 11     # làm tương tự cho 12, 13 (lịch đèn) và 21–30 (chấm)
uv run python experiments/khu-rong/so.py 6 fixed,g2p+120,mp+120,p3-15+120 21,22,23,24,25,26,27,28,29,30
uv run --extra hoc python experiments/khu-rong/hoc.py test 6      # chấm lại mô hình đã học trong hoc/
uv run python experiments/khu-rong/bang.py                        # in bảng, ghi KET-QUA.md
```

`so.py` và `hoc.py` bỏ qua lượt đã có kết quả. Muốn chạy lại lượt nào thì xoá tệp tương ứng trong `so-sanh/`.
Huấn luyện từ đầu (`hoc.py train 6`) cần thêm bộ xe 101–112, 201–204 và mất vài giờ.
