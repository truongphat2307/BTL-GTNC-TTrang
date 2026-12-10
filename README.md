# BTL Giải thuật nâng cao – Đề tài 9: MAPF với CBS và ECBS

Kho mã nguồn chung của nhóm.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `TV3_conflict_benchmark/` | Phần TV3: phát hiện và chọn conflict (First, Earliest, Cardinal-first), MDD, công cụ dữ liệu MovingAI, runner benchmark, kết quả ablation |
| `bao_cao/TV3/` | Báo cáo phần TV3 (PDF và Word) |

Hướng dẫn chi tiết phần TV3: [TV3_conflict_benchmark/docs/HUONG_DAN_TV3.md](TV3_conflict_benchmark/docs/HUONG_DAN_TV3.md).

Bản đồ MovingAI không được đưa lên kho để giảm dung lượng. Tải lại bằng:

```bash
cd TV3_conflict_benchmark
python tools/fetch_movingai.py
```

## Mô phỏng bằng PlanViz trên Windows

Dùng source [PlanViz](https://github.com/MAPF-Competition/PlanViz) và bộ xuất/validator
của [repo Khoa](https://github.com/er1608/BTL_AA_final).
Hướng dẫn Linux nằm trong `multi_agent_path/README.md` của repo đó.
PlanViz hiển thị đường đi đã giải; dùng Play/Pause, Next/Prev và Reset để xem từng bước.

Chạy từ gốc repo này bằng PowerShell (Python 3.12 có Tcl/Tk, Git, CMake,
Ninja và MSVC Build Tools 2022):

```powershell
git clone --recurse-submodules https://github.com/er1608/BTL_AA_final.git khoa_reference
git -C khoa_reference checkout 1a1de2baa649967d9620cf1e66f6479671f3ea6b
git -C khoa_reference submodule update --init --recursive
```

Commit trên là phiên bản repo Khoa đã dùng để kiểm tra hướng dẫn này.

```powershell
cd TV3_conflict_benchmark
.\build.bat
git clone https://github.com/MAPF-Competition/PlanViz.git third_party/PlanViz
git -C third_party/PlanViz checkout d89952442e1aba284804e2fc4f02705194b886c2
python -m venv .venv-planviz
.\.venv-planviz\Scripts\python.exe -m pip install -r third_party/PlanViz/requirements.txt
```

Trong **x64 Native Tools Command Prompt for VS 2022**, từ thư mục
`TV3_conflict_benchmark`, build validator TV4:

```bat
cmake -S ../khoa_reference/multi_agent_path -B build/tv4 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/tv4 --target tv4_cli
```

Sau đó trở lại PowerShell, trong `TV3_conflict_benchmark`:

```powershell
.\simulate.bat
.\simulate.bat -Instance tests/data/tiny.inst -Policy earliest -ExportOnly
```

Script chạy CBS, lưu lời giải và paths vào `build/planviz/`, kiểm tra độc lập bằng
TV4 rồi xuất `map.map` và `plan.json` cho viewer. Mẫu `tiny.inst` có SOC 13,
makespan 7. Chọn policy `first`, `earliest` hoặc `cardinal`.
Các thư mục source tải về, virtualenv và build đã được ignore, không đưa vào commit.
Launcher chỉ đặt execution policy cho tiến trình PowerShell đang chạy script,
không thay đổi cấu hình Windows.
