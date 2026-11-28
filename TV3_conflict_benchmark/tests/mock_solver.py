"""Solver giả để kiểm thử runner khi executable thật của nhóm chưa xong.
Hành vi theo --solver:  ok -> success;  slow -> ngủ quá timeout (bị runner kill);
                        crash -> thoát mã 3, không ghi output;  tout -> tự báo timeout.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from movingai import read_instance  # noqa: E402

ap = argparse.ArgumentParser()
for a in ("--instance", "--solver", "--output"):
    ap.add_argument(a, required=True)
ap.add_argument("--w", type=float, default=1.0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--timeout", type=float, default=60)
ap.add_argument("--conflict", default="earliest")
args = ap.parse_args()

_, agents = read_instance(args.instance)
if args.solver == "crash":
    sys.exit(3)
if args.solver == "slow":
    time.sleep(args.timeout + 30)
lb = sum(abs(sx - gx) + abs(sy - gy) for sx, sy, gx, gy in agents)
res = {"status": "timeout" if args.solver == "tout" else "success", "valid": args.solver != "tout",
       "cost": lb, "certified_lb": lb, "expanded": len(agents) * (20 if args.conflict == "first" else 10),
       "runtime": 0.01 * len(agents)}
with open(args.output, "w", encoding="utf-8") as f:
    json.dump(res, f)
