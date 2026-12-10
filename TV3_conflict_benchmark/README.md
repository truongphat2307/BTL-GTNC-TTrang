# Topic 9 MAPF: phần TV3 (Conflict-Aware CBS + benchmark)

Phần TV3 phụ trách:

- Thư viện C++17 `mapf_conflict`:
  - phát hiện vertex/edge conflict;
  - chọn conflict theo First / Earliest / Cardinal-first;
  - MDD;
  - đọc instance.
- Công cụ Python:
  - đọc MovingAI;
  - sinh manifest dev/test;
  - runner có resume;
  - tổng hợp pilot/ablation;
  - ghi cấu hình máy.

Hướng dẫn cài đặt từng bước (build, test, tải dữ liệu, chạy thí nghiệm, PlanViz): xem
[README ở thư mục gốc](../README.md). Ghi chú thiết kế và cách ghép với nhóm:
[docs/HUONG_DAN_TV3.md](docs/HUONG_DAN_TV3.md).

## Build và test nhanh

Windows (MSVC Build Tools 2022):

```bat
build.bat
```

Linux/macOS:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build && ctest --test-dir build --output-on-failure
```

Test Python (Python ≥ 3.10; phần thống kê cần thêm `pip install -r requirements.txt`):

```bash
python -m unittest discover -s tests -v
```

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `include/mapf/types.hpp` | Grid, Agent, Instance, Path, `path_cost` (đề xuất, chờ TV1 chốt W1) |
| `include/mapf/conflict.hpp`, `src/conflict.cpp` | `detect_all`, `select_conflict` (First / Earliest / Cardinal-first) |
| `include/mapf/mdd.hpp`, `src/mdd.cpp` | `build_mdd`, phân loại cardinal / semi / non-cardinal |
| `include/mapf/instance_io.hpp`, `src/instance_io.cpp` | đọc `.map` MovingAI và `.inst` |
| `tools/movingai.py` | parser `.map` / `.scen`, ghi `.inst` |
| `tools/make_manifest.py` | sinh manifest dev (scenario even) / test (scenario random, freeze) |
| `tools/run_benchmark.py` | chạy executable theo giao diện chung `--map --scen --agents` (như `mapf_solver` của TV1) theo manifest, lưu JSONL, resume, 2 chế độ chạy |
| `tools/results_schema.py` | đọc kết quả theo schema chung (`status=solved`, `hl_expanded`, ...) và cả schema cũ của TV3 |
| `tools/ablation_report.py` | bảng, hình, kiểm định theo scenario (Wilcoxon, McNemar từng mức, hiệu chỉnh Holm) |
| `tools/export_tv4_csv.py` | xuất CSV cho `scripts/analyze_results.py` của TV4 |
| `tools/summarize.py` | bảng pilot chọn mức k; CSV so sánh cặp cho TV4 |
| `tools/machine_info.py` | ghi cấu hình máy benchmark |
| `tools/fetch_movingai.py` | tải MovingAI về `data/movingai/` |
| `configs/` | cấu hình map/mức k (ví dụ) và danh sách solver |
| `tests/` | test C++, test Python, solver giả `mock_solver.py` |
| `tests/root_stats.cpp` → `build/root_stats` | kiểm tra trên instance thật: nút gốc CBS (số conflict, cardinal), LB độc lập; dùng đúng giao diện dòng lệnh của executable chung |
