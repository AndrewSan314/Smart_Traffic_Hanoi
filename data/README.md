# Dữ liệu

| File | Nội dung | Nguồn | Loại |
|---|---|---|---|
| `junction1_counts.csv` | Số xe/giờ của 12 hướng, 5 loại xe tại nút 1 | Bảng 2, trang 5 của [Bích và cộng sự, HUCE 19(2), 2025](https://stce.huce.edu.vn/index.php/en/article/view/3315) | Đo thật |
| `review/huce_table2.csv` | Cùng bảng với `junction1_counts.csv`, để ở đường dẫn mà code trong `experiments/` đọc | Như trên | Đo thật |
| `junction1_source.json` | Trích dẫn, số làn, lịch đèn, lưu ý về nguồn | Cùng bài báo, trang 5 | Đo thật |
| `osm_signals.json` | Vị trí đèn tín hiệu trong và sát khu thử nghiệm | OpenStreetMap, 13/12/2026 | Cộng đồng vẽ |
| `signal_review.csv` | Kết quả duyệt từng nút có đèn hay không | Đối chiếu OSM và Street View | Nhóm kiểm tra |
| `ward_boundaries.json` | Ranh giới phường Cầu Giấy và phường Yên Hòa | OpenStreetMap, 15/12/2026 | Cộng đồng vẽ |

## Cần nhớ khi dùng

- Bài báo **không ghi ngày giờ khảo sát**, nên không gọi đây là số liệu giờ cao điểm.
- Bảng 3 của bài báo là kết quả mô phỏng VISSIM, không phải số đếm. Nhãn hướng ở bảng 3 không khớp bảng 2, nên chỉ dùng được số tổng (18.480 xe/giờ).
- Chỉ nút 1 có số đếm thật. Nút 2–5 chưa có.
- PDF gốc không nằm trong repo. Tải tại trang của tạp chí; SHA-256: `123f5e6971ab3251ccb63e97edb7098a5790ce60e3f8b3c2952ebda51a66dd2f`.

Bài báo HUCE theo giấy phép CC BY-NC-ND 4.0. Dữ liệu OpenStreetMap © OpenStreetMap contributors, giấy phép [ODbL](https://opendatacommons.org/licenses/odbl/).
