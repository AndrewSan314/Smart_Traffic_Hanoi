"""In bảng tóm tắt (Markdown) từ file kết quả:  uv run python -m simulation.summarize results/junction1.jsonl"""
import json
import sys
from collections import defaultdict
from pathlib import Path


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def table(path):
    groups = defaultdict(list)
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        groups[r["phases"], r["scale"], r["controller"]].append(r)
    lines = ["| Lịch đèn | Lưu lượng | Điều khiển | Seed | Chờ TB (s) | Từng seed | P95 (s) | Xe máy (s) | Ô tô (s) | Tới đích | Đổi pha | Vàng + đỏ | Xanh từng pha (s) | Va chạm |",
             "|---|---:|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    for (phases, scale, name), rs in groups.items():
        green = " / ".join(f"{mean(r['green_time'][i] for r in rs):.0f}" for i in range(len(rs[0]["green_time"])))
        lines.append(f"| {phases} | {scale:.0%} | {name} | {len(rs)} | {mean(r['mean_wait'] for r in rs):.1f} | {', '.join(format(r['mean_wait'], '.0f') for r in rs)} | "
                     f"{mean(r['p95_wait'] for r in rs):.0f} | {mean(r['wait_by_class']['motorcycle'] for r in rs):.1f} | {mean(r['wait_by_class']['car'] for r in rs):.1f} | "
                     f"{mean(r['arrived_share'] for r in rs):.1%} | {mean(r['switches'] for r in rs):.0f} | {mean(r['clearance_share'] for r in rs):.1%} | {green} | {sum(r['collisions'] for r in rs)} |")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for name in sys.argv[1:]:
        print(table(name))
