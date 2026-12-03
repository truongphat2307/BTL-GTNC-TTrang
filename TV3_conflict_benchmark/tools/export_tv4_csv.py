"""Xuất kết quả runner (.jsonl) sang CSV cho script thống kê của TV4 (multi_agent_path/scripts/analyze_results.py).

  python tools/export_tv4_csv.py --results results/ablation_test.jsonl --out results/tv4/random_k30.csv \
      --map random-32-32-20 --k 30
  python ../multi_agent_path/scripts/analyze_results.py results/tv4/random_k30.csv \
      --a cbs-earliest --b cbs-cardinal --timeout 60

Cột: instance_id, solver, status, validity, runtime, cost.
TV4 khuyên phân tích từng (bản đồ, k) bằng một CSV riêng, vì các mức k của cùng một scenario phụ thuộc nhau;
không có --map/--k thì xuất tất cả (chỉ nên dùng để xem, không để kiểm định gộp).
Lưu ý: script của TV4 dùng 'infeasible' cho bài vô nghiệm, trong khi đặc tả chung dùng 'no_solution';
script này đổi tên khi xuất. Cột validity ở đây là kết quả tự kiểm tra của harness, chưa phải validator độc lập.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results_schema import field, record_status  # noqa: E402

TV4_STATUS = {"no_solution": "infeasible"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--map")
    ap.add_argument("--k", type=int)
    ap.add_argument("--solvers", nargs="+", help="chỉ xuất các tên solver này")
    args = ap.parse_args(argv)

    recs = {}
    with open(args.results, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                r = json.loads(ln)
                recs[r["run_id"]] = r
    rows = []
    for r in recs.values():
        if args.map and r["map"] != args.map:
            continue
        if args.k is not None and int(r["k"]) != args.k:
            continue
        if args.solvers and r["solver_name"] not in args.solvers:
            continue
        st = record_status(r)
        res = r.get("result") or {}
        validity = res.get("validity")
        if validity is None and "valid" in res:
            validity = "valid" if res["valid"] else "invalid"
        runtime = field(r, "runtime_s")
        rows.append({
            "instance_id": r["instance_id"],
            "solver": r["solver_name"],
            "status": TV4_STATUS.get(st, st),
            "validity": {"valid": "true", "invalid": "false"}.get(validity, ""),
            "runtime": runtime if runtime is not None else r.get("wall_time_s", ""),
            "cost": field(r, "soc") if st == "solved" else "",
        })
    rows.sort(key=lambda x: (x["instance_id"], x["solver"]))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=["instance_id", "solver", "status", "validity", "runtime", "cost"])
        wr.writeheader()
        wr.writerows(rows)
    print(f"Đã ghi {len(rows)} dòng vào {args.out}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
