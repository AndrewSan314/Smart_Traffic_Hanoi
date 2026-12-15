"""Nút 1: Trần Thái Tông – Duy Tân. Đường vào, đường ra, làn, pha đèn và giới hạn an toàn.

Nhánh: A = Trần Thái Tông từ Tôn Thất Thuyết, B = Trần Thái Tông từ phía bắc,
       C = Thành Thái (bài báo ghi "Thái Thanh"), D = Duy Tân.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NETWORK = ROOT / "network" / "cau_giay.net.xml"
COUNTS = ROOT / "data" / "junction1_counts.csv"
SIGNAL = "cluster_1221049343_1221053113_5719259322_5719259323_#4more"

# Các đoạn đường đi vào nút, theo đúng chiều xe chạy; đoạn cuối chạm vạch dừng.
ENTRY = {
    "A": ["116432102#0", "116432102#1", "116432102#2", "116432102#3", "116432102#4", "1241275766#0"],
    "B": ["157394825#3", "157394825#4", "157394825#5", "157394825#6", "157394825#7", "157394825#8",
          "157394825#9", "709816348#0"],
    "C": ["156898469#1", "156898469#2", "958138882#0", "958138882#1", "687669333", "1131469494#0"],
    "D": ["-1563958083#1", "-1563958083#0", "-1563954645#1", "-1563954645#0", "-1563954646#1", "-1563954646#0",
          "-1563954642#1", "-1563954642#0", "-1563954643#2", "-1563954643#1", "-1563954643#0", "-1563954644#1",
          "-1563954644#0", "-295514386", "601921049#0", "601921049#1"],
}
EXIT = {
    "A": ["1131469490#0", "1131469490#1", "1131469490#2"],
    "B": ["1131469489#0", "1131469489#1", "1131469493#0"],
    "C": ["601921047#0", "601921047#1", "1131469492"],
    "D": ["601921051#0", "601921051#1", "601921051#2", "295514386"],
}

# Chỉ số tín hiệu trong SUMO -> (nhánh vào, làn, hướng, nhánh ra).
# Hướng: r = rẽ phải, s = đi thẳng, l = rẽ trái. Nhánh ra None = quay đầu, đi cùng pha rẽ trái.
LINKS = {
    0: ("B", 0, "r", "D"), 1: ("B", 0, "s", "A"), 2: ("B", 1, "s", "A"), 3: ("B", 2, "s", "A"),
    4: ("B", 2, "l", "C"), 5: ("B", 2, "l", None),
    6: ("C", 0, "r", "B"), 7: ("C", 0, "s", "D"), 8: ("C", 1, "s", "D"), 9: ("C", 1, "l", "A"), 10: ("C", 1, "l", None),
    11: ("A", 0, "r", "C"), 12: ("A", 0, "s", "B"), 13: ("A", 1, "s", "B"), 14: ("A", 2, "s", "B"),
    15: ("A", 2, "l", "D"), 16: ("A", 2, "l", None),
    17: ("D", 0, "r", "A"), 18: ("D", 0, "s", "C"), 19: ("D", 1, "s", "C"), 20: ("D", 1, "l", "B"), 21: ("D", 1, "l", None),
}


def _state(**green):
    """Chuỗi đèn SUMO. Ví dụ _state(A_s="G"): nhánh A đi thẳng xanh; rẽ phải luôn được đi nếu nhường đường."""
    return "".join("g" if turn == "r" else green.get(f"{arm}_{turn}", "r") for _, (arm, _, turn, _) in sorted(LINKS.items()))


PHASES = {
    "3_phase": [  # lịch khảo sát
        _state(A_l="G", B_l="G"),
        _state(C_s="G", D_s="G", C_l="g", D_l="g"),
        _state(A_s="G", B_s="G"),
    ],
    "2_phase": [
        _state(A_s="G", B_s="G", A_l="g", B_l="g"),
        _state(C_s="G", D_s="G", C_l="g", D_l="g"),
    ],
}
FIXED_GREEN = {"3_phase": [45, 45, 40], "2_phase": [60, 50]}

# Giới hạn chung cho mọi bộ điều khiển (giây).
MIN_GREEN, MAX_GREEN, YELLOW, ALL_RED, DECISION_STEP = 10, 60, 3, 2, 5
