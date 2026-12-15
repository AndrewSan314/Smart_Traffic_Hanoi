"""Chạy so sánh các bộ điều khiển tại nút 1.

    uv run python -m simulation.run                         # bộ so sánh trong báo cáo
    uv run python -m simulation.run --seeds 1 --scale 0.25  # chạy thử nhanh
"""
import argparse
import itertools
import json
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import sumo

os.environ.setdefault("SUMO_HOME", sumo.SUMO_HOME)
import traci

from . import controllers
from .demand import schedule, write_routes
from .junction import (ALL_RED, DECISION_STEP, ENTRY, EXIT, LINKS, MAX_GREEN, MIN_GREEN, NETWORK, PHASES, ROOT, SIGNAL, YELLOW)

TURNS = {}  # (nhánh, làn) -> [(hướng, nhánh ra)]
for _arm, _lane, _turn, _out in LINKS.values():
    if _out:
        TURNS.setdefault((_arm, _lane), []).append((_turn, _out))


def served_movements(green):
    """Các hướng (nhánh, hướng, nhánh ra) được xanh trong một pha, không tính rẽ phải tự do."""
    return sorted({(a, t, o) for i, (a, _, t, o) in LINKS.items() if o and t != "r" and green[i] in "Gg"})


def clearance(before, after):
    """Chuỗi đèn vàng rồi đỏ toàn phần khi đổi từ pha before sang pha after."""
    yellow = "".join("y" if b in "Gg" and a == "r" else b for b, a in zip(before, after))
    red = "".join(b if b in "Gg" and a != "r" else "r" for b, a in zip(before, after))
    return [yellow] * YELLOW + [red] * ALL_RED


class Detector:
    """Đếm xe trên các làn vào nút."""

    def __init__(self, conn):
        self.conn, self.lanes = conn, []
        for arm, edges in ENTRY.items():
            distance = 0  # từ cuối đoạn này tới vạch dừng
            for edge in reversed(edges):
                length = conn.lane.getLength(f"{edge}_0")
                for k in range(conn.edge.getLaneNumber(edge)):
                    self.lanes.append((f"{edge}_{k}", arm, k, distance, length))
                distance += length

    def count(self, reach, halted):
        """Số xe theo (nhánh, làn) trong phạm vi reach mét."""
        total = {}
        for lane, arm, k, distance, length in self.lanes:
            if distance > reach:
                continue
            for v in self.conn.lane.getLastStepVehicleIDs(lane):
                if distance + length - self.conn.vehicle.getLanePosition(v) > reach:
                    continue
                if halted and self.conn.vehicle.getSpeed(v) > 0.1:
                    continue
                total[arm, k] = total.get((arm, k), 0) + 1
        return total

    def queue_out(self, arm):
        return sum(self.conn.edge.getLastStepHaltingNumber(e) for e in EXIT[arm])


def phase_demand(lane_counts, movements, whole_lane):
    """Số xe mà một pha phục vụ. whole_lane: đếm trọn mỗi làn một lần; ngược lại chia đều làn dùng chung."""
    wanted = {(a, t) for a, t, _ in movements}
    total = 0
    for (arm, k), n in lane_counts.items():
        turns = [t for t, _ in TURNS[arm, k]]
        hit = sum((arm, t) in wanted for t in turns)
        total += n * (hit > 0) if whole_lane else n * hit / len(turns)
    return total


def choose(name, phase_set, movements, detector, current, elapsed):
    if name == "fixed":
        return controllers.fixed(phase_set, current, elapsed)
    if name == "actuated":
        near = phase_demand(detector.count(35, False), movements[current], False)
        return controllers.actuated(near, len(movements), current, elapsed)
    reach, halted, whole_lane = controllers.PRESSURE_RULES[name]
    counts = detector.count(reach, halted)
    pressures = [phase_demand(counts, m, whole_lane) - sum(detector.queue_out(o) for _, _, o in m) for m in movements]
    return controllers.highest_pressure(pressures, current, elapsed)


