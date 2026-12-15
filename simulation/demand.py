"""Sinh dòng xe của nút 1 từ số đếm khảo sát (data/junction1_counts.csv)."""
import csv
import random
from xml.etree import ElementTree as ET

from .junction import COUNTS, ENTRY, EXIT

# Kích thước và cách chạy của xe. Đây là GIẢ ĐỊNH, chưa hiệu chỉnh theo video tại nút.
VEHICLES = {
    "motorcycle": dict(vClass="motorcycle", length="2", width="0.65", minGap="0.3", maxSpeed="13.9", accel="2.5", guiShape="motorcycle",
                       tau="0.6", minGapLat="0.3", latAlignment="arbitrary", impatience="0.6", jmTimegapMinor="0.5"),
    "car": dict(vClass="passenger", length="4.5", width="1.8", minGap="2", maxSpeed="13.9", accel="2.6", guiShape="passenger",
                impatience="0.4", jmTimegapMinor="0.8"),
    "truck": dict(vClass="truck", length="8", width="2.4", minGap="2.5", maxSpeed="11.1", accel="1.3", guiShape="truck"),
    "coach": dict(vClass="bus", length="12", width="2.5", minGap="2.5", maxSpeed="11.1", accel="1.2", guiShape="bus"),
    "bicycle": dict(vClass="bicycle", length="1.8", width="0.6", minGap="0.5", maxSpeed="5.5", accel="1.2", guiShape="bicycle"),
}


def read_counts():
    with COUNTS.open(encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def schedule(seed, scale, duration):
    """Danh sách (giờ xuất phát, nhánh vào, nhánh ra, loại xe); xe đến ngẫu nhiên kiểu Poisson quanh số đếm."""
    rng = random.Random(f"junction1-{seed}-{scale}-{duration}")
    trips = []
    for row in read_counts():
        for kind in VEHICLES:
            rate = int(row[kind]) * scale / 3600
            if not rate:
                continue
            t = rng.expovariate(rate)
            while t < duration:
                trips.append((t, row["in_approach"], row["out_approach"], kind))
                t += rng.expovariate(rate)
    return sorted(trips)


def write_routes(path, trips):
    root = ET.Element("routes")
    for name, attrs in VEHICLES.items():
        ET.SubElement(root, "vType", id=name, decel="4.5", sigma="0.5", **attrs)
    for i, (t, arm_in, arm_out, kind) in enumerate(trips):
        vehicle = ET.SubElement(root, "vehicle", id=f"{arm_in}{arm_out}_{kind}_{i}", type=kind, depart=f"{t:.2f}",
                                departLane="best", departPos="base", departSpeed="max")
        ET.SubElement(vehicle, "route", edges=" ".join(ENTRY[arm_in] + EXIT[arm_out]))
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
