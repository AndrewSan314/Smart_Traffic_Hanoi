"""Các số chính trong README phải tính lại được từ kết quả thô trong repo."""
import importlib.util
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]


def load(folder):
    spec = importlib.util.spec_from_file_location(folder.replace("-", "_"), ROOT / "experiments" / folder / "bang.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_junction_1_waits():
    rows = [json.loads(x) for x in (ROOT / "experiments/nut1-lan/ket-qua.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 420
    wait = lambda rule, load: round(mean(r["groups"]["all"]["wait"] for r in rows if (r["rule"], r["load"]) == (rule, load)), 1)
    assert [wait(r, "base~s90") for r in ("p3-15", "mp", "g2p", "webster")] == [40.6, 46.0, 56.9, 75.8]
    assert [wait(r, "load130~s90") for r in ("p3-15", "g2p")] == [80.7, 78.1]


def test_17_junction_waits_and_headline_gaps():
    bang = load("khu-rong")
    results = bang.load()
    wait = lambda r: r["all"]["wait"]
    average = {m: round(mean(wait(results[m][s]) for s in bang.S), 1) for m in results}
    assert average["fixed"] == 188.4
    assert average["rl-p3-lien+120"] == 121.2
    assert average["rl-g2p-mplight"] == 137.8
    gap, low, high, wins = bang.gap(results, "rl-p3-lien+120", "fixed", wait)
    assert (round(gap, 1), round(low, 1), round(high, 1), wins) == (-67.1, -77.7, -56.6, 10)
