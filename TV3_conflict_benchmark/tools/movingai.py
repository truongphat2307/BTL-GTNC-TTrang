"""Đọc bản đồ (.map) và scenario (.scen) của MovingAI MAPF benchmark, ghi file instance (.inst).

Định dạng MovingAI (Stern et al. 2019, https://movingai.com/benchmarks/mapf.html):
  .map : "type octile" / "height H" / "width W" / "map" rồi H dòng, mỗi dòng W ký tự.
         Đi được: '.', 'G', 'S'. Bị chặn: '@', 'O', 'T', 'W'.
  .scen: dòng đầu "version 1", sau đó mỗi dòng 9 cột cách nhau bởi tab:
         bucket  map_name  width  height  start_x  start_y  goal_x  goal_y  optimal_length
         Toạ độ x = cột, y = hàng, gốc ở góc trên trái.
Trong MAPF, k agent của một instance là k dòng ĐẦU TIÊN của file .scen.
"""
from __future__ import annotations

import os
from collections import deque
from dataclasses import dataclass, field

PASSABLE = set(".GS")


@dataclass
class GridMap:
    name: str
    width: int
    height: int
    rows: list[str] = field(repr=False)

    def free(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height and self.rows[y][x] in PASSABLE

    def num_free(self) -> int:
        return sum(ch in PASSABLE for row in self.rows for ch in row)

    def bfs_distance(self, sx: int, sy: int, gx: int, gy: int) -> int | None:
        """Độ dài đường ngắn nhất 4 hướng (bỏ qua agent khác); None nếu không tới được."""
        if not (self.free(sx, sy) and self.free(gx, gy)):
            return None
        dist = {(sx, sy): 0}
        q = deque([(sx, sy)])
        while q:
            x, y = q.popleft()
            if (x, y) == (gx, gy):
                return dist[(x, y)]
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if self.free(nx, ny) and (nx, ny) not in dist:
                    dist[(nx, ny)] = dist[(x, y)] + 1
                    q.append((nx, ny))
        return None


@dataclass(frozen=True)
class ScenAgent:
    bucket: int
    map_name: str
    sx: int
    sy: int
    gx: int
    gy: int
    optimal_length: float


def read_map(path: str) -> GridMap:
    with open(path, encoding="utf-8") as f:
        lines = [ln.rstrip("\r\n") for ln in f]
    header: dict[str, str] = {}
    i = 0
    while i < len(lines) and lines[i].strip() != "map":
        parts = lines[i].split()
        if len(parts) == 2:
            header[parts[0]] = parts[1]
        elif parts:
            raise ValueError(f"{path}: dòng header lạ: {lines[i]!r}")
        i += 1
    if i == len(lines) or "height" not in header or "width" not in header:
        raise ValueError(f"{path}: thiếu header height/width/map")
    h, w = int(header["height"]), int(header["width"])
    rows = lines[i + 1 : i + 1 + h]
    if len(rows) != h or any(len(r) < w for r in rows):
        raise ValueError(f"{path}: số hàng/cột không khớp header {w}x{h}")
    name = os.path.splitext(os.path.basename(path))[0]
    return GridMap(name=name, width=w, height=h, rows=[r[:w] for r in rows])


def read_scen(path: str) -> list[ScenAgent]:
    with open(path, encoding="utf-8") as f:
        lines = [ln.rstrip("\r\n") for ln in f if ln.strip()]
    if not lines or not lines[0].lower().startswith("version"):
        raise ValueError(f"{path}: dòng đầu phải là 'version 1'")
    agents = []
    for n, ln in enumerate(lines[1:], start=2):
        cols = ln.split("\t") if "\t" in ln else ln.split()
        if len(cols) != 9:
            raise ValueError(f"{path}:{n}: cần 9 cột, có {len(cols)}")
        agents.append(ScenAgent(int(cols[0]), cols[1], int(cols[4]), int(cols[5]),
                                int(cols[6]), int(cols[7]), float(cols[8])))
    return agents


def check_agents(grid: GridMap, agents: list[ScenAgent], check_reachable: bool = False) -> list[str]:
    """Trả về danh sách lỗi (rỗng nếu hợp lệ): start/goal bị chặn, trùng start/goal,
    và (tùy chọn) goal không tới được bằng 4 hướng. Không so với optimal_length của
    MovingAI vì cột đó tính theo octile 8 hướng, còn nhóm dùng lưới 4 hướng."""
    errors = []
    starts, goals = set(), set()
    for i, a in enumerate(agents):
        if not grid.free(a.sx, a.sy):
            errors.append(f"agent {i}: start ({a.sx},{a.sy}) bị chặn")
        if not grid.free(a.gx, a.gy):
            errors.append(f"agent {i}: goal ({a.gx},{a.gy}) bị chặn")
        if (a.sx, a.sy) in starts:
            errors.append(f"agent {i}: trùng start")
        if (a.gx, a.gy) in goals:
            errors.append(f"agent {i}: trùng goal")
        starts.add((a.sx, a.sy))
        goals.add((a.gx, a.gy))
        if check_reachable and grid.bfs_distance(a.sx, a.sy, a.gx, a.gy) is None:
            errors.append(f"agent {i}: goal không tới được")
    return errors


def write_instance(path: str, map_path: str, agents: list[ScenAgent]) -> None:
    """Ghi file .inst mà C++ (instance_io.cpp) đọc được. Map ghi theo đường dẫn tương đối."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    try:
        rel = os.path.relpath(os.path.abspath(map_path), os.path.dirname(os.path.abspath(path)))
    except ValueError:  # Windows: map và instance khác ổ đĩa -> dùng đường dẫn tuyệt đối
        rel = os.path.abspath(map_path)
    rel = rel.replace("\\", "/")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("mapf-instance 1\n")
        f.write(f"map {rel}\n")
        f.write(f"agents {len(agents)}\n")
        for a in agents:
            f.write(f"{a.sx} {a.sy} {a.gx} {a.gy}\n")


def read_instance(path: str) -> tuple[str, list[tuple[int, int, int, int]]]:
    """Đọc lại file .inst (dùng trong test và mock solver)."""
    with open(path, encoding="utf-8") as f:
        lines = [ln.split() for ln in f if ln.strip()]
    if lines[0] != ["mapf-instance", "1"] or lines[1][0] != "map" or lines[2][0] != "agents":
        raise ValueError(f"{path}: sai định dạng .inst")
    map_path = os.path.join(os.path.dirname(path), lines[1][1])
    k = int(lines[2][1])
    agents = [tuple(int(v) for v in ln) for ln in lines[3 : 3 + k]]
    if len(agents) != k:
        raise ValueError(f"{path}: khai báo {k} agent nhưng có {len(agents)}")
    return map_path, agents  # type: ignore[return-value]
