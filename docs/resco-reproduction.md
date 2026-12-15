# Kiểm tra quy trình RL trên benchmark RESCO

Trước khi làm trên mạng Hà Nội, nhóm chạy lại một kết quả đã công bố để chắc quy trình huấn luyện không sai. Benchmark: [RESCO](https://github.com/Pi-Star-Lab/RESCO) (Ault & Sharon, NeurIPS 2021), bản `f1ed9a1`, GPL-3.0. Repo này không chứa code RESCO.

## IDQN trên Cologne 8

100 episode, khoảng 69 phút, RTX 4050, 1 seed.

| | Độ trễ trung bình (giây) |
|---|---:|
| Episode 1 (gần như ngẫu nhiên) | 259,2 |
| 10 episode cuối, trung vị | **22,2** |
| 10 episode cuối, trung bình | 27,0 |
| Paper | 22,06 |

![Đường cong học](images/idqn-cologne8-curve.png)

Trung bình cao hơn trung vị vì có hai lần nhảy vọt ở episode 95 và 99, tức là chính sách chưa thật ổn định.

## Lỗi Max-Pressure đã gặp

Bản Max-Pressure trong RESCO v2 làm kẹt cứng Cologne 8 (462 giây, đèn cố định là 73 giây). Ở bản đồ này đi thẳng và rẽ trái dùng chung một làn, nên hai hướng có áp lực bằng nhau. Đèn cứ chọn pha rẽ trái, trong khi xe đi thẳng đứng đầu chặn cả làn.

Cách sửa: tính áp lực theo từng pha xanh thật và giữ mỗi pha ít nhất 20 giây. Kết quả còn 30 giây. Trên Ingolstadt 21, bản sửa hết kẹt nhưng vẫn kém đèn cố định (126 so với 108 giây), nên **chưa** tái lập được paper ở bản đồ này.

Bài học cho nút 1: làn dùng chung thẳng và trái phải được kiểm tra riêng.
