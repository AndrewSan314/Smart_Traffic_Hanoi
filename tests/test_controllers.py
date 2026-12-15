"""Kiểm tra luật chọn pha bằng các trạng thái tính tay được."""
from simulation.controllers import actuated, fixed, highest_pressure
from simulation.junction import ALL_RED, MAX_GREEN, PHASES, YELLOW
from simulation.run import clearance, phase_demand, served_movements


def test_fixed_follows_survey_plan():
    assert fixed("3_phase", 0, 44) == 0
    assert fixed("3_phase", 0, 45) == 1
    assert fixed("3_phase", 2, 40) == 0


def test_actuated_extends_then_gives_up_at_max_green():
    assert actuated(3, 3, 1, 20) == 1
    assert actuated(0, 3, 1, 20) == 2
    assert actuated(3, 3, 1, MAX_GREEN) == 2


def test_pressure_tie_keeps_current_phase_and_max_green_forces_change():
    assert highest_pressure([5, 5, 1], 1, 20) == 1
    assert highest_pressure([9, 5, 1], 1, 20) == 0
    assert highest_pressure([9, 5, 1], 0, MAX_GREEN) == 1


def test_phases_serve_surveyed_movements():
    left, side, through = map(served_movements, PHASES["3_phase"])
    assert left == [("A", "l", "D"), ("B", "l", "C")]
    assert {(a, t) for a, t, _ in side} == {("C", "s"), ("C", "l"), ("D", "s"), ("D", "l")}
    assert through == [("A", "s", "B"), ("B", "s", "A")]


def test_shared_lane_counting():
    """Làn 2 của nhánh A dùng chung cho đi thẳng và rẽ trái."""
    through = served_movements(PHASES["3_phase"][2])
    lanes = {("A", 1): 4, ("A", 2): 6}
    assert phase_demand(lanes, through, whole_lane=True) == 10
    assert phase_demand(lanes, through, whole_lane=False) == 4 + 6 / 2


def test_clearance_is_yellow_then_all_red_for_stopped_movements():
    states = clearance("GGrg", "rGGg")
    assert states == ["yGrg"] * YELLOW + ["rGrg"] * ALL_RED
