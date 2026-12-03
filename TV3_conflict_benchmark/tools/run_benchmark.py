"""Runner benchmark: chạy executable chung của nhóm trên từng dòng manifest, lưu từng run, hỗ trợ resume.

Mặc định (--call-style movingai) runner gọi executable theo giao diện chung của nhóm (mapf-cbs-core):
  --map <file.map> --scen <file.scen> --agents <k> --solver <cbs|ecbs> --w <float> --seed <int>
  --timeout <giây> --output <file.json>  [+ args riêng của từng solver, vd --conflict cardinal]
Kiểu cũ (--call-style instance) truyền --instance <file.inst> thay cho ba tham số đầu.
Executable ghi một JSON object ra --output, tối thiểu có "status". Runner chuẩn hóa status về bộ chung
solved | timeout | no_solution | resource_limit | invalid | error (tên cũ success/infeasible/memout vẫn đọc được);
status gốc giữ ở "status_raw", toàn bộ JSON giữ ở "result".

Ví dụ:
  python tools/run_benchmark.py --manifest data/manifest/manifest_dev.csv --solvers configs/solvers_ablation.json \
      --exe build/cbs_tv3 --out results/pilot_dev.jsonl --timeout 15 --workers 3
  # chế độ B (runtime sạch): --mode controlled  (ép 1 worker)

Mỗi run có run_id = instance_id|tên solver|seed. Chạy lại cùng lệnh sẽ bỏ qua các run đã có trong --out.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results_schema import normalize_status  # noqa: E402

GRACE_SECONDS = 10  # thời gian chờ thêm trước khi kill tiến trình quá hạn


def load_manifest(path: str, split: str | None, maps: list[str] | None, ks: list[int] | None) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        if split and r["split"] != split:
            continue
        if maps and r["map"] not in maps:
            continue
        if ks and int(r["k"]) not in ks:
            continue
        out.append(r)
    return out


def load_done(out_path: str, retry_failed: bool) -> set[str]:
    done: set[str] = set()
    if not os.path.exists(out_path):
        return done
    with open(out_path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = json.loads(ln)
            except json.JSONDecodeError:
                continue  # dòng ghi dở khi máy tắt đột ngột
            if retry_failed and rec.get("runner_status") in ("crash", "killed"):
                continue
            done.add(rec["run_id"])
    return done


def plan_runs(instances: list[dict], solvers: list[dict], seeds: list[int]) -> list[tuple[dict, dict, int]]:
    """Xen kẽ solver theo instance (không chạy hết solver A rồi mới tới B), và xoay vòng thứ tự
    solver giữa các instance để không solver nào luôn chạy đầu tiên (giảm thiên lệch nhiệt/cache)."""
    runs = []
    n = len(solvers)
    for idx, inst in enumerate(instances):
        order = [solvers[(idx + j) % n] for j in range(n)]
        for seed in seeds:
            for s in order:
                runs.append((inst, s, seed))
    return runs


def resolve_exe(exe: list[str]) -> list[str] | None:
    """Đổi phần tử đầu thành đường dẫn tuyệt đối. Cần thiết trên Windows: CreateProcess không
    chạy được đường dẫn tương đối kiểu 'build/mapf_solver.exe'."""
    first = exe[0]
    for cand in (first, first + ".exe"):
        if os.path.isfile(cand):
            return [os.path.abspath(cand)] + list(exe[1:])
    found = shutil.which(first)
    return [found] + list(exe[1:]) if found else None


def instance_args(inst: dict, base_dir: str, call_style: str, maps_dir: str, scen_dir: str) -> list[str]:
    if call_style == "instance":
        return ["--instance", os.path.join(base_dir, inst["instance_path"])]
    m, t, i = inst["map"], inst["scen_type"], inst["scen_id"]
    return ["--map", os.path.join(base_dir, maps_dir, f"{m}.map"),
            "--scen", os.path.join(base_dir, scen_dir, f"scen-{t}", f"{m}-{t}-{i}.scen"),
            "--agents", str(inst["k"])]


def run_one(exe: list[str], base_dir: str, inst: dict, solver: dict, seed: int, timeout: float,
            call_style: str = "movingai", maps_dir: str = "data/movingai/mapf-map",
            scen_dir: str = "data/movingai") -> dict:
    run_id = f"{inst['instance_id']}|{solver['name']}|{seed}"
    fd, out_json = tempfile.mkstemp(prefix="mapf_", suffix=".json")
    os.close(fd)
    os.remove(out_json)
    cmd = list(exe) + instance_args(inst, base_dir, call_style, maps_dir, scen_dir) + [
        "--solver", solver["solver"],
        "--w", str(solver.get("w", 1.0)),
        "--seed", str(seed),
        "--timeout", str(timeout),
        "--output", out_json,
    ] + [str(a) for a in solver.get("args", [])]
    rec: dict = {
        "run_id": run_id, "instance_id": inst["instance_id"], "split": inst["split"], "map": inst["map"],
        "scen_type": inst["scen_type"], "scen_id": int(inst["scen_id"]), "k": int(inst["k"]),
        "instance_sha1": inst.get("sha1"), "solver_name": solver["name"], "solver": solver["solver"],
        "w": solver.get("w", 1.0), "seed": seed, "timeout_s": timeout, "cmd": cmd,
    }
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + GRACE_SECONDS)
        rec["returncode"] = proc.returncode
        rec["stderr_tail"] = proc.stderr[-500:]
        rec["runner_status"] = "ok"
    except subprocess.TimeoutExpired:
        rec["returncode"] = None
        rec["runner_status"] = "killed"  # solver không tự dừng đúng timeout: cần báo owner solver
    except OSError as e:  # không khởi động được tiến trình: ghi lại, không làm sập cả batch
        rec["returncode"] = None
        rec["runner_status"] = "crash"
        rec["stderr_tail"] = f"không chạy được executable: {e}"
    rec["wall_time_s"] = round(time.perf_counter() - t0, 4)

    result = None
    if os.path.exists(out_json):
        try:
            with open(out_json, encoding="utf-8") as f:
                result = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            rec["parse_error"] = str(e)
        finally:
            os.remove(out_json)
    if result is None:
        if rec["runner_status"] == "ok":
            rec["runner_status"] = "crash"
        rec["status"] = "timeout" if rec["runner_status"] == "killed" else "error"
    else:
        rec["result"] = result
        rec["status_raw"] = result.get("status", "error")
        rec["status"] = normalize_status(result)
    rec["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--solvers", required=True, help="file JSON: danh sách {name, solver, w?, args?}")
    ap.add_argument("--exe", required=True, nargs="+", help="executable (có thể kèm tiền tố, vd: python mock.py)")
    ap.add_argument("--out", required=True, help="file .jsonl, mỗi dòng một run")
    ap.add_argument("--base-dir", default=".", help="gốc của các đường dẫn dữ liệu")
    ap.add_argument("--call-style", choices=["movingai", "instance"], default="movingai",
                    help="movingai = --map/--scen/--agents (giao diện chung); instance = --instance file.inst")
    ap.add_argument("--maps-dir", default="data/movingai/mapf-map", help="thư mục file .map (với --call-style movingai)")
    ap.add_argument("--scen-dir", default="data/movingai", help="thư mục chứa scen-random/, scen-even/")
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--mode", choices=["throughput", "controlled"], default="throughput",
                    help="controlled = chế độ B: 1 worker, dùng cho so sánh runtime")
    ap.add_argument("--split", choices=["dev", "test"])
    ap.add_argument("--maps", nargs="+")
    ap.add_argument("--ks", type=int, nargs="+")
    ap.add_argument("--only-solvers", nargs="+", help="chỉ chạy các tên solver này")
    ap.add_argument("--limit", type=int, help="chỉ chạy N run đầu (thử nhanh)")
    ap.add_argument("--retry-failed", action="store_true", help="chạy lại các run crash/killed")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    exe = resolve_exe(args.exe)
    if exe is None:
        print(f"Không tìm thấy executable: {args.exe[0]} (đã build chưa? đường dẫn có đúng không?)")
        return 2
    with open(args.solvers, encoding="utf-8") as f:
        solvers = json.load(f)
    if args.only_solvers:
        solvers = [s for s in solvers if s["name"] in args.only_solvers]
    workers = 1 if args.mode == "controlled" else max(1, args.workers)

    instances = load_manifest(args.manifest, args.split, args.maps, args.ks)
    runs = plan_runs(instances, solvers, args.seeds)
    done = load_done(args.out, args.retry_failed)

    def key(r: tuple[dict, dict, int]) -> str:
        return f"{r[0]['instance_id']}|{r[1]['name']}|{r[2]}"

    todo = [r for r in runs if key(r) not in done]
    already = len(runs) - len(todo)
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(instances)} instance x {len(solvers)} solver x {len(args.seeds)} seed = {len(runs)} run; "
          f"đã có {already}, sẽ chạy {len(todo)} (workers={workers}, mode={args.mode})")
    if args.dry_run or not todo:
        return 0

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    lock = threading.Lock()
    counts: dict[str, int] = {}
    with open(args.out, "a", encoding="utf-8") as out, ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_one, exe, args.base_dir, inst, s, seed, args.timeout,
                                                args.call_style, args.maps_dir, args.scen_dir) for inst, s, seed in todo]
        for n, fut in enumerate(as_completed(futs), start=1):
            rec = fut.result()
            rec["workers"] = workers
            rec["mode"] = args.mode
            with lock:
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
            counts[rec["status"]] = counts.get(rec["status"], 0) + 1
            if n % 10 == 0 or n == len(futs):
                print(f"  {n}/{len(futs)}  {counts}", flush=True)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows mặc định cp1252
    sys.exit(main())
