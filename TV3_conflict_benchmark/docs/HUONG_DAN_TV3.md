# Hướng dẫn phần TV3: Conflict-Aware CBS, MovingAI và benchmark

Tài liệu này dành cho TV3. Nó gồm 7 phần:

- những gì đã có trong thư mục này;
- những gì phải chốt với nhóm;
- việc từng tuần;
- cách giải thích thuật toán khi viết báo cáo và quay video.

Căn cứ của tài liệu:

- Kế hoạch V4: mục 2, 3, 5, 6, 8 và 10.
- File góp ý: đề xuất 5, 6, 15 và 19.

---

## 1. Trạng thái hiện tại

| Hạng mục (theo kế hoạch V4) | Trạng thái |
|---|---|
| Vertex/edge conflict detector | **Xong**, có test, kể cả stay-at-target, va chạm lúc t=0 và trường hợp following |
| First / Earliest selection (P0) | **Xong**, có test và test đối chiếu brute-force 300 bộ path ngẫu nhiên |
| Cardinal-first + MDD (P0 mục tiêu theo đề xuất 6) | **Xong phần TV3**. `mapf-cbs-core` của TV1 đã có `build_mdd` riêng: TV1 chỉ cần truyền hàm phân loại dùng MDD đó vào `select_conflict` (mục 2.3) |
| MovingAI parser (.map, .scen) | **Xong**, có test trên dữ liệu giả cùng định dạng |
| Manifest dev / test, freeze held-out | **Xong**, có test |
| Runner (resume, timeout, crash, xen kẽ solver, 2 chế độ A/B) | **Xong**, test với solver giả |
| Ghi cấu hình máy (W1) | **Xong**, đã thử trên máy anh: i7-1165G7, 4 lõi vật lý / 8 luồng, 15,8 GB RAM |
| Tích hợp vào CBS của nhóm | **Xong (TV4 tích hợp)**: trong repo tổng hợp, `multi_agent_path/build-team/group_solver` dùng A* của TV1 và `select_conflict`/MDD của TV3 (bản sao đổi namespace); `tv4_cbs` là harness TV3 có thêm Bypass. Đã kiểm tra trên máy anh (MSVC): test TV3 341/341, oracle 0 lỗi, 5.000 phép đối chiếu đếm conflict của TV4 khớp. `group_solver` dùng `sys/resource.h` nên chỉ build được trên Linux. Việc còn lại: chạy lại tập test TV3 bằng `group_solver` (cùng giao diện, chỉ đổi `--exe`) |
| Tải MovingAI thật | **Xong**, ngày 11/11. 33 map và 1.650 file scen (random + even) đều đọc được, không lỗi. Mẫu 3.250 agent: khoảng cách BFS 4 hướng luôn ≥ cột octile của MovingAI, đúng như lý thuyết |
| Manifest dev | **Xong**: `data/manifest/manifest_dev.csv`, gồm 95 instance |
| Manifest test | **Xong, đã freeze** ngày 19/11: `data/manifest/manifest_test.csv`, 450 instance (3 map × 6 mức × 25), SHA-1 `ad71c90315b0436e9f7db80df4c081affee9e2f9`. Mức k chọn chỉ từ pilot dev (`configs/benchmark.json`) |
| Chạy thử end-to-end | **Xong** với `build/root_stats`. Đây là công cụ kiểm tra, không phải solver: nó dựng nút gốc của CBS, đếm conflict, phân loại cardinal và tính LB độc lập. Runner chạy 285 run dev và 450 run test, tất cả ok |
| Pilot thật (CBS / ECBS) | **Xong với CBS harness của TV3** (`build/cbs_tv3`): pilot dev 285 run (15 s) và ablation test 1.350 run (60 s), 0 lời giải sai, 0 crash. Kết quả ở `results/report/` và mục 7 của report. Phần ECBS và CBS chính thức vẫn cần executable của TV1/TV2 |
| Related Work / NP-hardness, phân tích conflict priority | **Xong**, trong report TV3 (bản PDF: `D:\Master\GTNC\Bao_cao_TV3_Topic9_MAPF.pdf`) |

Kết quả build và test hiện tại:

- C++ (MSVC 19.44, `/W4`): 15 nhóm test, 341 phép kiểm tra, đều pass.
- Python: 10 test, đều pass.
- Kiểm tra độc lập (04–10/12): lời giải random-32-32-20 kịch bản 1, k = 25 của First và Cardinal-first được validator TV4 (`scripts/audit.py --paths-format tv1`) xác nhận hợp lệ, SOC 528, makespan 48; đã xuất sang PlanViz bằng `scripts/planviz.py`.
- Oracle CBS (`test_cbs_oracle`): 332 instance có nghiệm khớp optimum, 68 vô nghiệm, 0 lỗi.

