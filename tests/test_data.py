"""Số đếm và mạng đường phải khớp nguồn khảo sát."""
import json

import pytest
import sumolib

from simulation.demand import VEHICLES, read_counts, schedule
from simulation.junction import ENTRY, EXIT, NETWORK, ROOT, SIGNAL


@pytest.fixture(scope="module")
def net():
    return sumolib.net.readNet(str(NETWORK))


def test_counts_match_published_totals():
    rows = read_counts()
    source = json.loads((ROOT / "data/junction1_source.json").read_text(encoding="utf-8"))
    assert len(rows) == 12
    for arm, total in source["approach_totals"].items():
        assert sum(int(r[k]) for r in rows if r["in_approach"] == arm for k in VEHICLES) == total
    assert sum(source["approach_totals"].values()) == 23440


def test_lane_counts_match_survey(net):
    assert {a: net.getEdge(e[-1]).getLaneNumber() for a, e in ENTRY.items()} == {"A": 3, "B": 3, "C": 2, "D": 2}


def test_network_has_five_signals(net):
    ids = {t.getID() for t in net.getTrafficLights()}
    assert len(ids) == 5 and SIGNAL in ids


@pytest.mark.parametrize("arm", "ABCD")
def test_entry_road_is_connected_without_u_turn(net, arm):
    """Từng có lỗi: xe nhánh B xuất phát ngược chiều rồi quay đầu mới vào nút."""
    for a, b in zip(ENTRY[arm], ENTRY[arm][1:]):
        links = net.getEdge(a).getOutgoing()[net.getEdge(b)]
        assert "t" not in {c.getDirection() for c in links}
    assert sum(net.getEdge(e).getLength() for e in ENTRY[arm]) > 190
    for out in "ABCD":
        if out != arm:
            assert net.getEdge(EXIT[out][0]) in net.getEdge(ENTRY[arm][-1]).getOutgoing()


def test_demand_is_reproducible_and_close_to_counts():
    trips = schedule(1, 1.0, 1800)
    assert trips == schedule(1, 1.0, 1800)
    for row in read_counts():
        want = sum(int(row[k]) for k in VEHICLES)
        got = 2 * sum((a, b) == (row["in_approach"], row["out_approach"]) for _, a, b, _ in trips)
        assert (2 * (got - want) ** 2 / (got + want)) ** 0.5 < 5  # GEH
