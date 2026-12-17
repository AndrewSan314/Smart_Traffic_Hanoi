"""Pinned network inventory. Native G/g permissions are never strengthened."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import sumolib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments/district"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def configuration():
    config = json.loads((ROOT / "configs/district.json").read_text(encoding="utf-8"))
    if digest(ROOT / config["network"]) != config["network_sha256"]:
        raise ValueError("District network hash changed; rebuild and review the district protocol")
    return config


def inventory():
    config = configuration()
    path = ROOT / config["network"]
    tree = ET.parse(path).getroot()
    net = sumolib.net.readNet(str(path), withInternal=True)
    by_tls = {}
    for c in tree.findall("connection"):
        if c.get("tl"):
            by_tls.setdefault(c.get("tl"), []).append({
                "link": int(c.get("linkIndex")),
                "from_lane": c.get("from") + "_" + c.get("fromLane"),
                "to_lane": c.get("to") + "_" + c.get("toLane"),
                "from_edge": c.get("from"), "to_edge": c.get("to"),
                "direction": c.get("dir"), "via": c.get("via")})
    models = {}
    for program in tree.findall("tlLogic"):
        tls = program.get("id")
        if tls in models:
            raise ValueError("Multiple programs require explicit selection: " + tls)
        # A phase containing any yellow is a transition, not a candidate action.
        phases = list(dict.fromkeys(p.get("state") for p in program.findall("phase")
                                   if "y" not in p.get("state").lower()
                                   and "g" in p.get("state").lower()))
        links = by_tls[tls]
        size = max(c["link"] for c in links) + 1
        if not phases or any(len(p) != size or set(p) - set("rGg") for p in phases):
            raise ValueError("Unsupported native green phase: " + tls)
        if {c["link"] for c in links} != set(range(size)):
            raise ValueError("Missing controlled link: " + tls)
        served = {i for p in phases for i, c in enumerate(p) if c in "Gg"}
        if served != set(range(size)):
            raise ValueError("A controlled movement lacks a native pure green phase: " + tls)
        incoming = sorted({c["from_lane"] for c in links})
        outgoing = sorted({c["to_lane"] for c in links})
        models[tls] = {"id": tls, "states": phases, "connections": links,
                       "incoming": incoming, "outgoing": outgoing,
                       "lane_lengths": {l: net.getLane(l).getLength() for l in set(incoming + outgoing)},
                       "native_program": program.get("programID"),
                       "junctions": sorted({net.getEdge(c["from_edge"]).getToNode().getID() for c in links})}
    result = {"network": config["network"], "network_sha256": digest(path),
              "edge_count": len(net.getEdges()), "tls_count": len(models), "models": models,
              "phase_contract": "Only original pure green G/g states; original yielding preserved; field review pending",
              "unsupported": []}
    save(OUT / "network.json", result)
    return config, net, result


def fingerprint():
    files = [ROOT / "configs/district.json", ROOT / "uv.lock"]
    files += sorted((ROOT / "district_traffic").glob("*.py"))
    return hashlib.sha256("\n".join(str(p.relative_to(ROOT)) + ":" + digest(p) for p in files).encode()).hexdigest()
