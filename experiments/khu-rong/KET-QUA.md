# Kết quả trên mạng rộng, 10 bộ xe 21–30

Cách chấm: CACH-CHAM.md. Kịch bản giả định, chỉ nút 1 có số xe thật.

| Luật | Chờ TB (s) | P95 (s) | Tới nơi | Chờ của xe qua nút 1 (s) | Xe bị nhấc | Nhánh bị bỏ quên lâu nhất (s) |
|---|---|---|---|---|---|---|
| rl-p3-lien+120 | 121.2 | 433 | 98.2% | 179.9 | 23 | 147 |
| rl-p3-mplight+120 | 124.0 | 425 | 98.1% | 184.3 | 20 | 143 |
| rl-p3-lien-on+120 | 126.6 | 463 | 97.0% | 187.2 | 23 | 170 |
| rl-g2p-lien+120 | 134.5 | 474 | 97.0% | 196.3 | 20 | 147 |
| rl-g2p-mplight+120 | 134.5 | 490 | 96.6% | 200.4 | 26 | 145 |
| rl-g2p-mplight | 137.8 | 508 | 96.9% | 205.2 | 45 | 1080 |
| P3 | 146.0 | 511 | 95.5% | 212.4 | 29 | 875 |
| Áp lực theo làn | 146.3 | 525 | 95.1% | 212.7 | 26 | 895 |
| Áp lực theo làn + giới hạn 120 s | 148.3 | 524 | 95.0% | 218.2 | 26 | 135 |
| Max-Pressure | 148.7 | 560 | 94.8% | 214.5 | 31 | 1100 |
| P3 + giới hạn 120 s | 149.5 | 537 | 95.0% | 220.2 | 26 | 150 |
| G2P + giới hạn 120 s, chỉ nút 1 | 150.6 | 543 | 96.0% | 221.6 | 17 | 150 |
| Max-Pressure + giới hạn 120 s, chỉ nút 1 | 150.9 | 495 | 95.9% | 222.0 | 22 | 175 |
| Max-Pressure + giới hạn 120 s | 152.1 | 565 | 94.3% | 219.7 | 24 | 180 |
| P3 + giới hạn 120 s, chỉ nút 1 | 153.1 | 544 | 96.2% | 223.6 | 25 | 140 |
| P2 (làn bằng nhau) | 153.5 | 571 | 94.3% | 221.8 | 34 | 1030 |
| SCMP + giới hạn 120 s | 156.6 | 573 | 94.3% | 224.8 | 25 | 150 |
| G2P + giới hạn 120 s | 156.9 | 638 | 94.1% | 227.0 | 30 | 155 |
| P2 (làn bằng nhau) + giới hạn 120 s | 157.1 | 557 | 93.5% | 227.6 | 27 | 155 |
| SCMP | 163.3 | 608 | 93.5% | 233.3 | 38 | 1045 |
| G2P | 163.4 | 660 | 92.6% | 236.3 | 44 | 995 |
| Lịch cố định, nút 1 chia theo Webster | 179.1 | 586 | 94.9% | 265.3 | 24 | 110 |
| Lịch cố định | 188.4 | 538 | 95.0% | 281.2 | 14 | 100 |

