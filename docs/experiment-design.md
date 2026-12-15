# Thiết kế thí nghiệm

## Câu hỏi

G2P có thêm đặc điểm dòng xe máy và thời gian mất khi đổi pha có tốt hơn các baseline mạnh tại phường Cầu Giấy không?

## Thuật toán đề xuất

Paper G2P tính áp lực của một hướng đi là `P = min(Q_vào, β) − Q_ra`, với β là số xe trong tầm. Nhóm đề xuất thay β:

`β = μ(tỷ lệ loại xe) × (Δt − thời gian mất nếu phải đổi pha)`

- μ: số xe thoát mỗi giây xanh, đo theo tỷ lệ xe máy.
- Thời gian mất: 5 giây nếu đổi pha (vàng 3, đỏ 2), bằng 0 nếu giữ pha.

Công thức đã thay đổi nên không kế thừa chứng minh ổn định của paper.

## Baseline

Đèn cố định theo khảo sát, đèn cố định tính theo Webster, actuated, Max-Pressure, G2P như code tác giả, G2P chỉ đếm xe đứng, SCMP, MPLight, G2P-MPLight.

## Ablation

| | Xe máy | Đổi pha |
|---|:---:|:---:|
| E1: G2P gốc | | |
| E2 | ✓ | |
| E3 | | ✓ |
| E4: đề xuất đầy đủ | ✓ | ✓ |

## Hai mức thử nghiệm

1. **Nút 1**, dùng số đếm thật, để kiểm tra công thức.
2. **Cả khu 5 nút**, là kết quả chính: cả khu có thông hơn không, hay chỉ dồn xe sang nút khác? Lưu lượng khớp nút 1, các nút khác theo nhiều kịch bản.

## Số đo

Thời gian đi lại, thời gian chờ trung bình và P95, độ dài hàng chờ, số xe tới đích, số lần đổi pha, thời gian mất do vàng và đỏ. Thời gian chờ phải tách **riêng xe máy, ô tô và từng hướng đi**. Trung bình chung giảm mà một nhóm phải chờ lâu hơn hẳn thì chưa coi là giải quyết được.

## Quy tắc

- Seed tách riêng: train 101–112, chọn tham số 201–205, test 301–310. Test chỉ mở một lần, sau khi khóa code.
- Mọi thuật toán dùng cùng dòng xe, cùng mạng, cùng giới hạn đèn (xanh 10–60 giây, vàng 3, đỏ 2).
- Khóa cấu hình mô phỏng trước khi so sánh thuật toán.
- Thời gian chờ tính cả xe chưa vào được mạng và xe chưa tới đích. Không teleport, không xóa xe kẹt.
- Đề xuất được coi là tốt hơn khi thắng **baseline mạnh nhất**, với khoảng tin cậy 95% theo cặp seed không chứa 0.