def simulate(job):
    name, phase_set, seed, scale, duration, end = job
    trips = schedule(seed, scale, duration)
    greens = PHASES[phase_set]
    movements = [served_movements(g) for g in greens]
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".run-") as folder:
        routes, output = Path(folder, "xe.rou.xml"), Path(folder, "trip.xml")
        write_routes(routes, trips)
        label = "-".join(map(str, job))
        traci.start([os.path.join(sumo.SUMO_HOME, "bin", "sumo"), "-n", NETWORK.relative_to(ROOT).as_posix(), "-r", routes.relative_to(ROOT).as_posix(),
                     "--step-length", "0.5", "--lateral-resolution", "0.8", "--time-to-teleport", "-1", "--collision.action", "warn",
                     "--ignore-junction-blocker", "10", "--seed", "42", "--no-warnings", "true", "--no-step-log", "true", "--end", str(end),
                     "--tripinfo-output", output.relative_to(ROOT).as_posix(), "--tripinfo-output.write-unfinished", "true"], label=label)
        conn = traci.getConnection(label)
        detector = Detector(conn)
        current = elapsed = switches = collisions = 0
        transition, green_time = [], [0] * len(greens)
        for t in range(end):
            if not transition and elapsed >= MIN_GREEN and (t % DECISION_STEP == 0 or elapsed >= MAX_GREEN):
                nxt = choose(name, phase_set, movements, detector, current, elapsed)
                if nxt != current:
                    transition = clearance(greens[current], greens[nxt])
                    current, elapsed, switches = nxt, 0, switches + 1
            if transition:
                state = transition.pop(0)
            else:
                state = greens[current]
                elapsed += 1
                green_time[current] += 1
            conn.trafficlight.setRedYellowGreenState(SIGNAL, state)
            for _ in range(2):
                conn.simulationStep()
                collisions += conn.simulation.getCollidingVehiclesNumber()
        conn.close()
        info = {x.get("id"): x for x in ET.parse(output).getroot().iter("tripinfo")}
    # Thời gian chờ gồm cả thời gian đứng ngoài chờ vào mạng và xe chưa tới đích khi hết giờ.
    waits, by_class, arrived = [], {}, 0
    for i, (depart, arm_in, arm_out, kind) in enumerate(trips):
        x = info.get(f"{arm_in}{arm_out}_{kind}_{i}")
        wait = end - depart if x is None else float(x.get("waitingTime")) + float(x.get("departDelay"))
        arrived += x is not None and float(x.get("arrival")) >= 0
        waits.append(wait)
        by_class.setdefault(kind, []).append(wait)
    waits.sort()
    return {"controller": name, "phases": phase_set, "seed": seed, "scale": scale, "duration": duration, "end": end, "vehicles": len(trips),
            "entered_share": round(len(info) / len(trips), 3), "arrived_share": round(arrived / len(trips), 3),
            "mean_wait": round(sum(waits) / len(waits), 1), "p95_wait": round(waits[int(0.95 * len(waits))], 1),
            "wait_by_class": {k: round(sum(v) / len(v), 1) for k, v in sorted(by_class.items())},
            "switches": switches, "clearance_share": round(switches * (YELLOW + ALL_RED) / end, 3), "green_time": green_time, "collisions": collisions}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--controllers", nargs="+", default=controllers.NAMES, choices=controllers.NAMES)
    p.add_argument("--phases", nargs="+", default=list(PHASES), choices=list(PHASES))
    p.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    p.add_argument("--scale", nargs="+", type=float, default=[0.4], help="tỷ lệ so với lưu lượng khảo sát")
    p.add_argument("--duration", type=int, default=1800, help="số giây có xe mới đi vào")
    p.add_argument("--end", type=int, default=2400, help="giây kết thúc mô phỏng")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--output", type=Path, default=ROOT / "results" / "junction1.jsonl")
    a = p.parse_args()
    jobs = [(*j, a.duration, a.end) for j in itertools.product(a.controllers, a.phases, a.seeds, a.scale)]
    os.chdir(ROOT)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(a.workers) as pool, a.output.open("w", encoding="utf-8") as out:
        for r in pool.map(simulate, jobs):
            out.write(json.dumps(r) + "\n")
            out.flush()
            print(f"{r['controller']:13} {r['phases']} seed {r['seed']} x{r['scale']:g}  cho {r['mean_wait']:6.1f} s  toi dich {r['arrived_share']:.0%}", flush=True)


if __name__ == "__main__":
    main()
