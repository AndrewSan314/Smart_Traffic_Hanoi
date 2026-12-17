# Điều khiển đèn giao thông cho dòng xe máy Hà Nội

Bài tập lớn môn Nhập môn Trí tuệ nhân tạo, học kỳ 2026.1, Đại học Bách khoa Hà Nội.

Nhóm chạy lại thuật toán **G2P** ([Liao và cộng sự, 2025](https://arxiv.org/abs/2503.20205)), đưa vào dòng xe Hà Nội, tìm chỗ nó kém đi, rồi cải tiến thành **P3**. P3 được dùng theo hai cách: luật chọn đèn trực tiếp và đầu vào cho mô hình học tăng cường.

![Demo 17 nút: đèn cố định bên trái, P3-nối bên phải](docs/images/demo-17-nut.png)

## Kết quả

Thời gian chờ trung bình mỗi xe, đơn vị giây. Bộ xe dùng để chấm không được dùng để chỉnh luật hay huấn luyện.

**Chạy lại bài báo** (CityFlow, Jinan 1, thời gian đi lại): G2P 353,10 so với 353,10 trong bài báo; G2P-MPLight 282,92 so với 282,63.

**Nút 1, Trần Thái Tông – Duy Tân** (72% số xe khảo sát, 20 bộ xe)

| Lượng xe | P3 | G2P | Max-Pressure | Đèn cố định |
|---|---:|---:|---:|---:|
| Ít hơn 30% | **15,1** | 47,3 | 16,2 | 36,2 |
| Mức chính | **40,6** | 56,9 | 46,0 | 75,8 |
| Nhiều hơn 30% | 80,7 | 78,1 | 113,9 | 152,8 |

- Ở mức chính, P3 giảm 29% thời gian chờ so với G2P, tốt hơn ở cả 20/20 bộ xe.
- Khi nhiều hơn 30% xe, P3 và G2P chưa phân biệt được (chênh +2,6 giây, khoảng tin cậy 95% từ −0,6 đến +5,9).

![Demo nút 1: G2P bên trái, P3 bên phải](docs/images/demo-nut-1.png)

**Cả khu 17 nút đèn quanh Cầu Giấy** (kịch bản giả định, 10 bộ xe)

| Cách điều khiển | Chờ TB |
|---|---:|
| Đèn cố định | 188,4 |
| Luật G2P / Max-Pressure / P3 (có giới hạn 120 giây) | 156,9 / 152,1 / 149,5 |
| G2P-MPLight gốc (không có giới hạn 120 giây) | 137,8 |
| G2P-MPLight / G2P-nối (có giới hạn 120 giây) | 134,5 / 134,5 |
| P3-MPLight (có giới hạn 120 giây) | 124,0 |
| **P3-nối** (có giới hạn 120 giây) | **121,2** |

- P3-nối giảm 36% so với đèn cố định, tốt hơn ở 10/10 bộ xe. So với G2P-MPLight gốc: giảm 12%, tốt hơn ở 8/10 bộ xe.
- Chỉ thay cách tính áp lực G2P bằng P3 trong mô hình có nối nút: giảm 13,2 giây (từ 3,7 đến 22,7).
- "Giới hạn 120 giây": hàng xe đứng chờ quá 120 giây phải được xanh ở lượt quyết định kế tiếp.

Bảng đầy đủ: [nút 1](experiments/nut1-lan/KET-QUA.md), [17 nút](experiments/khu-rong/KET-QUA.md).

### Giới hạn

- Toàn bộ là mô phỏng. Chỉ nút 1 có số đếm xe thật; lượng xe và lịch đèn của 16 nút còn lại là giả định.
- Trên 17 nút, chưa đủ để kết luận **luật** P3 hơn luật G2P hay Max-Pressure, hay việc nối nút tự nó có lợi.
- Khoảng tin cậy tính theo bộ xe, chưa hiệu chỉnh cho việc so nhiều cặp. Mỗi mô hình học 3 lần, 36 lượt.
- G2P-MPLight trên khu Cầu Giấy là bản nhóm tự cài. Bài báo không nêu siêu tham số nên nhóm tự chọn.

## Demo

Tải tệp về rồi mở bằng Edge hoặc Chrome, không cần mạng hay cài đặt:

- [Nút 1: G2P và P3](demo/phat-lai/nut-1.html)
- [17 nút: đèn cố định và P3-nối](demo/phat-lai/17-nut-hoc.html)

## Chạy thử

Cần Windows, Python 3.12 và [uv](https://docs.astral.sh/uv/). SUMO 1.28 được cài kèm.

```bash
uv sync
uv run pytest                                      # tính lại các số chính từ kết quả thô
uv run python experiments/nut1-lan/bang.py         # bảng nút 1
uv run python experiments/khu-rong/bang.py         # bảng 17 nút
uv run python experiments/nut1-lan/moi.py 6 7      # mô phỏng lại 7 lượt đầu của nút 1 bằng 6 tiến trình
```

Chạy lại phần 17 nút và phần học: [experiments/khu-rong/README.md](experiments/khu-rong/README.md).

## Cấu trúc

```text
experiments/nut1-lan/    Nút 1: chạy 7 cách điều khiển, kết quả 420 lượt
experiments/khu-rong/    17 nút: mạng đường, sinh xe, luật, học tăng cường, mô hình đã học, kết quả
experiments/cau-giay-v2/ Đầu vào đã chốt: mạng nút 1, cấu hình mô phỏng, tốc độ xe thoát
cau_giay_v2/             P3 (policy.py), vòng mô phỏng và cách đo
cau_giay_bench/          G2P, Max-Pressure, SCMP, cảm biến, đồng hồ đèn, mạng FRAP
district_traffic/, configs/  Kích thước và tốc độ từng loại xe
demo/phat-lai/           Demo phát lại và code dựng demo
data/                    Số đếm, lịch đèn, vị trí đèn và nguồn của từng tệp
docs/                    Thiết kế thí nghiệm, kiểm tra quy trình học
tests/                   Kiểm tra dữ liệu, luật và số liệu
simulation/, network/, results/, slides/   Bản thử đầu ngày 16/12 trên 5 nút, đã được thay bằng phần trên
```

## Nguồn sử dụng

- Số đếm xe: N. V. Bích và cộng sự, *JSTCE – HUCE* 19(2), 2025 (CC BY-NC-ND 4.0).
- Bản đồ: © OpenStreetMap contributors, ODbL.
- Nhóm viết lại G2P từ công thức trong bài báo. Code của tác giả chỉ dùng để chạy lại kết quả trên CityFlow và đối chiếu cách đếm xe, không nằm trong repo.
- Ý tưởng cho phần học: MPLight, FRAP, CoLight và FGLight. Nhóm tự cài, không chép code.
