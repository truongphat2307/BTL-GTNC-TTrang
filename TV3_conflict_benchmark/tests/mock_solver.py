"""Solver giả để kiểm thử runner khi executable thật của nhóm chưa xong.
Nhận cả giao diện chung (--map --scen --agents) lẫn kiểu cũ (--instance).
Hành vi theo --solver:  ok -> solved;  slow -> ngủ quá timeout (bị runner kill);
                        crash -> thoát mã 3, không ghi output;  tout -> tự báo timeout.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from movingai import read_instance, read_scen  # noqa: E402

ap = argparse.ArgumentParser()
for a in ("--solver", "--output"):
    ap.add_argument(a, required=True)
ap.add_argument("--instance")
ap.add_argument("--map")
ap.add_argument("--scen")
ap.add_argument("--agents", type=int)
ap.add_argument("--w", type=float, default=1.0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--timeout", type=float, default=60)
ap.add_argument("--conflict", default="earliest")
args = ap.parse_args()

if args.instance:
    style = "instance"
    _, agents = read_instance(args.instance)
else:
    style = "movingai"
    if not (args.map and os.path.exists(args.map)):
        sys.exit(4)
    agents = [(a.sx, a.sy, a.gx, a.gy) for a in read_scen(args.scen)[: args.agents]]
if args.solver == "crash":
    sys.exit(3)
if args.solver == "slow":
    time.sleep(args.timeout + 30)
lb = sum(abs(sx - gx) + abs(sy - gy) for sx, sy, gx, gy in agents)
res = {"status": "timeout" if args.solver == "tout" else "solved",
       "validity": "unchecked" if args.solver == "tout" else "valid", "call_style": style,
       "soc": lb, "lb_certified": lb, "hl_expanded": len(agents) * (20 if args.conflict == "first" else 10),
       "runtime_s": 0.01 * len(agents)}
with open(args.output, "w", encoding="utf-8") as f:
    json.dump(res, f)
