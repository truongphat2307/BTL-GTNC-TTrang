"""Unit test cho tools/ (chỉ dùng thư viện chuẩn).  Chạy:  python -m unittest discover -s tests -v"""
import contextlib
import csv
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import make_manifest  # noqa: E402
import movingai  # noqa: E402
import export_tv4_csv  # noqa: E402
import results_schema  # noqa: E402
import run_benchmark  # noqa: E402
import summarize  # noqa: E402

MAP = "type octile\nheight 4\nwidth 5\nmap\n.....\n..@..\n.....\nT....\n"


def scen_text(rows):
    lines = ["version 1"]
    for sx, sy, gx, gy in rows:
        lines.append("\t".join(map(str, [0, "tiny.map", 5, 4, sx, sy, gx, gy, 4.0])))
    return "\n".join(lines) + "\n"


class FakeMovingAI:
    """Dựng cây thư mục giống MovingAI sau khi giải nén, trong thư mục tạm."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="tv3_")
        os.makedirs(os.path.join(self.root, "data/movingai/mapf-map"))
        with open(os.path.join(self.root, "data/movingai/mapf-map/tiny.map"), "w") as f:
            f.write(MAP)
        rows = [(0, 0, 4, 3), (4, 0, 0, 2), (1, 0, 3, 2), (0, 2, 4, 0)]
        for typ in ("random", "even"):
            os.makedirs(os.path.join(self.root, f"data/movingai/scen-{typ}"))
            for sid in (1, 2, 3):
                r = rows[sid - 1:] + rows[: sid - 1]
                with open(os.path.join(self.root, f"data/movingai/scen-{typ}/tiny-{typ}-{sid}.scen"), "w") as f:
                    f.write(scen_text(r))
        self.cfg = {
            "maps_dir": "data/movingai/mapf-map", "scen_dir": "data/movingai", "out_dir": "data/manifest",
            "maps": {"tiny": {"pilot_levels": [1, 2], "levels": [2, 3, 9]}},
            "splits": {"dev": {"scen_type": "even", "scen_ids": [1, 2], "levels_key": "pilot_levels"},
                       "test": {"scen_type": "random", "scen_ids": [1, 2, 3], "levels_key": "levels"}},
        }
        self.cfg_path = os.path.join(self.root, "bench.json")
        with open(self.cfg_path, "w") as f:
            json.dump(self.cfg, f)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def quiet(fn, *a, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **kw)


class TestMovingAI(unittest.TestCase):
    def setUp(self):
        self.fx = FakeMovingAI()

    def tearDown(self):
        self.fx.close()

    def test_read_map(self):
        g = movingai.read_map(os.path.join(self.fx.root, "data/movingai/mapf-map/tiny.map"))
        self.assertEqual((g.width, g.height), (5, 4))
        self.assertFalse(g.free(2, 1))   # '@'
        self.assertFalse(g.free(0, 3))   # 'T'
        self.assertTrue(g.free(4, 3))
        self.assertEqual(g.num_free(), 18)
        self.assertEqual(g.bfs_distance(0, 0, 4, 3), 7)

    def test_read_scen_and_check(self):
        agents = movingai.read_scen(os.path.join(self.fx.root, "data/movingai/scen-random/tiny-random-1.scen"))
        self.assertEqual(len(agents), 4)
        self.assertEqual((agents[0].sx, agents[0].sy, agents[0].gx, agents[0].gy), (0, 0, 4, 3))
        g = movingai.read_map(os.path.join(self.fx.root, "data/movingai/mapf-map/tiny.map"))
        self.assertEqual(movingai.check_agents(g, agents, check_reachable=True), [])
        bad = [movingai.ScenAgent(0, "tiny.map", 0, 3, 4, 3, 1.0), movingai.ScenAgent(0, "tiny.map", 1, 1, 4, 3, 1.0)]
        errs = movingai.check_agents(g, bad)
        self.assertTrue(any("start" in e and "chặn" in e for e in errs))
        self.assertTrue(any("trùng goal" in e for e in errs))

    def test_instance_format_matches_cpp_fixture(self):
        # File .inst do Python ghi phải đúng định dạng file mà test C++ (tests/data/tiny.inst) đọc được
        agents = movingai.read_scen(os.path.join(self.fx.root, "data/movingai/scen-random/tiny-random-1.scen"))[:2]
        out = os.path.join(self.fx.root, "data/x/tiny.inst")
        movingai.write_instance(out, os.path.join(self.fx.root, "data/x/tiny.map"), agents)
        with open(out) as f, open(os.path.join(HERE, "data/tiny.inst")) as g:
            self.assertEqual(f.read(), g.read())
        movingai.write_instance(out, os.path.join(self.fx.root, "data/movingai/mapf-map/tiny.map"), agents)
        map_path, ag = movingai.read_instance(out)
        self.assertTrue(os.path.exists(map_path))
        self.assertEqual(ag, [(0, 0, 4, 3), (4, 0, 0, 2)])


class TestManifest(unittest.TestCase):
    def setUp(self):
        self.fx = FakeMovingAI()

    def tearDown(self):
        self.fx.close()

    def run_mm(self, split, *extra):
        return quiet(make_manifest.main, ["--config", self.fx.cfg_path, "--split", split, "--base-dir", self.fx.root, *extra])

    def read(self, split):
        with open(os.path.join(self.fx.root, f"data/manifest/manifest_{split}.csv")) as f:
            return list(csv.DictReader(f))

    def test_dev_and_test_are_disjoint_and_frozen(self):
        self.assertEqual(self.run_mm("dev"), 0)
        dev = self.read("dev")
        self.assertEqual(len(dev), 2 * 2)  # 2 scen x 2 mức
        self.assertTrue(all(r["scen_type"] == "even" for r in dev))
        rc = self.run_mm("test")
        test = self.read("test")
        self.assertEqual(rc, 1)  # k=9 > số agent trong scen -> cảnh báo, bị bỏ qua
        self.assertEqual(len(test), 3 * 2)
        self.assertTrue(all(r["scen_type"] == "random" for r in test))
        self.assertFalse({r["instance_id"] for r in dev} & {r["instance_id"] for r in test})
        for r in test:
            self.assertTrue(os.path.exists(os.path.join(self.fx.root, r["instance_path"])))
        self.assertEqual(self.run_mm("test"), 2)           # đã freeze, không cho ghi đè
        self.assertEqual(self.run_mm("test", "--force"), 1)

    def test_first_k_agents(self):
        self.run_mm("test")
        row = next(r for r in self.read("test") if r["scen_id"] == "2" and r["k"] == "2")
        _, ag = movingai.read_instance(os.path.join(self.fx.root, row["instance_path"]))
        self.assertEqual(ag, [(4, 0, 0, 2), (1, 0, 3, 2)])  # 2 dòng đầu của scen 2


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.fx = FakeMovingAI()
        quiet(make_manifest.main, ["--config", self.fx.cfg_path, "--split", "dev", "--base-dir", self.fx.root])
        self.manifest = os.path.join(self.fx.root, "data/manifest/manifest_dev.csv")
        self.out = os.path.join(self.fx.root, "results/r.jsonl")
        self.exe = [sys.executable, os.path.join(HERE, "mock_solver.py")]

    def tearDown(self):
        self.fx.close()

    def solvers(self, lst):
        p = os.path.join(self.fx.root, "solvers.json")
        with open(p, "w") as f:
            json.dump(lst, f)
        return p

    def run_r(self, solvers, *extra):
        return quiet(run_benchmark.main, ["--manifest", self.manifest, "--solvers", solvers, "--exe", *self.exe,
                                          "--out", self.out, "--base-dir", self.fx.root, *extra])

    def records(self):
        with open(self.out, encoding="utf-8") as f:
            return [json.loads(ln) for ln in f if ln.strip()]

    def test_run_resume_and_paired(self):
        s = self.solvers([{"name": "cbs-first", "solver": "ok", "args": ["--conflict", "first"]},
                          {"name": "cbs-earliest", "solver": "ok", "args": ["--conflict", "earliest"]}])
        self.run_r(s, "--workers", "2")
        recs = self.records()
        self.assertEqual(len(recs), 4 * 2)
        self.assertTrue(all(r["status"] == "solved" and r["runner_status"] == "ok" for r in recs))
        self.assertTrue(all(r["result"]["call_style"] == "movingai" for r in recs))  # giao diện chung là mặc định
        self.assertTrue(all("--agents" in r["cmd"] and "--instance" not in r["cmd"] for r in recs))
        self.run_r(s)  # resume: không chạy lại gì
        self.assertEqual(len(self.records()), 8)
        csv_out = os.path.join(self.fx.root, "results/paired.csv")
        quiet(summarize.main, ["paired", "--results", self.out, "--a", "cbs-first", "--b", "cbs-earliest", "--out", csv_out])
        with open(csv_out) as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(float(r["expanded_cbs-first"]) == 2 * float(r["expanded_cbs-earliest"]) for r in rows))
        # kiểu cũ --instance vẫn chạy được
        out2 = os.path.join(self.fx.root, "results/r2.jsonl")
        quiet(run_benchmark.main, ["--manifest", self.manifest, "--solvers", s, "--exe", *self.exe, "--out", out2,
                                   "--base-dir", self.fx.root, "--call-style", "instance", "--limit", "2"])
        with open(out2, encoding="utf-8") as f:
            old = [json.loads(ln) for ln in f if ln.strip()]
        self.assertTrue(old and all(r["result"]["call_style"] == "instance" and r["status"] == "solved" for r in old))
        quiet(summarize.main, ["pilot", "--results", self.out])
        tv4 = os.path.join(self.fx.root, "results/tv4.csv")
        quiet(export_tv4_csv.main, ["--results", self.out, "--out", tv4, "--k", "1"])
        with open(tv4) as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0].keys()), ["instance_id", "solver", "status", "validity", "runtime", "cost"])
        self.assertEqual(len(rows), 2 * 2)  # 2 scenario ở mức k=1, 2 solver
        self.assertTrue(all(r["status"] == "solved" and r["validity"] == "true" and r["cost"] for r in rows))

    def test_failures_are_recorded(self):
        s = self.solvers([{"name": "crash", "solver": "crash"}, {"name": "slow", "solver": "slow"},
                          {"name": "tout", "solver": "tout"}])
        old = run_benchmark.GRACE_SECONDS
        run_benchmark.GRACE_SECONDS = 1
        try:
            self.run_r(s, "--timeout", "0.5", "--ks", "1", "--workers", "3")
        finally:
            run_benchmark.GRACE_SECONDS = old
        by = {r["solver_name"]: r for r in self.records()}
        self.assertEqual(by["crash"]["runner_status"], "crash")
        self.assertEqual(by["crash"]["status"], "error")
        self.assertEqual(by["slow"]["runner_status"], "killed")
        self.assertEqual(by["slow"]["status"], "timeout")
        self.assertEqual(by["tout"]["status"], "timeout")
        self.assertEqual(by["tout"]["runner_status"], "ok")

    def test_missing_exe_and_relative_path(self):
        s = self.solvers([{"name": "a", "solver": "ok"}])
        rc = quiet(run_benchmark.main, ["--manifest", self.manifest, "--solvers", s, "--exe", "khong_ton_tai/solver",
                                        "--out", self.out, "--base-dir", self.fx.root])
        self.assertEqual(rc, 2)
        self.assertFalse(os.path.exists(self.out))
        rel = os.path.relpath(sys.executable).replace("\\", "/") if os.path.splitdrive(sys.executable)[0] == \
            os.path.splitdrive(os.getcwd())[0] else sys.executable
        resolved = run_benchmark.resolve_exe([rel, "x.py"])
        self.assertTrue(os.path.isabs(resolved[0]) and resolved[1] == "x.py")

    def test_status_names_old_and_new(self):
        n = results_schema.normalize_status
        self.assertEqual(n({"status": "success", "valid": True}), "solved")
        self.assertEqual(n({"status": "success", "valid": False}), "invalid")
        self.assertEqual(n({"status": "infeasible"}), "no_solution")
        self.assertEqual(n({"status": "memout"}), "resource_limit")
        self.assertEqual(n({"status": "solved", "validity": "invalid"}), "invalid")
        old = {"status": "success", "result": {"status": "success", "valid": True, "expanded": 7, "runtime": 0.5}}
        new = {"status": "solved", "result": {"status": "solved", "validity": "valid", "hl_expanded": 7, "runtime_s": 0.5}}
        for rec in (old, new):
            self.assertTrue(results_schema.is_solved(rec))
            self.assertEqual(results_schema.field(rec, "hl_expanded"), 7)
            self.assertEqual(results_schema.field(rec, "runtime_s"), 0.5)
        self.assertFalse(results_schema.is_solved({"result": {"status": "solved", "validity": "unchecked"}}))

    def test_interleaved_order(self):
        inst = [{"instance_id": f"i{i}"} for i in range(3)]
        sv = [{"name": "A"}, {"name": "B"}]
        order = [(i["instance_id"], s["name"]) for i, s, _ in run_benchmark.plan_runs(inst, sv, [0])]
        self.assertEqual(order, [("i0", "A"), ("i0", "B"), ("i1", "B"), ("i1", "A"), ("i2", "A"), ("i2", "B")])


if __name__ == "__main__":
    unittest.main()
