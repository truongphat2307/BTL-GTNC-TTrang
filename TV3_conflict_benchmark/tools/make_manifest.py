"""Sinh manifest + file instance từ MovingAI.

Hai tập tách biệt (đề xuất 19 trong file góp ý):
  * dev  : scenario "even", dùng cho pilot W2 và chọn mức k. Được xem kết quả thoải mái.
  * test : scenario "random" 1..25 (held-out), chỉ chạy sau khi đã chốt mức k ở W3.
           Không chọn lại mức k dựa trên kết quả tập test.

Ví dụ:
  python tools/make_manifest.py --config configs/benchmark.json --split dev
  python tools/make_manifest.py --config configs/benchmark.json --split test
Tạo: <out_dir>/<split>/instances/*.inst, <out_dir>/manifest_<split>.csv, <out_dir>/manifest_<split>.meta.json
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from movingai import check_agents, read_map, read_scen, write_instance  # noqa: E402

FIELDS = ["instance_id", "split", "map", "scen_type", "scen_id", "k", "instance_path", "sha1"]


def sha1_of(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def portable_path(path: str, base_dir: str) -> str:
    """Đường dẫn tương đối so với base_dir (để repo chuyển máy được); khác ổ đĩa thì giữ tuyệt đối."""
    try:
        p = os.path.relpath(path, base_dir)
    except ValueError:
        p = os.path.abspath(path)
    return p.replace("\\", "/")


def scen_path(scen_root: str, scen_type: str, map_name: str, scen_id: int) -> str:
    # Cấu trúc khi giải nén từ MovingAI: scen-random/<map>-random-<id>.scen, scen-even/<map>-even-<id>.scen
    return os.path.join(scen_root, f"scen-{scen_type}", f"{map_name}-{scen_type}-{scen_id}.scen")


def build(cfg: dict, split: str, base_dir: str) -> tuple[list[dict], list[str]]:
    sp = cfg["splits"][split]
    maps_dir = os.path.join(base_dir, cfg["maps_dir"])
    scen_root = os.path.join(base_dir, cfg["scen_dir"])
    out_dir = os.path.join(base_dir, cfg["out_dir"])
    rows, warnings = [], []
    for map_name, map_cfg in cfg["maps"].items():
        map_path = os.path.join(maps_dir, f"{map_name}.map")
        grid = read_map(map_path)
        levels = map_cfg[sp["levels_key"]]
        for scen_id in sp["scen_ids"]:
            sfile = scen_path(scen_root, sp["scen_type"], map_name, scen_id)
            agents = read_scen(sfile)
            for k in levels:
                if k > len(agents):
                    warnings.append(f"{sfile}: chỉ có {len(agents)} agent < k={k}, bỏ qua")
                    continue
                chosen = agents[:k]
                errs = check_agents(grid, chosen)
                if errs:
                    warnings.append(f"{sfile} k={k}: " + "; ".join(errs[:3]))
                    continue
                iid = f"{map_name}-{sp['scen_type']}-{scen_id}-k{k}"
                ipath = os.path.join(out_dir, split, "instances", f"{iid}.inst")
                write_instance(ipath, map_path, chosen)
                rows.append({
                    "instance_id": iid, "split": split, "map": map_name,
                    "scen_type": sp["scen_type"], "scen_id": scen_id, "k": k,
                    "instance_path": portable_path(ipath, base_dir),
                    "sha1": sha1_of(ipath),
                })
    return rows, warnings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--base-dir", default=".", help="thư mục gốc để giải đường dẫn trong config")
    ap.add_argument("--force", action="store_true", help="cho phép ghi đè manifest test đã freeze")
    args = ap.parse_args(argv)

    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    out_dir = os.path.join(args.base_dir, cfg["out_dir"])
    manifest = os.path.join(out_dir, f"manifest_{args.split}.csv")
    if args.split == "test" and os.path.exists(manifest) and not args.force:
        print(f"{manifest} đã tồn tại (held-out đã freeze). Dùng --force nếu thật sự cần sinh lại.")
        return 2

    rows, warnings = build(cfg, args.split, args.base_dir)
    for w in warnings:
        print("CẢNH BÁO:", w)
    os.makedirs(out_dir, exist_ok=True)
    with open(manifest, "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        wr.writerows(rows)
    meta = {
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "config": cfg, "split": args.split, "num_instances": len(rows),
        "manifest_sha1": sha1_of(manifest), "warnings": warnings,
    }
    with open(manifest.replace(".csv", ".meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    per_map: dict[str, int] = {}
    for r in rows:
        per_map[r["map"]] = per_map.get(r["map"], 0) + 1
    print(f"Đã ghi {manifest}: {len(rows)} instance; theo map: {per_map}")
    return 0 if not warnings or args.split == "dev" else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows mặc định cp1252
    sys.exit(main())