---

## 2. Những điểm phải chốt với TV1 / TV2 / TV4 ở tuần 1

Code trong thư mục này là **đề xuất API**. Owner theo bảng mục 3 của V4:

- **TV1** là owner của MAPF spec và SOC.
- **TV3** là owner của `Conflict`, `detect()` và `select_conflict()`.

Mang 5 điểm sau ra buổi chốt W1.

### 2.1. Kiểu dữ liệu (`include/mapf/types.hpp`)

- `Vertex = int`, tính bằng `y*width + x`.
- `Path = vector<Vertex>`; `path[t]` là vị trí tại thời điểm t.
- Hết path thì agent đứng yên ở đỉnh cuối (stay-at-target).
- `path_cost`: wait sau khi đã tới goal và đứng yên thì không tính. Đây là quy ước SOC ở mục 3 của V4.

Nếu TV1 chọn kiểu khác, chỉ cần sửa file này.

### 2.2. Quy ước conflict (`include/mapf/conflict.hpp`)

- **Vertex conflict `<a1,a2,v,t>`:** hai agent cùng ở `v` tại `t`.
- **Edge conflict `<a1,a2,u,v,t>`:** a1 đi `u→v`, a2 đi `v→u`, cả hai **đến** lúc `t`.
- **Constraint TV1 sinh ra khi split:**
  - vertex: cấm agent ở `v` tại `t`;
  - edge: cấm a1 đi `u→v` đến lúc `t`, cấm a2 đi `v→u` đến lúc `t`.
- **Following** (đi vào ô agent khác vừa rời) **không** là conflict. TV4 cần dùng cùng quy ước này trong validator.

### 2.3. Hook trong CBS của TV1

Ở mỗi CT node, TV1 gọi hàm như sau (tham khảo):

```cpp
#include "mapf/conflict.hpp"
#include "mapf/mdd.hpp"

// policy đọc từ tham số dòng lệnh --conflict first|earliest|cardinal
mapf::SelectionStats stats;            // cộng dồn qua mọi node, ghi ra JSON
std::optional<mapf::Conflict> c;
if (policy == mapf::ConflictPolicy::CardinalFirst) {
    mapf::MddCardinality cls([&](int a) {
        mapf::MddConstraints mc;
        mc.vertex_blocked = [&](mapf::Vertex v, int t) { return node.is_vertex_constrained(a, v, t); };
        mc.edge_blocked   = [&](mapf::Vertex u, mapf::Vertex v, int t) { return node.is_edge_constrained(a, u, v, t); };
        mc.goal_last_blocked = node.last_constraint_time_at(a, agents[a].goal);
        return mapf::build_mdd(grid, agents[a].start, agents[a].goal, mapf::path_cost(node.paths[a]), mc);
    });
    c = mapf::select_conflict(node.paths, policy, std::ref(cls), &stats);
} else {
    c = mapf::select_conflict(node.paths, policy, {}, &stats);
}
if (!c) { /* node.paths không còn conflict -> lời giải */ }
// else: split theo *c thành 2 node con
```

Ghi chú:

- Ba hàm `node.is_vertex_constrained`, `node.is_edge_constrained` và `node.last_constraint_time_at` là phần TV1 viết, dựa trên constraint table của TV1.
- [Gợi ý] `mapf-cbs-core` đã có `build_mdd` và `ConstraintTable` riêng, nên TV1 có thể dùng MDD đó thay cho `mapf::build_mdd` ở trên: chỉ cần hàm phân loại trả cardinal/semi/non theo Bổ đề 2 của report, kể cả trường hợp ràng buộc đặt lên đích sau khi agent đã đến (t > cost).
- MDD chỉ đúng khi path hiện tại của agent là path **tối ưu** dưới constraint của node. CBS thỏa điều kiện này vì low-level của CBS là A* tối ưu. **Không** dùng Cardinal-first cho ECBS: low-level của ECBS là focal search, path không tối ưu.

### 2.4. Tham số và output của executable chung

Executable chung do TV1 làm owner, TV3 review (đề xuất 4).

**Cập nhật 04/12:** giao diện đã được TV1 chốt trong `mapf-cbs-core` (`mapf_solver --help`). Runner mặc định gọi:

