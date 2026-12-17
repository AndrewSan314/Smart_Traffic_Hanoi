"""Deterministic synthetic OD routes distributed over the district network."""
from collections import Counter
import json
import random
import xml.etree.ElementTree as ET

from .network import ROOT, OUT, digest, save

TYPES = {
    "motorcycle": ("motorcycle", 2, .65, .7, 13.9, 2.5),
    "car": ("passenger", 4.5, 1.8, 2, 13.9, 2.6),
    "truck": ("truck", 8, 2.4, 2.5, 11.1, 1.3),
    "coach": ("bus", 12, 2.5, 2.5, 11.1, 1.2),
    "bicycle": ("bicycle", 1.8, .6, .5, 5.5, 1.2),
}


def route_pool(config, net, manifest):
    rng = random.Random(73019)
    pools, coverage = {}, {}
    minimum = config["demand"]["minimum_distance_m"]
    targets = config["demand"]["route_pool_per_class"]
    all_edges = sorted(net.getEdges(), key=lambda e: e.getID())
    for name, (vclass, *_) in TYPES.items():
        eligible = [e for e in all_edges if e.allows(vclass) and e.getLength() >= 30]
        paths = set()
        # Seed a legal route through each signal where the vehicle class is permitted.
        for model in manifest["models"].values():
            options = [c for c in model["connections"] if c["direction"] != "t"
                       and net.getLane(c["from_lane"]).allows(vclass)
                       and net.getLane(c["to_lane"]).allows(vclass)]
            rng.shuffle(options)
            for c in options[:4]:
                origin, target = net.getEdge(c["from_edge"]), net.getEdge(c["to_edge"])
                first = second = None
                for _ in range(10):
                    a, b = rng.choice(eligible), rng.choice(eligible)
                    first, da = net.getShortestPath(a, origin, vClass=vclass, maxCost=5000)
                    second, db = net.getShortestPath(target, b, vClass=vclass, maxCost=5000)
                    if first and second and minimum <= da + db <= 7000:
                        break
                else:
                    continue
                candidate = tuple(e.getID() for e in first + second if not e.isSpecial())
                # Avoid loops when a shortest path doubles back through the targeted node.
                if len(candidate) == len(set(candidate)):
                    paths.add(candidate)
                    break
        tries = 0
        while len(paths) < targets and tries < targets * 30:
            tries += 1
            a, b = rng.sample(eligible, 2)
            path, distance = net.getShortestPath(a, b, vClass=vclass, maxCost=7000)
            if path and distance >= minimum:
                paths.add(tuple(e.getID() for e in path if not e.isSpecial()))
        if not paths:
            raise ValueError("No legal district routes for " + name)
        pools[name] = sorted(paths)
        covered = set()
        pairs = {pair for path in paths for pair in zip(path, path[1:])}
        for tls, m in manifest["models"].items():
            if any((c["from_edge"], c["to_edge"]) in pairs for c in m["connections"]):
                covered.add(tls)
        coverage[name] = sorted(covered)
    # Short legal coverage probes also exercise isolated boundary signals and U-turn-only nodes.
    probes = {}
    for name, (vclass, *_) in TYPES.items():
        probes[name] = []
        for tls, model in manifest["models"].items():
            if tls in coverage[name]:
                continue
            options = [c for c in model["connections"]
                       if net.getLane(c["from_lane"]).allows(vclass) and net.getLane(c["to_lane"]).allows(vclass)]
            if options:
                c = min(options, key=lambda c: (c["direction"] == "t", c["link"]))
                pair = (c["from_edge"], c["to_edge"])
                if pair not in pools[name]:
                    pools[name].append(pair)
                coverage[name].append(tls)
                probes[name].append(tls)
        pools[name].sort()
        coverage[name].sort()
    result = {"network_sha256": manifest["network_sha256"], "pools": pools,
              "tls_coverage_by_class": coverage,
              "short_coverage_probes": probes,
              "tls_not_reached_by_any_class": sorted(set(manifest["models"]) - set().union(*map(set, coverage.values()))),
              "provenance": "Synthetic OD shortest paths, seed 73019; no district traffic survey"}
    save(OUT / "route-pool.json", result)
    return result


def generate(config, pool, seed, scale=1., depart_end=None):
    if not isinstance(seed, int) or scale <= 0 or scale > 5:
        raise ValueError("Invalid district demand parameters")
    end = config["demand"]["depart_end"] if depart_end is None else depart_end
    if end <= 0:
        raise ValueError("Demand duration must be positive")
    count = round(config["demand"]["vehicles_per_hour"] * scale * end / 3600)
    rng = random.Random(seed)
    routes = ET.Element("routes")
    for name, (vclass, length, width, gap, speed, accel) in TYPES.items():
        attrs = dict(id=name, vClass=vclass, length=str(length), width=str(width), minGap=str(gap),
                     maxSpeed=str(speed), accel=str(accel), decel="4.5", sigma="0.5")
        attrs["guiShape"] = "motorcycle" if name == "motorcycle" else vclass
        attrs["color"] = {"motorcycle": "255,255,255", "car": "74,144,226", "truck": "230,150,65",
                          "coach": "67,175,135", "bicycle": "170,95,210"}[name]
        if name == "motorcycle":
            attrs["imgFile"] = str((ROOT / "assets/vehicles/motorcycle-sumo.png").resolve())
        ET.SubElement(routes, "vType", attrs)
    # Round-robin route use guarantees broad coverage even in modest demonstration demand.
    shuffled = {name: list(paths) for name, paths in pool["pools"].items()}
    for paths in shuffled.values():
        rng.shuffle(paths)
    used, rows = Counter(), []
    names = list(config["demand"]["mix"])
    for i in range(count):
        name = rng.choices(names, [config["demand"]["mix"][n] for n in names])[0]
        path = shuffled[name][used[name] % len(shuffled[name])]
        used[name] += 1
        rows.append((rng.uniform(0, end), name, path))
    rows.sort()
    for i, (depart, name, path) in enumerate(rows):
        v = ET.SubElement(routes, "vehicle", id=f"d{seed}_{i}", type=name, depart=f"{depart:.3f}",
                          departLane="best", departPos="base", departSpeed="0")
        ET.SubElement(v, "route", edges=" ".join(path))
    identity = f"s{seed}-x{scale:g}-t{end:g}"
    folder = OUT / "demand"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (identity + ".rou.xml")
    ET.indent(routes)
    ET.ElementTree(routes).write(path, encoding="utf-8", xml_declaration=True)
    info = {"id": identity, "seed": seed, "scale": scale, "depart_end": end,
            "attempted": count, "class_counts": dict(used), "route_sha256": digest(path),
            "network_sha256": pool["network_sha256"], "synthetic": True,
            "path": str(path.relative_to(ROOT))}
    save(folder / (identity + ".json"), info)
    return path, info
