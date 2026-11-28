"""Tổng hợp kết quả runner.

  pilot : tỉ lệ thành công theo (map, k, solver)  -> dùng để chọn mức k ở W3.
  paired: so sánh cặp hai solver (vd cbs-first vs cbs-earliest) trên các instance CẢ HAI cùng giải được,
          xuất CSV từng cặp để TV4 chạy Wilcoxon / McNemar (thống kê do TV4 phụ trách).

  python tools/summarize.py pilot  --results results/pilot_dev.jsonl
  python tools/summarize.py paired --results results/ablation.jsonl --a cbs-first --b cbs-earliest \
      --metric expanded --out results/paired_first_vs_earliest.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict


def load(path: str) -> list[dict]:
    recs = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try:
                    r = json.loads(ln)
                except json.JSONDecodeError:
                    continue
                recs[r["run_id"]] = r  # nếu chạy lại (--retry-failed) thì lấy bản mới nhất
    return list(recs.values())


def solved(r: dict) -> bool:
    res = r.get("result") or {}
    return r.get("status") == "success" and res.get("valid", True) is not False


def metric(r: dict, name: str):
    res = r.get("result") or {}
    return res.get(name, r.get(name))


def pilot(recs: list[dict]) -> None:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in recs:
        groups[(r["map"], r["k"], r["solver_name"])].append(r)
    print("| map | k | solver | n | success | median runtime (s, chỉ run thành công) |")
    print("|---|---|---|---|---|---|")
    for (m, k, s), rs in sorted(groups.items()):
        ok = [r for r in rs if solved(r)]
        rt = [metric(r, "runtime") for r in ok if metric(r, "runtime") is not None]
        med = f"{statistics.median(rt):.3f}" if rt else "-"
        print(f"| {m} | {k} | {s} | {len(rs)} | {len(ok) / len(rs):.0%} | {med} |")
    unknown = sum(1 for r in recs if r.get("runner_status") != "ok")
    if unknown:
        print(f"\nLưu ý: {unknown} run bị crash/killed — báo owner solver, không tính là timeout hợp lệ.")


def paired(recs: list[dict], a: str, b: str, metric_name: str, out: str | None) -> None:
    by_key: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for r in recs:
        if r["solver_name"] in (a, b):
            by_key[(r["instance_id"], r["seed"])][r["solver_name"]] = r
    rows = []
    for (iid, seed), d in sorted(by_key.items()):
        if a not in d or b not in d:
            continue
        ra, rb = d[a], d[b]
        rows.append({
            "instance_id": iid, "seed": seed, "map": ra["map"], "k": ra["k"],
            f"solved_{a}": int(solved(ra)), f"solved_{b}": int(solved(rb)),
            f"{metric_name}_{a}": metric(ra, metric_name) if solved(ra) else "",
            f"{metric_name}_{b}": metric(rb, metric_name) if solved(rb) else "",
        })
    both = [r for r in rows if r[f"solved_{a}"] and r[f"solved_{b}"]]
    only_a = sum(1 for r in rows if r[f"solved_{a}"] and not r[f"solved_{b}"])
    only_b = sum(1 for r in rows if r[f"solved_{b}"] and not r[f"solved_{a}"])
    print(f"Cặp instance: {len(rows)}; cả hai giải: {len(both)}; chỉ {a}: {only_a}; chỉ {b}: {only_b}")
    va = [float(r[f"{metric_name}_{a}"]) for r in both if r[f"{metric_name}_{a}"] != ""]
    vb = [float(r[f"{metric_name}_{b}"]) for r in both if r[f"{metric_name}_{b}"] != ""]
    if va and vb:
        print(f"Median {metric_name} (chỉ trên tập cả hai cùng giải): {a} = {statistics.median(va):g}, "
              f"{b} = {statistics.median(vb):g}")
        print("Chú ý: chỉ so trên tập cùng giải sẽ thiên lệch về instance dễ; báo cáo kèm số 'chỉ A / chỉ B'.")
    if out:
        with open(out, "w", encoding="utf-8", newline="") as f:
            if rows:
                wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                wr.writeheader()
                wr.writerows(rows)
        print(f"Đã ghi {out}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("pilot")
    p1.add_argument("--results", required=True)
    p2 = sub.add_parser("paired")
    p2.add_argument("--results", required=True)
    p2.add_argument("--a", required=True)
    p2.add_argument("--b", required=True)
    p2.add_argument("--metric", default="expanded")
    p2.add_argument("--out")
    args = ap.parse_args(argv)
    recs = load(args.results)
    if args.cmd == "pilot":
        pilot(recs)
    else:
        paired(recs, args.a, args.b, args.metric, args.out)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows mặc định cp1252
    sys.exit(main())
