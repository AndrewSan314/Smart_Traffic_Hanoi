"""Ve ban do khu thu nghiem cho slide: mang SUMO, 5 nut den, ranh gioi phuong (OpenStreetMap)."""
import json, sumolib, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from pathlib import Path
R = Path(__file__).resolve().parents[1]
n = sumolib.net.readNet(str(R/"network/cau_giay.net.xml"))
X0, Y0, X1, Y1 = n.getBoundary(); LON0, LAT0, LON1, LAT1 = 105.78228017, 21.02223766, 105.79701961, 21.03430003
xy = lambda lon, lat: (X0+(lon-LON0)/(LON1-LON0)*(X1-X0), Y0+(lat-LAT0)/(LAT1-LAT0)*(Y1-Y0))
E = [e for e in n.getEdges() if e.getFunction() != "internal"]
fig, ax = plt.subplots(figsize=(5.4, 4.8), dpi=220)
W = json.loads((R/"data/ward_boundaries.json").read_text(encoding="utf8"))["wards"]
for name, rings in W.items():
    for c in rings:
        p = [xy(*q) for q in c]
        if "Yên Hòa" in name: ax.fill(*zip(*p), color="#005a8c", alpha=.08, lw=0)
        ax.plot(*zip(*p), color="#b07a00", lw=1.6, ls=(0, (5, 3)), zorder=3)
ax.add_collection(LineCollection([e.getShape() for e in E], linewidths=[.5+.75*(e.getLaneNumber()-1) for e in E], colors=["#7d8794" if e.getLaneNumber() > 1 else "#c3c9d1" for e in E]))
NODES = [(105.788064, 21.030279), (105.78416, 21.028063), (105.79495, 21.028604), (105.789206, 21.024658), (105.79008, 21.023198)]
for i, q in enumerate(NODES, 1):
    x, y = xy(*q)
    ax.scatter([x], [y], s=210, c="#ce1628" if i == 1 else "#005a8c", edgecolors="white", linewidths=1.5, zorder=5)
    ax.text(x, y-2, str(i), ha="center", va="center", color="white", weight="bold", fontsize=9, zorder=6)
box = dict(fc="white", ec="none", alpha=.9, pad=1.5)
ax.text(330, 1010, "P. Cầu Giấy", fontsize=10.5, style="italic", color="#7a5500", ha="center", bbox=box, zorder=4)
ax.text(1180, 260, "P. Yên Hòa", fontsize=10.5, style="italic", color="#7a5500", ha="center", bbox=box, zorder=4)
ax.plot([1180, 1480], [40, 40], color="#222", lw=2); ax.text(1330, 55, "300 m", ha="center", va="bottom", fontsize=8.5)
ax.set_xlim(X0-10, X1+10); ax.set_ylim(Y0-10, Y1+10); ax.set_aspect("equal"); ax.axis("off")
fig.savefig(R/"slides/images/ward-map.png", bbox_inches="tight", pad_inches=.02)