```bash
<exe> --map X.map --scen X.scen --agents k --solver cbs --w 1.0 --seed 0 --timeout 60 --output out.json --conflict first|earliest|cardinal
```

Kiểu cũ `--instance X.inst` vẫn dùng được với `--call-style instance`.

JSON theo schema của `mapf_solver`: `status` là `solved | timeout | no_solution | resource_limit | invalid | error`,
`validity` là `valid | invalid | unchecked`, cùng các khóa `soc`, `lb_independent`, `lb_frontier`, `lb_certified`,
`hl_expanded`, `hl_generated`, `ll_calls`, `ll_expanded`, `runtime_s`, `runtime_lowlevel_s`, `runtime_detect_s`,
`peak_memory_bytes`. Harness TV3 ghi thêm `conflicts_seen`, `classified`, `cardinal`, `semi`, `non`, `mdds_built`
và giữ các khóa cũ để đọc lẫn với kết quả đã chạy. `tools/results_schema.py` đọc được cả hai kiểu.

Để TV4 phân tích: `python tools/export_tv4_csv.py --results ... --out ... --map M --k K` xuất CSV đúng cột của
`multi_agent_path/scripts/analyze_results.py` (mỗi mức một file). [Gợi ý] Nhóm thống nhất một tên cho bài vô nghiệm:
đặc tả TV1 và TV2 dùng `no_solution`, script TV4 dùng `infeasible`; script xuất CSV đang tự đổi tên.

### 2.5. Định dạng file instance `.inst`

Python ghi file, C++ đọc. Xem `include/mapf/instance_io.hpp`. Nếu TV1 muốn đọc thẳng `.scen` thì báo lại để đổi.

---

## 3. Việc từng tuần (theo V4 + các đề xuất)

### Tuần 1

1. Build trên máy mình: chạy `build.bat`, rồi `python -m unittest discover -s tests`. Nhờ 3 bạn còn lại chạy trên máy họ (đề xuất 8).
2. Chốt 5 điểm ở mục 2.
3. Chạy `python tools/machine_info.py --out results/machine_<ten>.json` trên máy sẽ benchmark. Cùng TV4 điền tay các mục sau:
   - compiler;
   - turbo / governor;
   - lịch máy trống.
4. Tải dữ liệu bằng `python tools/fetch_movingai.py`. Kiểm tra tên 3 map trong `configs/benchmark.json` có đúng trong `data/movingai/mapf-map/` không.

### Tuần 2

1. Sinh tập dev:

   ```bash
   python tools/make_manifest.py --config configs/benchmark.json --split dev
   ```

2. Khi có executable của TV1, chạy pilot 10–15 giây:

   ```bash
   python tools/run_benchmark.py --manifest data/manifest/manifest_dev.csv --solvers configs/solvers_main.json --exe build/<exe> --out results/pilot_dev.jsonl --timeout 15 --workers 3
   python tools/summarize.py pilot --results results/pilot_dev.jsonl
   ```

3. Cùng TV1 gắn `select_conflict` vào CBS (mục 2.3). Thêm các ca test conflict đặc biệt vào test của TV1, nếu TV1 muốn.

Máy anh có 4 lõi vật lý, nên đặt `--workers 3` (số lõi vật lý trừ 1, theo mục 6.2 của V4).

### Tuần 3

1. Dựa vào bảng pilot, chọn 5–6 mức k cho mỗi map. Có thể dùng mốc tham khảo: CBS thành công khoảng 90% ở mức dễ, khoảng 50% ở mức vừa, khoảng 10–20% ở mức khó.
2. Ghi lý do chọn vào `levels` trong `configs/benchmark.json` rồi **freeze tập test**:

   ```bash
   python tools/make_manifest.py --config configs/benchmark.json --split test
   ```

   Commit file `manifest_test.csv` và file `.meta.json` lên Git. Từ đây không chọn lại mức k.
3. Chạy prototype ablation First vs Earliest trên tập dev:

   ```bash
   python tools/run_benchmark.py --manifest data/manifest/manifest_dev.csv --solvers configs/solvers_ablation.json --exe build/<exe> --out results/ablation_dev.jsonl --only-solvers cbs-first cbs-earliest
   ```

### Tuần 4

1. Chạy ablation chính thức trên tập test. Timeout 60 giây; chạy cả `cbs-cardinal` nếu TV1 đã có constraint callback cho MDD.

   ```bash
   python tools/run_benchmark.py --manifest data/manifest/manifest_test.csv --solvers configs/solvers_ablation.json --exe build/<exe> --out results/ablation_test.jsonl --timeout 60 --workers 3
   ```

