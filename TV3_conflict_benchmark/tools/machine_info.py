"""Ghi cấu hình máy benchmark (việc W1 của TV3 + TV4). Chạy trên từng máy sẽ dùng để benchmark:

  python tools/machine_info.py --out results/machine_<tên>.json

Tự lấy CPU, số lõi vật lý / luồng logic, RAM, OS, Python. Các mục máy không tự đọc được
(compiler, cờ -O3, turbo/governor, tản nhiệt, lịch máy trống) để trống cho người chạy điền tay.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys


def _run(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def cpu_info() -> dict:
    info = {"cpu_model": platform.processor(), "logical_threads": os.cpu_count(), "physical_cores": None}
    try:
        import psutil  # type: ignore

        info["physical_cores"] = psutil.cpu_count(logical=False)
        info["ram_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
    except ImportError:
        pass
    system = platform.system()
    if system == "Windows":
        out = _run(["powershell", "-NoProfile", "-Command",
                    "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | ConvertTo-Json;"
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"])
        lines = out.splitlines()
        try:
            mem = int(lines[-1])
            cpus = json.loads("\n".join(lines[:-1]))
            cpus = cpus if isinstance(cpus, list) else [cpus]
            info["cpu_model"] = cpus[0]["Name"].strip()
            info["physical_cores"] = sum(c["NumberOfCores"] for c in cpus)
            info["max_clock_mhz"] = cpus[0]["MaxClockSpeed"]
            info["ram_gb"] = round(mem / 2**30, 1)
        except (ValueError, KeyError, IndexError, json.JSONDecodeError):
            pass
    elif system == "Linux":
        out = _run(["lscpu"])
        for ln in out.splitlines():
            k, _, v = ln.partition(":")
            v = v.strip()
            if k == "Model name":
                info["cpu_model"] = v
            elif k == "Core(s) per socket":
                info["_cores_per_socket"] = int(v)
            elif k == "Socket(s)":
                info["_sockets"] = int(v)
        if "_cores_per_socket" in info:
            info["physical_cores"] = info.pop("_cores_per_socket") * info.pop("_sockets", 1)
        try:
            with open("/proc/meminfo") as f:
                info["ram_gb"] = round(int(f.readline().split()[1]) / 2**20, 1)
        except OSError:
            pass
        gov = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"
        if os.path.exists(gov):
            with open(gov) as f:
                info["cpu_governor"] = f.read().strip()
    elif system == "Darwin":
        info["cpu_model"] = _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or info["cpu_model"]
        info["physical_cores"] = int(_run(["sysctl", "-n", "hw.physicalcpu"]) or 0) or None
        info["ram_gb"] = round(int(_run(["sysctl", "-n", "hw.memsize"]) or 0) / 2**30, 1)
    return info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default=platform.node(), help="tên máy dùng trong báo cáo")
    args = ap.parse_args(argv)
    data = {
        "machine_name": args.name,
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": sys.version.split()[0],
        **cpu_info(),
        "dien_tay": {
            "compiler_and_version": "", "build_flags": "Release (-O3 hoặc /O2)",
            "turbo_or_governor": "", "storage": "", "cooling_notes": "",
            "available_schedule": "", "recommended_workers": "<= physical_cores - 1",
        },
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows mặc định cp1252
    sys.exit(main())
