# Kết quả P4 ở nút 1

Cách thử và quy tắc chọn ghi trước: CACH-THU-P4.md. P4 được chỉnh trên bộ xe 1201–1210 (28 bản thử đủ 10 bộ), rồi khóa và chấm một lần trên 20 bộ xe mới 3001–3020.

## Mức xe chính (72% khảo sát)

| Cách | Chờ TB (s) | P95 (s) | Tới đích | A→D | C→A | A→B | P4 trừ nó (s) | Khoảng 95% | P4 thắng |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **P4** | 36.6 | 208 | 100.0% | 234 | 161 | 17 |  |  |  |
| P3 | 40.4 | 220 | 99.5% | 220 | 168 | 25 | -3.8 (-9%) | -6.4 đến -1.1 | 17/20 |
| Max-Pressure | 47.0 | 200 | 98.4% | 218 | 132 | 61 | -10.4 (-22%) | -13.0 đến -7.8 | 19/20 |
| G2P | 57.2 | 357 | 96.2% | 487 | 208 | 8 | -20.6 (-36%) | -22.8 đến -18.4 | 20/20 |
| Đèn cố định (Webster) | 72.2 | 320 | 96.8% | 270 | 267 | 67 | -35.6 (-49%) | -39.1 đến -32.1 | 20/20 |

## Nhiều hơn 30% xe

| Cách | Chờ TB (s) | P95 (s) | Tới đích | A→D | C→A | A→B | P4 trừ nó (s) | Khoảng 95% | P4 thắng |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **P4** | 78.4 | 390 | 95.0% | 417 | 317 | 59 |  |  |  |
| G2P | 79.0 | 474 | 93.9% | 630 | 242 | 21 | -0.5 (-1%) | -2.9 đến +1.8 | 10/20 |
| P3 | 82.2 | 378 | 93.7% | 439 | 280 | 74 | -3.7 (-5%) | -7.5 đến +0.1 | 11/20 |
| Max-Pressure | 115.7 | 395 | 87.2% | 358 | 182 | 221 | -37.3 (-32%) | -42.5 đến -32.0 | 20/20 |
| Đèn cố định (Webster) | 154.7 | 464 | 88.0% | 370 | 409 | 235 | -76.2 (-49%) | -80.7 đến -71.7 | 20/20 |

## Đọc kết quả

- **Phép so chính:** ở mức xe chính, P4 chờ ít hơn P3 và cả khoảng 95% nằm dưới 0, nên kết luận được là tốt hơn.
- Khi nhiều hơn 30% xe, P4 chưa phân biệt được với P3 hay G2P; vẫn tốt hơn Max-Pressure và đèn cố định.
- P4 đổi pha ít hơn P3 (trung bình 43,5 so với 65,3 lần mỗi lượt) nên mất ít thời gian chuyển đèn hơn.
- P4 **không chữa được** chỗ hai hướng A→D và C→A phải chờ lâu: A→D vẫn khoảng 234 s (P3: 220 s). Xe B→C chờ lâu hơn (79 so với 44 s).
- P95 thấp hơn P3 khoảng 12 s nhưng chưa kết luận được (từ −26,8 đến +2,9).
- P4 cần biết vị trí và hướng rẽ của từng xe trong khoảng 250 m. P3 chỉ cần đếm xe đứng chờ theo hướng và tỷ lệ xe máy theo làn.
- Ý ban đầu "nhớ xe còn sót từ lượt xanh trước" đã thử (mã m) và không hơn P3 rõ rệt.
