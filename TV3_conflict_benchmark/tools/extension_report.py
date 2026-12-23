"""Phân tích phần mở rộng: chọn conflict tăng dần cho Cardinal-first.

  python tools/extension_report.py --main results/extension_test.jsonl [--steps results/extension_steps.jsonl]
                                   [--out-dir results/report] [--write-solved-manifest FILE]

--main : hai cấu hình cardinal-none và cardinal-all trên toàn bộ tập test.
--steps: bốn cấu hình none/inc/lazy/all trên các instance cả hai cấu hình của --main đều giải được.
Phần mở rộng không được làm đổi cây CT. Script dừng với mã 1 nếu có instance vi phạm.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import statistics as st
import sys

EXTS = ["none", "inc", "lazy", "all"]


def load(path: str) -> dict:
    by: dict = collections.defaultdict(dict)
    for line in open(path, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            by[r["instance_id"]][r["solver_name"].removeprefix("cardinal-")] = r
    return by


def solved(r: dict) -> bool:
    return r["status"] in ("success", "solved")


def check_same_tree(by: dict) -> list[str]:
    """Cùng giải được: cùng SOC, số nút mở rộng, số nút sinh ra. Hết giờ: lower bound <= SOC tối ưu."""
    bad = []
    for iid, d in by.items():
        done = {e: r["result"] for e, r in d.items() if solved(r)}
        if len({(x["soc"], x["hl_expanded"], x["hl_generated"]) for x in done.values()}) > 1:
            bad.append(f"{iid}: khác SOC hoặc số nút")
        for e, r in d.items():
            if r["status"] in ("error", "invalid"):
                bad.append(f"{iid}/{e}: {r['status']}")
            if done and not solved(r) and r.get("result") and r["result"]["lb_certified"] > next(iter(done.values()))["soc"]:
                bad.append(f"{iid}/{e}: lower bound lớn hơn SOC tối ưu")
    return bad


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = run
    return out


def write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"-> {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", required=True)
    ap.add_argument("--steps")
    ap.add_argument("--out-dir", default="results/report")
    ap.add_argument("--manifest", default="data/manifest/manifest_test.csv")
    ap.add_argument("--write-solved-manifest")
    a = ap.parse_args()
    by = {i: d for i, d in load(a.main).items() if len(d) == 2}
    both = [i for i, d in by.items() if all(solved(r) for r in d.values())]
    bad = check_same_tree(by)
    print(f"{len(by)} instance có đủ hai cấu hình, {len(both)} instance cùng giải được, {len(bad)} vi phạm")

    if a.write_solved_manifest:
        rows = list(csv.DictReader(open(a.manifest, encoding="utf-8")))
        write_csv(a.write_solved_manifest, [r for r in rows if r["instance_id"] in set(both)])

    maps = sorted({d["all"]["map"] for d in by.values()})
    rows = []
    for m in maps + ["all"]:
        sel = [d for d in by.values() if m in ("all", d["all"]["map"])]
        bs = [d for d in sel if all(solved(r) for r in d.values())]
        t = {e: sum(d[e]["result"]["runtime_s"] for d in bs) for e in ("none", "all")}
        s = {e: sum(d[e]["result"]["runtime_detect_s"] for d in bs) for e in ("none", "all")}
        rows.append({
            "map": m, "instances": len(sel),
            "solved_none": sum(solved(d["none"]) for d in sel), "solved_all": sum(solved(d["all"]) for d in sel),
            "only_none": sum(solved(d["none"]) and not solved(d["all"]) for d in sel),
            "only_all": sum(solved(d["all"]) and not solved(d["none"]) for d in sel),
            "both": len(bs), "nodes": sum(d["all"]["result"]["hl_expanded"] for d in bs),
            "runtime_none_s": round(t["none"], 2), "runtime_all_s": round(t["all"], 2),
            "speedup_total": round(t["none"] / t["all"], 2),
            "select_none_s": round(s["none"], 2), "select_all_s": round(s["all"], 2),
            "speedup_select": round(s["none"] / s["all"], 2),
            "slower": sum(d["all"]["result"]["runtime_s"] > d["none"]["result"]["runtime_s"] for d in bs if d["none"]["result"]["runtime_s"] >= 0.05),
            "ge50ms": sum(d["none"]["result"]["runtime_s"] >= 0.05 for d in bs),
            "median_speedup_ge50ms": round(st.median(d["none"]["result"]["runtime_s"] / d["all"]["result"]["runtime_s"] for d in bs if d["none"]["result"]["runtime_s"] >= 0.05), 2),
        })
    # Đơn vị kiểm định là scenario (các mức k của một scenario lồng nhau).
    try:
        from scipy.stats import wilcoxon
        ps = []
        for r in rows:
            sc: dict = collections.defaultdict(lambda: [0.0, 0.0])
            for d in by.values():
                if r["map"] in ("all", d["all"]["map"]) and all(solved(x) for x in d.values()):
                    v = sc[(d["all"]["map"], d["all"]["scen_id"])]
                    v[0] += d["none"]["result"]["runtime_s"]
                    v[1] += d["all"]["result"]["runtime_s"]
            r["scenarios"], r["scen_faster"] = len(sc), sum(y < x for x, y in sc.values())
            ps.append(float(wilcoxon([x - y for x, y in sc.values()]).pvalue))
        for r, p in zip(rows, holm(ps)):
            r["p_holm"] = f"{p:.3g}"
    except ImportError:
        print("Không có scipy: bỏ qua kiểm định")
    write_csv(os.path.join(a.out_dir, "extension_by_map.csv"), rows)

    lv = []
    for m in maps:
        for k in sorted({d["all"]["k"] for d in by.values() if d["all"]["map"] == m}):
            sel = [d for d in by.values() if d["all"]["map"] == m and d["all"]["k"] == k]
            row = {"map": m, "k": k, "solved_none": sum(solved(d["none"]) for d in sel), "solved_all": sum(solved(d["all"]) for d in sel)}
            for e in ("none", "all"):
                q = [1000 * d[e]["result"]["runtime_s"] / d[e]["result"]["hl_expanded"] for d in sel if d[e].get("result") and d[e]["result"]["hl_expanded"] >= 50]
                row[f"ms_per_node_{e}"] = round(st.median(q), 4) if len(q) >= 3 else ""
            tn = [(d["none"]["result"]["hl_expanded"], d["all"]["result"]["hl_expanded"]) for d in sel if not any(solved(r) for r in d.values()) and all(r.get("result") for r in d.values())]
            row["timeout_both"] = len(tn)
            row["timeout_nodes_ratio"] = round(sum(y for _, y in tn) / sum(x for x, _ in tn), 2) if tn else ""
            lv.append(row)
    write_csv(os.path.join(a.out_dir, "extension_by_level.csv"), lv)

    if a.steps:
        sb = {i: d for i, d in load(a.steps).items() if len(d) == 4}
        bad += check_same_tree(sb)
        out = []
        for m in maps + ["all"]:
            sel = [d for d in sb.values() if m in ("all", d["all"]["map"]) and all(solved(r) for r in d.values())]
            for e in EXTS:
                x = [d[e]["result"] for d in sel]
                out.append({"map": m, "ext": e, "instances": len(sel), "nodes": sum(r["hl_expanded"] for r in x), "generated": sum(r["hl_generated"] for r in x),
                            "runtime_s": round(sum(r["runtime_s"] for r in x), 2), "select_s": round(sum(r["runtime_detect_s"] for r in x), 2),
                            "lowlevel_s": round(sum(r["runtime_lowlevel_s"] for r in x), 2), "classified": sum(r["classified"] for r in x),
                            "mdds_built": sum(r["mdds_built"] for r in x), "agents": sum(r["agents"] for r in x),
                            "peak_mb_max": round(max(r["peak_memory_bytes"] for r in x) / 2**20, 1)})
        write_csv(os.path.join(a.out_dir, "extension_steps.csv"), out)
    for b in bad:
        print("VI PHẠM", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
