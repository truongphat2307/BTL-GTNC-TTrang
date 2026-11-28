"""Tải bộ MovingAI MAPF benchmark (map + scenario random + even) về data/movingai/.

  python tools/fetch_movingai.py

Nguồn: https://movingai.com/benchmarks/mapf.html (Stern et al., SoCS 2019).
Nếu link đổi, tải tay 3 file zip trên trang đó rồi giải nén vào data/movingai/
sao cho có: data/movingai/mapf-map/*.map, data/movingai/scen-random/*.scen, data/movingai/scen-even/*.scen
"""
from __future__ import annotations

import os
import sys
import urllib.request
import zipfile

BASE = "https://movingai.com/benchmarks/mapf/"
FILES = {
    "mapf-map.zip": "mapf-map",
    "mapf-scen-random.zip": "scen-random",
    "mapf-scen-even.zip": "scen-even",
}


def main() -> int:
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "movingai")
    os.makedirs(root, exist_ok=True)
    for name, folder in FILES.items():
        target = os.path.join(root, folder)
        if os.path.isdir(target) and os.listdir(target):
            print(f"Đã có {target}, bỏ qua")
            continue
        zpath = os.path.join(root, name)
        print(f"Tải {BASE + name} ...")
        urllib.request.urlretrieve(BASE + name, zpath)
        with zipfile.ZipFile(zpath) as z:
            # mapf-map.zip chứa file .map nằm phẳng (không có thư mục con) -> giải nén thẳng vào target;
            # hai zip scen đã có sẵn thư mục scen-random/ và scen-even/.
            flat = all("/" not in n.rstrip("/") for n in z.namelist())
            z.extractall(target if flat else root)
        os.remove(zpath)
        if not os.path.isdir(target):
            print(f"CẢNH BÁO: sau khi giải nén không thấy thư mục {target}; kiểm tra cấu trúc zip và đổi tên cho đúng.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows mặc định cp1252
    sys.exit(main())
