# Mạng đường khu phường Cầu Giấy

`cau_giay.net.xml` là mạng SUMO 1.28 đổi từ OpenStreetMap bằng `netconvert`: khoảng 1,2 × 1,2 km, 1.024 đoạn đường, 5 nút đèn.

| Nút | Vị trí |
|---|---|
| **1** | Trần Thái Tông – Duy Tân (có số đếm thật) |
| 2 | Nguyễn Hữu An – Tôn Thất Thuyết |
| 3 | Thành Thái – Dương Đình Nghệ kéo dài |
| 4 | Hoàng Quán Chi – Phạm Văn Bạch |
| 5 | Dương Đình Nghệ – Phạm Văn Bạch – Trung Kính (giáp ranh phường Yên Hòa) |

Đèn lấy theo OSM, không dùng chức năng tự đoán đèn của SUMO. Cả 5 nút cách đèn trên OSM không quá 20 m.

**Chưa đúng với thực tế:**
- Làn rộng 3,2 m, trong khi khảo sát nút 1 ghi 3,5 m.
- Đường Thành Thái phía trước nút 1 chỉ có 1 làn trong OSM; tại vạch dừng có 2 làn.
- Lịch đèn ở nút 2–5 là giả định.

Mở xem bằng: `uv run sumo-gui -n network/cau_giay.net.xml`

© OpenStreetMap contributors, ODbL.