| So | Chênh chờ TB (s), âm là vế trái tốt hơn | Khoảng 95% | Thắng | Kết luận |
|---|---|---|---|---|
| P3 + giới hạn 120 s − G2P + giới hạn 120 s | -7.4 | -23.7 đến +8.8 | 7/10 | chưa kết luận được |
| P3 + giới hạn 120 s − Max-Pressure + giới hạn 120 s | -2.7 | -18.9 đến +13.6 | 6/10 | chưa kết luận được |
| P3 + giới hạn 120 s − Lịch cố định | -38.9 | -56.0 đến -21.8 | 10/10 | trái tốt hơn |
| P3 + giới hạn 120 s − SCMP + giới hạn 120 s | -7.1 | -21.9 đến +7.7 | 8/10 | chưa kết luận được |
| P3 + giới hạn 120 s − Áp lực theo làn + giới hạn 120 s | +1.2 | -14.9 đến +17.3 | 6/10 | chưa kết luận được |
| P3 + giới hạn 120 s − P2 (làn bằng nhau) + giới hạn 120 s | -7.7 | -24.4 đến +9.0 | 7/10 | chưa kết luận được |
| P3 + giới hạn 120 s − P3 | +3.5 | -6.7 đến +13.7 | 6/10 | chưa kết luận được |
| P3 + giới hạn 120 s − P3 + giới hạn 120 s, chỉ nút 1 | -3.6 | -32.4 đến +25.2 | 5/10 | chưa kết luận được |
| G2P + giới hạn 120 s − Lịch cố định | -31.5 | -49.8 đến -13.1 | 10/10 | trái tốt hơn |
| Max-Pressure + giới hạn 120 s − Lịch cố định | -36.2 | -43.8 đến -28.6 | 10/10 | trái tốt hơn |
| G2P + giới hạn 120 s − G2P | -6.5 | -31.8 đến +18.7 | 6/10 | chưa kết luận được |
| Max-Pressure + giới hạn 120 s − Max-Pressure | +3.4 | -10.5 đến +17.4 | 3/10 | chưa kết luận được |
| rl-p3-lien-on+120 − Lịch cố định | -61.7 | -77.6 đến -45.8 | 10/10 | trái tốt hơn |
| rl-p3-lien-on+120 − G2P + giới hạn 120 s | -30.2 | -51.9 đến -8.6 | 8/10 | trái tốt hơn |
| rl-p3-lien-on+120 − P3 + giới hạn 120 s | -22.8 | -41.6 đến -4.1 | 8/10 | trái tốt hơn |
| rl-p3-mplight+120 − Lịch cố định | -64.3 | -81.0 đến -47.6 | 10/10 | trái tốt hơn |
| rl-p3-mplight+120 − G2P + giới hạn 120 s | -32.9 | -50.0 đến -15.8 | 9/10 | trái tốt hơn |
| rl-p3-mplight+120 − P3 + giới hạn 120 s | -25.4 | -40.2 đến -10.7 | 8/10 | trái tốt hơn |
| rl-g2p-mplight+120 − Lịch cố định | -53.8 | -71.2 đến -36.5 | 10/10 | trái tốt hơn |
| rl-g2p-mplight+120 − G2P + giới hạn 120 s | -22.4 | -42.2 đến -2.6 | 8/10 | trái tốt hơn |
| rl-g2p-mplight+120 − P3 + giới hạn 120 s | -15.0 | -28.1 đến -1.8 | 8/10 | trái tốt hơn |
| rl-g2p-mplight − Lịch cố định | -50.6 | -62.6 đến -38.5 | 10/10 | trái tốt hơn |
| rl-g2p-mplight − G2P + giới hạn 120 s | -19.1 | -35.0 đến -3.2 | 8/10 | trái tốt hơn |
| rl-g2p-mplight − P3 + giới hạn 120 s | -11.7 | -27.6 đến +4.3 | 8/10 | chưa kết luận được |
| rl-p3-lien+120 − Lịch cố định | -67.1 | -77.7 đến -56.6 | 10/10 | trái tốt hơn |
| rl-p3-lien+120 − G2P + giới hạn 120 s | -35.6 | -51.0 đến -20.3 | 10/10 | trái tốt hơn |
| rl-p3-lien+120 − P3 + giới hạn 120 s | -28.2 | -40.5 đến -16.0 | 9/10 | trái tốt hơn |
| rl-g2p-lien+120 − Lịch cố định | -53.9 | -68.7 đến -39.1 | 10/10 | trái tốt hơn |
| rl-g2p-lien+120 − G2P + giới hạn 120 s | -22.4 | -43.3 đến -1.5 | 8/10 | trái tốt hơn |
| rl-g2p-lien+120 − P3 + giới hạn 120 s | -15.0 | -30.1 đến +0.1 | 9/10 | chưa kết luận được |
| rl-p3-lien+120 − rl-p3-mplight+120 | -2.8 | -15.1 đến +9.6 | 5/10 | chưa kết luận được |
| rl-g2p-lien+120 − rl-g2p-mplight+120 | -0.0 | -13.3 đến +13.2 | 6/10 | chưa kết luận được |
| rl-p3-mplight+120 − rl-g2p-mplight+120 | -10.5 | -23.7 đến +2.7 | 8/10 | chưa kết luận được |
| rl-p3-lien+120 − rl-g2p-lien+120 | -13.2 | -22.7 đến -3.7 | 9/10 | trái tốt hơn |
