# Bài minh họa cho video: random-32-32-20, kịch bản random 1, 25 agent

| Chính sách | SOC | Makespan | Nút CT | Thời gian |
|---|---|---|---|---|
| First | 528 | 48 | 18.232 | 1,47 s |
| Cardinal-first | 528 | 48 | 1.332 | 0,20 s |

Cùng một lời giải tối ưu, Cardinal-first mở ít nút hơn khoảng 14 lần.
Cả hai lời giải đã được validator độc lập của TV4 kiểm tra (`audit-*.json`: `validity: true`, `reported_cost_matches: true`).

## Tạo lại

Từ thư mục `TV3_conflict_benchmark` (sau `build.bat` và `python tools/fetch_movingai.py`):

```bash
build/cbs_tv3 --map data/movingai/mapf-map/random-32-32-20.map \
  --scen data/movingai/scen-random/random-32-32-20-random-1.scen --agents 25 \
  --solver cbs --conflict cardinal --timeout 60 \
  --output results/demo/random-32-32-20-k25-cardinal.json \
  --paths results/demo/random-32-32-20-k25-cardinal.paths
```

Từ thư mục `multi_agent_path` của repo tổng hợp (đã build `build-team`):

```bash
python3 scripts/audit.py --cli build-team/tv4_cli \
  --instance ../BTL-GTNC-TTrang/TV3_conflict_benchmark/data/manifest/test/instances/random-32-32-20-random-1-k25.inst \
  --solution <đường dẫn tới random-32-32-20-k25-cardinal.json> \
  --paths <đường dẫn tới random-32-32-20-k25-cardinal.paths> --paths-format tv1

python3 scripts/planviz.py --cli build-team/tv4_cli \
  --instance ../BTL-GTNC-TTrang/TV3_conflict_benchmark/data/manifest/test/instances/random-32-32-20-random-1-k25.inst \
  --solution <...cardinal.json> --paths <...cardinal.paths> --paths-format tv1 \
  --output-dir build-team/planviz-tv3
```

Thư mục `planviz-random-32-32-20-k25/` chứa sẵn `map.map` và `plan.json` để mở trong PlanViz:

```bash
.venv-planviz/bin/python third_party/PlanViz/script/run.py \
  --map planviz-random-32-32-20-k25/map.map --plan planviz-random-32-32-20-k25/plan.json
```

Trên Windows, đặt `PYTHONUTF8=1` trước khi chạy các script của TV4.
