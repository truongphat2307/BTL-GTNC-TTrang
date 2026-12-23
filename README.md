# BTL Giải thuật Nâng cao – Đề tài 9: MAPF với CBS và ECBS (phần TV3)

Repo này chứa phần việc của Thành viên 3: phát hiện và chọn conflict trong CBS
(First, Earliest, Cardinal-first dựa trên MDD), hạ tầng benchmark trên bộ MovingAI
và kết quả thí nghiệm ablation. Repo tổng hợp của cả nhóm nằm ở
[er1608/BTL_AA_final](https://github.com/er1608/BTL_AA_final).

Tài liệu này hướng dẫn cài đặt từ đầu: build, chạy test, tải dữ liệu, giải thử một bài,
chạy lại thí nghiệm và mô phỏng lời giải bằng PlanViz.

## Mục lục

1. [Cấu trúc repo](#1-cấu-trúc-repo)
2. [Yêu cầu hệ thống](#2-yêu-cầu-hệ-thống)
3. [Lấy mã nguồn](#3-lấy-mã-nguồn)
4. [Build và chạy test C++](#4-build-và-chạy-test-c)
5. [Cài thư viện Python và chạy test](#5-cài-thư-viện-python-và-chạy-test)
6. [Tải dữ liệu MovingAI](#6-tải-dữ-liệu-movingai)
7. [Giải thử một bài](#7-giải-thử-một-bài)
8. [Chạy lại thí nghiệm](#8-chạy-lại-thí-nghiệm)
9. [Mô phỏng bằng PlanViz (Windows, tùy chọn)](#9-mô-phỏng-bằng-planviz-windows-tùy-chọn)
10. [Xử lý lỗi thường gặp](#10-xử-lý-lỗi-thường-gặp)

## 1. Cấu trúc repo

| Đường dẫn | Nội dung |
|---|---|
| `TV3_conflict_benchmark/` | Mã nguồn phần TV3 (C++17 và Python) |
| `TV3_conflict_benchmark/src`, `include/` | Thư viện `mapf_conflict`: phát hiện, chọn conflict, MDD, đọc bài toán |
| `TV3_conflict_benchmark/harness/` | `cbs_tv3`: CBS tối ưu dùng để chạy thí nghiệm |
| `TV3_conflict_benchmark/tools/` | Tải dữ liệu, sinh manifest, chạy benchmark, thống kê, mô phỏng |
| `TV3_conflict_benchmark/tests/` | Test C++ (`test_conflict`, `test_cbs_oracle`) và test Python |
| `TV3_conflict_benchmark/data/manifest/` | Tập dev và tập test đã khóa (kèm mã băm SHA-1) |
| `TV3_conflict_benchmark/results/` | Kết quả thô (`*.jsonl`), bảng và hình (`report/`), bài minh họa (`demo/`) |
| `TV3_conflict_benchmark/docs/HUONG_DAN_TV3.md` | Ghi chú chi tiết về thiết kế và cách ghép với nhóm |
| `bao_cao/TV3/latex/` | Báo cáo phần TV3 bản LaTeX, dùng để ghép vào báo cáo chung (đọc nhanh: `xem_truoc_TV3.pdf`, cách ghép: `GHI_CHU_TV3.txt`) |
| `bao_cao/TV3/` | Bản tiểu luận trước đó (PDF và Word) |

Các lệnh từ mục 4 trở đi đều chạy trong thư mục `TV3_conflict_benchmark`, trừ khi ghi khác.

## 2. Yêu cầu hệ thống

| Thành phần | Windows | Linux / macOS |
|---|---|---|
| Trình biên dịch C++17 | Visual Studio 2022 Build Tools, workload *Desktop development with C++* (MSVC 19.4x) | GCC ≥ 9 hoặc Clang ≥ 10 |
| CMake | ≥ 3.16 | ≥ 3.16 |
| Ninja | Có sẵn trong Build Tools 2022 | Không bắt buộc |
| Python | ≥ 3.10 (cần 3.12 có Tcl/Tk nếu dùng PlanViz) | ≥ 3.10 |
| Git | Bất kỳ | Bất kỳ |

Dung lượng: repo khoảng 7 MB, dữ liệu MovingAI tải về thêm khoảng 80 MB sau khi giải nén.

## 3. Lấy mã nguồn

```powershell
git clone https://github.com/truongphat2307/BTL-GTNC-TTrang.git
cd BTL-GTNC-TTrang\TV3_conflict_benchmark
```

## 4. Build và chạy test C++

**Windows.** `build.bat` gọi môi trường MSVC, cấu hình CMake với Ninja, build ở chế độ Release
rồi chạy `ctest`:

```powershell
.\build.bat
```

Script giả định Build Tools nằm ở
`C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`. Nếu máy cài bản Community
hoặc Professional, xem [mục 10](#10-xử-lý-lỗi-thường-gặp).

**Linux / macOS:**

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure
```

Kết quả mong đợi: `100% tests passed, 0 tests failed out of 2`. Thư mục `build/` có các
chương trình:

| Chương trình | Dùng để |
|---|---|
| `cbs_tv3` | Giải một bài MAPF bằng CBS với chính sách chọn conflict tùy chọn |
| `test_conflict` | 16.247 phép kiểm tra cho bộ phát hiện conflict, MDD, phép thử cardinal và bảng conflict kế thừa |
| `test_cbs_oracle` | So CBS với lời giải tối ưu của oracle trên 400 bài nhỏ |
| `root_stats` | Thống kê nút gốc của CBS trên bài thật |

## 5. Cài thư viện Python và chạy test

Các công cụ chạy benchmark chỉ dùng thư viện chuẩn. Phần thống kê và vẽ hình cần numpy,
scipy và matplotlib. Nên dùng môi trường ảo:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Trên Linux/macOS thay dòng thứ hai bằng `source .venv/bin/activate`.

Chạy test Python:

```powershell
python -m unittest discover -s tests -v
```

Kết quả mong đợi: `Ran 10 tests ... OK`.

## 6. Tải dữ liệu MovingAI

Bản đồ và scenario MovingAI không nằm trong repo. Script dưới đây tải ba file zip
(bản đồ, scenario *random*, scenario *even*) từ
[movingai.com](https://movingai.com/benchmarks/mapf.html) và giải nén vào `data/movingai/`:

```powershell
python tools/fetch_movingai.py
```

Sau khi chạy xong sẽ có `data/movingai/mapf-map/`, `data/movingai/scen-random/` và
`data/movingai/scen-even/`. Thư mục này đã nằm trong `.gitignore`.

## 7. Giải thử một bài

Bài nhỏ đi kèm repo, không cần dữ liệu MovingAI:

```powershell
.\build\cbs_tv3.exe --instance tests/data/tiny.inst --conflict cardinal --timeout 10 --output build/tiny.json
```

Mở `build/tiny.json` sẽ thấy `"status":"solved"`, `"validity":"valid"`, `"soc":13`.

Bài MovingAI theo giao diện chung của nhóm (bản đồ random-32-32-20, scenario 1, 20 agent):

```powershell
.\build\cbs_tv3.exe --map data/movingai/mapf-map/random-32-32-20.map --scen data/movingai/scen-random/random-32-32-20-random-1.scen --agents 20 --conflict cardinal --timeout 60 --output build/r20.json --paths build/r20.paths
```

Kết quả mong đợi: `solved`, SOC 413, khoảng 130 nút CT. Các tham số chính:

| Tham số | Ý nghĩa |
|---|---|
| `--conflict first\|earliest\|cardinal` | Chính sách chọn conflict |
| `--timeout <giây>` | Giới hạn thời gian; khi hết giờ vẫn trả cận dưới hợp lệ |
| `--output <file.json>` | Kết quả theo bộ khóa JSON chung của nhóm (`status`, `soc`, `hl_expanded`, `runtime_s`, …) |
| `--paths <file>` | Ghi đường đi của từng agent, dùng cho validator và PlanViz |
| `--cardinal-scan full\|early` | Chỉ dùng với `cardinal`. `full` (mặc định, như thí nghiệm) phân loại mọi conflict; `early` dừng ở conflict cardinal đầu tiên, chọn ra đúng conflict đó (thử nghiệm, xem ghi chú dưới) |
| `--cardinal-ext none\|inc\|lazy\|all` | Phần mở rộng của Cardinal-first, không làm đổi cây CT. Mặc định `none`, xem mục dưới |

Trên Linux/macOS bỏ `.exe` và dùng `./build/cbs_tv3`.

### Phần mở rộng: chọn conflict tăng dần

Nút con của CT chỉ khác nút cha ở một agent, nên không cần dò và phân loại lại từ đầu:

| Mức | Bật thêm |
|---|---|
| `inc` | Kế thừa bảng conflict của nút cha, chỉ dò lại k−1 cặp có agent vừa đổi đường |
| `lazy` | `inc` + dừng ở conflict cardinal đầu tiên, các nút dùng chung MDD của cùng (agent, tập ràng buộc) |
| `all` | `lazy` + dùng lại bảng khoảng cách của tầng thấp khi dựng MDD |

Mã nguồn: `include/mapf/conflict_table.hpp`, `src/conflict_table.cpp`. Trên 450 bài của tập test
(60 giây, chạy xen kẽ với bản gốc), `all` cho cùng SOC và cùng số nút với `none` ở cả 356 bài cùng giải:

| Bản đồ | Giải được (none → all) | Tổng thời gian (giây) | Nhanh gấp | Riêng bước chọn |
|---|---|---|---|---|
| random-32-32-20 | 137 → 139 | 261,4 → 90,8 | 2,9 | 6,3 |
| maze-32-32-2 | 143 → 144 | 218,0 → 166,0 | 1,3 | 2,0 |
| warehouse-10-20-10-2-1 | 76 → 81 | 146,3 → 42,8 | 3,4 | 5,9 |
| Tổng | 356 → 364 | 625,7 → 299,6 | 2,1 | 4,2 |

Phần mở rộng tắt theo mặc định nên `group_solver` và bản vá Bypass của nhóm không bị ảnh hưởng.
Hiện chưa dùng chung `--cardinal-ext` với Bypass.

Ý tưởng kế thừa conflict và lưu MDD theo tập ràng buộc đã có trong
[CBSH2-RTC](https://github.com/Jiaoyang-Li/CBSH2-RTC).

### Ghi chú về `--cardinal-scan early`

`mapf-cbs-core` dừng ở conflict cardinal đầu tiên
thay vì phân loại hết. Hai cách luôn chọn cùng một conflict (test `cardinal_early_matches_full`
kiểm trên 500 bộ đường ngẫu nhiên), nên cây CT giống hệt. Tuy vậy, khi dừng sớm, MDD của
các agent chưa được xét không được dựng ở nút cha; hai nút con kế thừa cache rỗng rồi mỗi
bên tự dựng lại. Đo trên 10 bài Cardinal-first chạy lâu nhất của tập test (timeout 60 giây),
ở 7 bài cả hai chế độ cùng giải, `early` giảm 44% số lần phân loại và khoảng 19% tổng thời
gian nhưng dựng nhiều MDD hơn 23%; một bài `full` giải được trong 47 giây còn `early` hết
giờ. Mức lợi không ổn định nên mặc định giữ cách phân loại hết như thí nghiệm.

## 8. Chạy lại thí nghiệm

Tập test (450 bài: 3 bản đồ × 6 mức số agent × 25 scenario) đã được sinh sẵn và khóa trong
`data/manifest/manifest_test.csv`. Không cần sinh lại; lệnh `make_manifest.py --split test`
sẽ từ chối ghi đè nếu không có `--force`.

Chạy thử vài bài để kiểm tra cấu hình:

```powershell
python tools/run_benchmark.py --manifest data/manifest/manifest_test.csv --solvers configs/solvers_ablation.json --exe build/cbs_tv3 --out build/smoke.jsonl --timeout 10 --workers 2 --limit 2
```

Chạy đầy đủ 1.350 lần (3 chính sách × 450 bài, giới hạn 60 giây). Với 3 tiến trình song song
mất khoảng 3–4 giờ trên laptop; chạy lại cùng lệnh sẽ bỏ qua các lần đã có trong file `--out`:

```powershell
python tools/run_benchmark.py --manifest data/manifest/manifest_test.csv --solvers configs/solvers_ablation.json --exe build/cbs_tv3 --out results/ablation_test.jsonl --timeout 60 --workers 3
```

Tạo bảng, kiểm định và hình từ kết quả (có thể chạy ngay trên file kết quả đã có trong repo):

```powershell
python tools/ablation_report.py --results results/ablation_test.jsonl --out-dir results/report
```

Lệnh này ghi các file `table_by_level.csv`, `paired_tests.csv`, `mcnemar_by_level.csv`,
`time_per_node.csv`, `loglog_slopes.csv` và các hình `fig_*.png` vào `results/report/`.
Số nút CT là đại lượng tất định nên chạy lại sẽ ra đúng như báo cáo; thời gian chạy thay đổi theo máy.

Thí nghiệm phần mở rộng (lệnh đầu khoảng 2 giờ với 3 tiến trình, lệnh thứ hai chạy riêng từng mức
trên các bài cả hai cấu hình cùng giải):

```powershell
python tools/run_benchmark.py --manifest data/manifest/manifest_test.csv --solvers configs/solvers_extension.json --only-solvers cardinal-none cardinal-all --exe build/cbs_tv3 --out results/extension_test.jsonl --timeout 60 --workers 3
```

```powershell
python tools/run_benchmark.py --manifest data/manifest/manifest_extension_steps.csv --solvers configs/solvers_extension.json --exe build/cbs_tv3 --out results/extension_steps.jsonl --timeout 60 --workers 3
```

```powershell
python tools/extension_report.py --main results/extension_test.jsonl --steps results/extension_steps.jsonl --out-dir results/report
```

Lệnh cuối báo lỗi nếu có bài nào phần mở rộng cho SOC hoặc số nút khác bản gốc.

Các lệnh cho tập dev (chạy thử, chọn mức số agent) và các bước khác nằm trong
[docs/HUONG_DAN_TV3.md](TV3_conflict_benchmark/docs/HUONG_DAN_TV3.md).

## 9. Mô phỏng bằng PlanViz (Windows, tùy chọn)

Phần này dùng [PlanViz](https://github.com/MAPF-Competition/PlanViz) để xem chuyển động của
từng agent, cùng validator và bộ xuất của TV4 trong repo tổng hợp. Trên Linux, xem
`multi_agent_path/README.md` của repo tổng hợp.

**Bước 1.** Từ thư mục gốc của repo này, lấy repo tổng hợp. Commit dưới đây là phiên bản đã
dùng để kiểm tra hướng dẫn:

```powershell
git clone --recurse-submodules https://github.com/er1608/BTL_AA_final.git khoa_reference
git -C khoa_reference checkout 1a1de2baa649967d9620cf1e66f6479671f3ea6b
git -C khoa_reference submodule update --init --recursive
```

**Bước 2.** Trong `TV3_conflict_benchmark`, tải PlanViz và cài môi trường Python riêng cho viewer:

```powershell
git clone https://github.com/MAPF-Competition/PlanViz.git third_party/PlanViz
git -C third_party/PlanViz checkout d89952442e1aba284804e2fc4f02705194b886c2
python -m venv .venv-planviz
.\.venv-planviz\Scripts\python.exe -m pip install -r third_party/PlanViz/requirements.txt
```

**Bước 3.** Mở **x64 Native Tools Command Prompt for VS 2022**, vào `TV3_conflict_benchmark`
và build validator của TV4:

```bat
cmake -S ../khoa_reference/multi_agent_path -B build/tv4 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/tv4 --target tv4_cli
```

**Bước 4.** Quay lại PowerShell, trong `TV3_conflict_benchmark`:

```powershell
.\simulate.bat
```

Script chạy CBS, kiểm tra lời giải bằng validator của TV4, xuất `map.map` và `plan.json`
vào `build/planviz/` rồi mở cửa sổ PlanViz. Trong viewer dùng Play/Pause, Next/Prev và Reset
để xem từng bước. Mặc định là bài `tests/data/tiny.inst` (SOC 13, makespan 7) với Cardinal-first.
Các tùy chọn:

```powershell
.\simulate.bat -Instance data/manifest/test/instances/random-32-32-20-random-1-k25.inst -Policy first
.\simulate.bat -Instance tests/data/tiny.inst -Policy earliest -ExportOnly
```

`-Policy` nhận `first`, `earliest` hoặc `cardinal`; `-ExportOnly` chỉ xuất file, không mở viewer.
Bài minh họa random-32-32-20 với 25 agent đã có sẵn kết quả trong `results/demo/`.
Launcher chỉ đặt execution policy cho tiến trình PowerShell đang chạy, không đổi cấu hình Windows.
Các thư mục `khoa_reference/`, `third_party/`, `.venv-planviz/` và `build/` đều nằm trong `.gitignore`.

## 10. Xử lý lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `build.bat` báo không tìm thấy `cmake`, `ninja` hoặc `cl` | Build Tools không ở đường dẫn mặc định. Mở **x64 Native Tools Command Prompt for VS 2022** rồi chạy các lệnh CMake ở mục 4 phần Linux, thêm `-G Ninja` vào lệnh cấu hình; hoặc sửa đường dẫn `vcvars64.bat` trong `build.bat` (bản Community nằm ở `...\2022\Community\VC\Auxiliary\Build\vcvars64.bat`) |
| Script Python báo `UnicodeDecodeError` hoặc in sai tiếng Việt trên Windows | Đặt `$env:PYTHONUTF8 = "1"` trong PowerShell trước khi chạy |
| `run_benchmark.py` báo thiếu file `.map` hoặc `.scen` | Chưa chạy mục 6, hoặc dữ liệu nằm chỗ khác; truyền `--maps-dir` và `--scen-dir` |
| `ablation_report.py` báo thiếu `numpy`, `scipy` hoặc `matplotlib` | Kích hoạt môi trường ảo và chạy lại `pip install -r requirements.txt` |
| `simulate.bat` báo `Missing build/tv4/tv4_cli.exe` hoặc `planviz.py` | Chưa làm bước 1 hoặc bước 3 ở mục 9 |
| PlanViz báo lỗi `tkinter` | Cài lại Python 3.12 từ python.org, chọn cài kèm *tcl/tk and IDLE* |
| Nhiều bài hết giờ hơn trong báo cáo | Thời gian phụ thuộc máy; cắm sạc, đóng ứng dụng khác, hoặc dùng `--mode controlled` (một tiến trình) |