2. Chạy `python tools/ablation_report.py --results results/ablation_test.jsonl --out-dir results/report`. Kiểm định lấy scenario làm đơn vị độc lập và hiệu chỉnh Holm, theo lưu ý của TV4 về các mức k cùng scenario. Xuất các cặp so sánh cho TV4 chạy lại:

   ```bash
   python tools/summarize.py paired --results results/ablation_test.jsonl --a cbs-first --b cbs-earliest --metric expanded --out results/paired_first_earliest.csv
   ```

3. Nếu run nào bị `crash` hoặc `killed`, báo owner solver. Runner ghi trạng thái này riêng, không lẫn với timeout hợp lệ. Sau khi sửa, chạy lại bằng `--retry-failed`.

### Tuần 5

1. Viết phần phân tích conflict priority (đề xuất 5).
2. Viết Related Work và NP-hardness (mục 5 và 6 bên dưới).
3. Audit benchmark: mỗi mức đủ 25 scenario, manifest khớp `sha1`, ghi đủ cấu hình máy.
4. Dry run video.

### Tuần 6

1. Audit manifest, seed, Git contributions, nguồn tham khảo và khai báo AI.
2. Quay phần video Priority.

---

## 4. Giải thích thuật toán (dùng cho báo cáo và video)

### 4.1. Conflict là gì?

- CBS lập kế hoạch cho từng agent **riêng lẻ** (low-level), sau đó kiểm tra xem các đường có đụng nhau không.
- Có 2 kiểu đụng:
  - **Vertex conflict:** hai agent cùng đứng một ô cùng lúc.
  - **Edge conflict:** hai agent đổi chỗ cho nhau qua cùng một cạnh.
- Khi gặp conflict, CBS **tách** (split) node thành 2 node con:
  - con trái cấm agent 1 đứng ở chỗ đó, lúc đó;
  - con phải cấm agent 2.
- Lời giải tối ưu luôn nằm trong ít nhất một nhánh (Sharon et al. 2015). Vì thế việc **chọn conflict nào để tách** không ảnh hưởng tính đúng hay tính tối ưu. Nó chỉ ảnh hưởng **kích thước cây CT**, tức tốc độ.

### 4.2. First và Earliest

- **First:** duyệt cặp agent theo số thứ tự (0,1), (0,2), …, lấy conflict sớm nhất của **cặp đầu tiên** có conflict. Chi phí rẻ vì dừng sớm. Nhược điểm: thiên vị agent có số thứ tự nhỏ.
- **Earliest:** lấy conflict có thời điểm **t nhỏ nhất** trên mọi cặp. Trực giác: giải quyết va chạm sớm thì các path phía sau thay đổi theo, có thể làm các conflict muộn tự biến mất.
- **Tie-break cố định** theo `(t, a1, a2, vertex trước edge)`. Nhờ vậy chạy lại cho đúng cùng một kết quả, tức tái lập được.
- Trường hợp xấu nhất, cả hai phải quét toàn bộ k(k−1)/2 cặp × T bước, nên độ phức tạp là **O(k²·T)** cho mỗi CT node. Ở đây T là độ dài path dài nhất.

### 4.3. Cardinal-first và MDD

Phân loại conflict theo Boyarski et al. 2015:

| Loại | Điều gì xảy ra khi tách |
|---|---|
| **Cardinal** | Cả 2 node con đều **tăng cost**. Chọn loại này làm cận dưới của CT tăng ngay. |
| **Semi-cardinal** | Chỉ 1 node con tăng cost. |
| **Non-cardinal** | Không node con nào tăng cost. |

Cách biết một conflict thuộc loại nào: dùng **MDD**.

- MDD của một agent, với cost c, là tập các ô agent **có thể** đứng tại mỗi thời điểm t trên **một đường tối ưu nào đó**.
- Nếu tại thời điểm t MDD chỉ có đúng 1 ô, mà ô đó là chỗ va chạm, thì mọi đường tối ưu đều phải đi qua đó. Cấm ô đó thì cost bắt buộc tăng.

Trong code:

- `build_mdd` dựng MDD bằng 2 pha:
  - **tiến:** đi từ start, cắt tỉa bằng khoảng cách BFS tới goal;
  - **lùi:** giữ lại những ô còn đi tiếp tới goal đúng lúc c.
