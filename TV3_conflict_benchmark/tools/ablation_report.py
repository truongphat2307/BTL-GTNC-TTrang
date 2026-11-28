"""Phân tích ablation chọn conflict (First / Earliest / Cardinal-first): bảng + kiểm định + hình.

  python tools/ablation_report.py --results results/ablation_test.jsonl --out-dir results/report

Đầu ra:
  table_by_level.csv   : theo (map, k, policy): n, success rate, median/IQR CT expanded và runtime (run thành công)
  paired_tests.csv     : từng cặp policy, theo map và tổng: McNemar exact (success), Wilcoxon signed-rank
                         (CT expanded, runtime) trên tập instance CẢ HAI cùng giải
  fig_success.png, fig_expanded.png, fig_ratio.png, fig_overhead.png
Ghi chú: kiểm định ở đây là phân tích sơ bộ của TV3; TV4 kiểm tra lại bằng script thống kê chung.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np
from scipy import stats

POLICIES = ["cbs-first", "cbs-earliest", "cbs-cardinal"]
LABEL = {"cbs-first": "First", "cbs-earliest": "Earliest", "cbs-cardinal": "Cardinal-first"}


def load(path: str) -> list[dict]:
    recs = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                r = json.loads(ln)
                recs[r["run_id"]] = r
    return list(recs.values())


def solved(r: dict) -> bool:
    res = r.get("result") or {}
    return r.get("status") == "success" and res.get("valid") is True


def q(xs, p):
    return float(np.percentile(xs, p)) if xs else float("nan")


def mcnemar_exact(b: int, c: int) -> float:
    """b = chỉ A giải, c = chỉ B giải. p hai phía của kiểm định nhị thức trên cặp bất đồng."""
    n = b + c
    if n == 0:
        return 1.0
    return float(stats.binomtest(min(b, c), n, 0.5).pvalue)


def wilcoxon(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    if len(d) < 6 or np.all(d == 0):
        return float("nan")
    return float(stats.wilcoxon(a, b, zero_method="wilcox").pvalue)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out_dir, exist_ok=True)
    recs = [r for r in load(args.results) if r["solver_name"] in POLICIES]

    bad = [r for r in recs if r.get("status") == "success" and not solved(r)]
    if bad:
        print(f"CẢNH BÁO: {len(bad)} run báo success nhưng valid=false -> loại khỏi phân tích, cần kiểm tra!")
    infra = [r for r in recs if r.get("runner_status") != "ok"]
    print(f"{len(recs)} run; runner crash/killed: {len(infra)}")

    by = defaultdict(dict)  # (instance_id) -> policy -> rec
    for r in recs:
        by[r["instance_id"]][r["solver_name"]] = r
    maps = sorted({r["map"] for r in recs})

    # ---------------- bảng theo mức
    rows = []
    for m in maps:
        ks = sorted({r["k"] for r in recs if r["map"] == m})
        for k in ks:
            for p in POLICIES:
                rs = [r for r in recs if r["map"] == m and r["k"] == k and r["solver_name"] == p]
                if not rs:
                    continue
                ok = [r for r in rs if solved(r)]
                ex = [r["result"]["expanded"] for r in ok]
                rt = [r["result"]["runtime"] for r in ok]
                rows.append({"map": m, "k": k, "policy": LABEL[p], "n": len(rs), "solved": len(ok),
                             "success_rate": round(len(ok) / len(rs), 3),
                             "ct_expanded_median": q(ex, 50), "ct_expanded_q1": q(ex, 25), "ct_expanded_q3": q(ex, 75),
                             "runtime_median_s": round(q(rt, 50), 4), "runtime_q1_s": round(q(rt, 25), 4),
                             "runtime_q3_s": round(q(rt, 75), 4)})
    with open(os.path.join(args.out_dir, "table_by_level.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)

    # ---------------- kiểm định cặp
    tests = []
    pairs = [("cbs-first", "cbs-earliest"), ("cbs-earliest", "cbs-cardinal"), ("cbs-first", "cbs-cardinal")]
    for a, b in pairs:
        for scope in maps + ["ALL"]:
            ids = [i for i, d in by.items() if a in d and b in d and (scope == "ALL" or d[a]["map"] == scope)]
            sa = [solved(by[i][a]) for i in ids]
            sb = [solved(by[i][b]) for i in ids]
            only_a = sum(x and not y for x, y in zip(sa, sb))
            only_b = sum(y and not x for x, y in zip(sa, sb))
            both = [i for i, x, y in zip(ids, sa, sb) if x and y]
            ea = [by[i][a]["result"]["expanded"] for i in both]
            eb = [by[i][b]["result"]["expanded"] for i in both]
            ta = [by[i][a]["result"]["runtime"] for i in both]
            tb = [by[i][b]["result"]["runtime"] for i in both]
            ratio = [math.log2((y + 1) / (x + 1)) for x, y in zip(ea, eb)]
            tests.append({
                "A": LABEL[a], "B": LABEL[b], "scope": scope, "pairs": len(ids),
                "solved_A": sum(sa), "solved_B": sum(sb), "only_A": only_a, "only_B": only_b,
                "mcnemar_p": round(mcnemar_exact(only_a, only_b), 4), "both_solved": len(both),
                "median_expanded_A": q(ea, 50), "median_expanded_B": q(eb, 50),
                "median_log2_ratio_expanded_B_over_A": round(q(ratio, 50), 3),
                "B_fewer_nodes_frac": round(float(np.mean([y < x for x, y in zip(ea, eb)])), 3) if both else float("nan"),
                "wilcoxon_p_expanded": wilcoxon(ea, eb),
                "median_runtime_A": round(q(ta, 50), 4), "median_runtime_B": round(q(tb, 50), 4),
                "wilcoxon_p_runtime": wilcoxon(ta, tb),
            })
    with open(os.path.join(args.out_dir, "paired_tests.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(tests[0].keys()))
        wr.writeheader()
        wr.writerows(tests)
    for t in tests:
        if t["scope"] == "ALL":
            print(f"{t['A']} vs {t['B']}: solved {t['solved_A']}/{t['solved_B']} (chỉ A {t['only_A']}, chỉ B {t['only_B']}, "
                  f"McNemar p={t['mcnemar_p']}); cùng giải {t['both_solved']}: median CT {t['median_expanded_A']:g} vs "
                  f"{t['median_expanded_B']:g}, Wilcoxon p={t['wilcoxon_p_expanded']:.3g}; runtime {t['median_runtime_A']} vs "
                  f"{t['median_runtime_B']} s, p={t['wilcoxon_p_runtime']:.3g}")

    # ---------------- hình
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"First": "#4C72B0", "Earliest": "#DD8452", "Cardinal-first": "#55A868"}
    markers = {"First": "o", "Earliest": "s", "Cardinal-first": "^"}

    fig, axes = plt.subplots(1, len(maps), figsize=(4.2 * len(maps), 3.4), squeeze=False)
    for ax, m in zip(axes[0], maps):
        for p in POLICIES:
            rr = [r for r in rows if r["map"] == m and r["policy"] == LABEL[p]]
            ax.plot([r["k"] for r in rr], [100 * r["success_rate"] for r in rr], marker=markers[LABEL[p]],
                    color=colors[LABEL[p]], label=LABEL[p])
        ax.set_title(m, fontsize=10)
        ax.set_xlabel("số agent k")
        ax.set_ylim(-3, 103)
        ax.grid(alpha=0.3)
    axes[0][0].set_ylabel("success rate (%) trong 60 s")
    axes[0][0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "fig_success.png"), dpi=160)

    fig, axes = plt.subplots(1, len(maps), figsize=(4.2 * len(maps), 3.4), squeeze=False)
    for ax, m in zip(axes[0], maps):
        ks = sorted({r["k"] for r in recs if r["map"] == m})
        for p in POLICIES:
            xs, ys = [], []
            for k in ks:  # chỉ instance mà CẢ BA chính sách cùng giải -> so sánh công bằng
                ids = [i for i, d in by.items() if all(pp in d for pp in POLICIES) and d[p]["map"] == m
                       and d[p]["k"] == k and all(solved(d[pp]) for pp in POLICIES)]
                if len(ids) >= 3:
                    xs.append(k)
                    ys.append(np.median([by[i][p]["result"]["expanded"] for i in ids]))
            ax.plot(xs, ys, marker=markers[LABEL[p]], color=colors[LABEL[p]], label=LABEL[p])
        ax.set_yscale("log")
        ax.set_title(m, fontsize=10)
        ax.set_xlabel("số agent k")
        ax.grid(alpha=0.3, which="both")
    axes[0][0].set_ylabel("median CT node expand\n(instance cả 3 cùng giải)")
    axes[0][0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "fig_expanded.png"), dpi=160)

    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    data, labels = [], []
    for a, b in pairs:
        for m in maps:
            ids = [i for i, d in by.items() if a in d and b in d and d[a]["map"] == m and solved(d[a]) and solved(d[b])]
            data.append([math.log2((by[i][b]["result"]["expanded"] + 1) / (by[i][a]["result"]["expanded"] + 1)) for i in ids])
            labels.append(f"{LABEL[b][:4]}/{LABEL[a][:4]}\n{m.split('-')[0]}")
    ax.boxplot(data, showfliers=False)
    ax.set_xticks(range(1, len(labels) + 1), labels, fontsize=7)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_ylabel("log2(CT nodes B / CT nodes A)\n< 0: B nhỏ hơn")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "fig_ratio.png"), dpi=160)

    # chi phí chọn conflict (MDD) so với tổng runtime, chỉ Cardinal-first
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for m in maps:
        ok = [r for r in recs if r["solver_name"] == "cbs-cardinal" and r["map"] == m and solved(r) and r["result"]["runtime"] > 0.01]
        ax.scatter([r["result"]["expanded"] for r in ok], [100 * r["result"]["select_s"] / r["result"]["runtime"] for r in ok],
                   s=10, label=m, alpha=0.7)
    ax.set_xscale("log")
    ax.set_xlabel("CT node expand")
    ax.set_ylabel("% runtime cho chọn conflict + MDD")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "fig_overhead.png"), dpi=160)
    print("Đã ghi bảng và hình vào", args.out_dir)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
