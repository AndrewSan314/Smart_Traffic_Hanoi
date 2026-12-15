# Điều khiển đèn giao thông cho dòng xe máy Hà Nội

Bài tập lớn môn Nhập môn Trí tuệ nhân tạo, học kỳ 2026.1, Đại học Bách khoa Hà Nội.

Nhóm cài đặt thuật toán **G2P** ([Liao và cộng sự, 2025](https://arxiv.org/abs/2503.20205)), thử trên một khu 5 nút đèn ở **phường Cầu Giấy**, rồi cải tiến cho dòng xe mà hơn 80% là xe máy.

📄 **[Xem slide](slides/main.pdf)** · 🧪 [Thiết kế thí nghiệm](docs/experiment-design.md) · 🗂️ [Nguồn dữ liệu](data/README.md)

![Khu thử nghiệm](slides/images/ward-map.png)

Nút 1 (đỏ) là Trần Thái Tông – Duy Tân, nơi duy nhất có số đếm thật. Tên các nút còn lại ở [network/README.md](network/README.md).

## Tiến độ

| Phần | Trạng thái |
|---|---|
| Mạng đường, số đếm và lịch đèn nút 1 | Xong |
| So sánh sơ bộ các luật tại nút 1 | Xong, xem bên dưới |
| Hiệu chỉnh để mô phỏng chịu được 100% lưu lượng | Đang làm |
| Đối chiếu G2P với số liệu trong paper | Chưa |
| MPLight, G2P-MPLight, SCMP | Chưa |
| Thuật toán đề xuất và ablation E1–E4 | Chưa |
| Cả khu 5 nút | Chưa |

## Kết quả sơ bộ tại nút 1

Thời gian chờ trung bình (giây/xe), 40% lưu lượng khảo sát, 3 seed:

| Điều khiển | Lịch 3 pha (khảo sát) | Lịch 2 pha |
|---|---:|---:|
| Cố định | 143,3 | 21,6 |
| Actuated | 143,8 | 20,9 |
| Max-Pressure | **75,9** | **6,1** |
| G2P, đếm như code tác giả | 140,9 | 10,5 |
| G2P, chỉ đếm xe đứng | 78,1 | 6,1 |

- G2P đếm như code tác giả chờ gần gấp đôi Max-Pressure. Nếu chỉ đếm xe đang đứng thì hai cách gần như trùng nhau.
- Cách chia pha ảnh hưởng nhiều hơn việc đổi thuật toán. Lịch 2 pha buộc xe rẽ trái tự nhường đường, nên chưa thể kết luận là nên dùng ngoài thực tế.

**Chưa dùng các số này làm kết luận.** Mô phỏng chưa hiệu chỉnh: ở 100% số đếm, đèn cố định chỉ đưa được 50% (3 pha) đến 76% (2 pha) số xe tới đích trong 40 phút. Bảng đầy đủ: [results/README.md](results/README.md).

## Chạy thử

Cần Python 3.12 và [uv](https://docs.astral.sh/uv/). SUMO được cài kèm, không phải cài riêng.

```bash
uv sync
uv run pytest                                           # kiểm tra dữ liệu và luật điều khiển
uv run python -m simulation.run --seeds 1 --scale 0.25 --output results/thu.jsonl  # chạy nhanh
uv run python -m simulation.run                         # chạy lại bảng trên, khoảng 10 phút
uv run python -m simulation.summarize results/junction1.jsonl
```

## Cấu trúc

```text
data/         Số đếm, lịch đèn, vị trí đèn, ranh giới phường và nguồn của từng file
network/      Mạng đường SUMO của khu 5 nút
simulation/   Mô phỏng nút 1
  junction.py     đường vào/ra, pha đèn, giới hạn an toàn
  demand.py       sinh dòng xe từ số đếm
  controllers.py  các luật điều khiển đèn
  run.py          chạy so sánh
  summarize.py    in bảng kết quả
results/      Kết quả thô và bảng tổng hợp
tests/        Kiểm tra dữ liệu, hướng đi, luật chọn pha
docs/         Thiết kế thí nghiệm, kiểm tra quy trình RL
slides/       Slide LaTeX theo mẫu Bách khoa
```

## Nguồn sử dụng

- Số đếm xe: N. V. Bích và cộng sự, *JSTCE – HUCE* 19(2), 2025 (CC BY-NC-ND 4.0).
- Bản đồ: © OpenStreetMap contributors, ODbL.
- Mẫu slide: HUST Beamer Theme của FRC – FaMI Rebel Club.
- Nhóm viết lại G2P từ công thức trong paper. Code của tác giả chỉ dùng để đối chiếu cách đếm xe, không nằm trong repo.