- Độ phức tạp là **O(c·|V|)** cho mỗi agent. Mỗi CT node chỉ dựng MDD cho những agent có dính conflict, và có cache (`MddCardinality`).
- Đánh đổi cần đo trong ablation: Cardinal-first tốn thêm thời gian dựng MDD ở **mỗi node**, nhưng thường làm **cây CT nhỏ hơn**. Vì vậy cần báo cáo cả `expanded` (số CT node) lẫn `runtime`.

### 4.4. Thiết kế ablation (đề xuất cho phần báo cáo)

- **Biến độc lập:** chính sách chọn conflict (first, earliest, cardinal). Mọi thứ khác giữ nguyên: cùng CBS, cùng instance, cùng timeout.
- **Metrics:**
  - success rate, dùng McNemar cho cặp thành công/thất bại;
  - số CT node expand, so trên tập instance cả hai cùng giải, dùng Wilcoxon;
  - runtime, so trong chế độ B (`--mode controlled`).
- **Lưu ý trung thực:**
  - So trên tập cùng giải sẽ thiên về instance dễ, nên báo cáo kèm số instance "chỉ A giải được" và "chỉ B giải được". `summarize.py paired` in sẵn 2 số này.
  - Runtime đo ở chế độ chạy song song (A) bị nhiễu, không dùng để kết luận về tốc độ.

---

## 5. Khung Related Work (gợi ý)

Phần này cần đọc paper gốc để trích đúng.

1. **Bài toán và benchmark:** Stern et al., *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*, SoCS 2019. Dùng cho định nghĩa vertex/edge conflict, SOC và bộ MovingAI.
2. **CBS:** Sharon, Stern, Felner, Sturtevant, *Conflict-based search for optimal multi-agent pathfinding*, Artificial Intelligence 219 (2015).
3. **ICBS / cardinal conflict / MDD:** Boyarski et al., *ICBS: Improved Conflict-Based Search Algorithm for Multi-Agent Pathfinding*, IJCAI 2015. MDD gốc từ Sharon et al., *The increasing cost tree search for optimal multi-agent pathfinding*, Artificial Intelligence 195 (2013).
4. **ECBS:** Barer, Sharon, Stern, Felner, *Suboptimal Variants of the Conflict-Based Search Algorithm for the Multi-Agent Pathfinding Problem*, SoCS 2014. **EECBS:** Li, Ruml, Koenig, AAAI 2021.
5. **Các cải tiến khác** (chỉ nhắc, nhóm không cài):
   - heuristic cho high-level: Felner et al., ICAPS 2018;
   - WDG: Li et al., IJCAI 2019;
   - symmetry reasoning: Li et al., AAAI 2019 / AIJ 2021.

---

## 6. Khung NP-hardness (gợi ý)

- **Ý chính 1:** tìm **một** lời giải bất kỳ (không cần tối ưu) cho MAPF trên đồ thị làm được trong thời gian đa thức (Kornhauser, Miller, Spirakis, FOCS 1984). Cái khó nằm ở **tối ưu**.
- **Ý chính 2:** Yu & LaValle, *Structure and Intractability of Optimal Multi-Robot Path Planning on Graphs*, AAAI 2013, chứng minh các biến thể tối ưu là NP-khó bằng rút gọn từ 3-SAT.
  - **Phải đọc lại paper** để ghi đúng: định lý áp dụng cho mục tiêu nào (makespan, tổng quãng đường) và cho lớp đồ thị nào.
  - Với SOC trên lưới, cần trích nguồn phù hợp. Không suy diễn từ makespan sang SOC nếu paper không nói.
- **Liên hệ CBS:** CBS tối ưu nên không thể có độ phức tạp đa thức (trừ khi P = NP). Trường hợp xấu nhất, cây CT tăng theo hàm mũ của số conflict. Đây là cầu nối sang phần complexity của TV1.

---

## 7. Gợi ý phần video của TV3

Thứ tự trình bày:

1. Bài toán MAPF và vì sao NP-khó (khoảng 1 phút).
2. Conflict: vertex và edge, kèm hình minh họa trên lưới 3×3 lấy từ test (khoảng 1 phút).
3. First, Earliest và Cardinal: ý tưởng và pseudocode, giải thích MDD bằng ví dụ hành lang 1 ô (khoảng 1,5 phút).
4. Kết quả ablation: bảng success rate, biểu đồ CT nodes, kết quả kiểm định do TV4 tính (khoảng 1,5 phút).
5. Benchmark: manifest dev/test, cách chọn mức k, cách bảo đảm tái lập (khoảng 0,5–1 phút).
