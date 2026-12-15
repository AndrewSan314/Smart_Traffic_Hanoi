"""Các bộ điều khiển đèn. Mỗi hàm nhận trạng thái và trả về số thứ tự pha xanh tiếp theo."""
from .junction import FIXED_GREEN, MAX_GREEN

# Bộ điều khiển theo áp lực: (tầm nhìn m, chỉ đếm xe đứng, đếm trọn từng làn).
# G2P (arXiv 2503.20205) giới hạn tầm L = min(tốc độ đường, tốc độ xe) x thời gian.
PRESSURE_RULES = {
    "max_pressure": (400, True, False),
    "g2p_author": (208, False, True),   # như code tác giả: 13,9 m/s x (10 + 5) s, tính cả xe đang chạy
    "g2p_halted": (139, True, False),   # chỉ đếm xe đang đứng trong 13,9 m/s x 10 s
}
NAMES = ("fixed", "actuated", *PRESSURE_RULES)


def fixed(phase_set, current, elapsed):
    greens = FIXED_GREEN[phase_set]
    return (current + 1) % len(greens) if elapsed >= greens[current] else current


def actuated(vehicles_near_line, n_phases, current, elapsed):
    """Giữ xanh khi còn xe gần vạch dừng, tối đa MAX_GREEN."""
    if vehicles_near_line >= 1 and elapsed < MAX_GREEN:
        return current
    return (current + 1) % n_phases


def highest_pressure(pressures, current, elapsed):
    """Pha có áp lực cao nhất; hòa thì giữ pha hiện tại; hết MAX_GREEN thì buộc đổi."""
    pressures = list(pressures)
    if elapsed >= MAX_GREEN:
        pressures[current] = float("-inf")
    return max(range(len(pressures)), key=lambda i: (pressures[i], i == current))
