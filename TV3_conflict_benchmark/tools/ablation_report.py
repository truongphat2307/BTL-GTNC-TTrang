"""Phân tích ablation chọn conflict (First / Earliest / Cardinal-first): bảng + kiểm định + hình.

  python tools/ablation_report.py --results results/ablation_test.jsonl --out-dir results/report

Đầu ra:
  table_by_level.csv     : theo (map, k, policy): n, số bài giải được, median/IQR số nút CT và runtime
  paired_tests.csv       : từng cặp policy, theo map và tổng, lấy SCENARIO làm đơn vị độc lập:
                           - số mức k giải được của mỗi scenario: Wilcoxon signed-rank + sign test
                           - tổng số nút CT trên các mức cả hai cùng giải: Wilcoxon signed-rank
                           p-value được hiệu chỉnh Holm trên toàn bộ kiểm định trong file.
  mcnemar_by_level.csv   : McNemar exact cho từng (map, k): 25 scenario độc lập mỗi mức, hiệu chỉnh Holm.
  fig_success.png, fig_expanded.png, fig_ratio.png, fig_overhead.png
Vì sao theo scenario: các mức k lấy k dòng đầu của cùng một file scenario nên phụ thuộc nhau; gộp 450 bài
rồi kiểm định như mẫu độc lập sẽ cho p-value quá nhỏ (lưu ý của TV4 trong multi_agent_path/README.md).
Đọc được cả kết quả theo schema chung (status=solved, hl_expanded, ...) lẫn schema cũ của TV3.
Đây là phân tích của TV3; TV4 kiểm tra lại bằng scripts/analyze_results.py.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results_schema import field, is_solved, record_status  # noqa: E402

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
    return is_solved(r)


def holm(pvals: list[float]) -> list[float]:
    """Hiệu chỉnh Holm-Bonferroni; NaN giữ nguyên và không tính vào số kiểm định."""
    idx = [i for i, p in enumerate(pvals) if p == p]
    m = len(idx)
    order = sorted(idx, key=lambda i: pvals[i])
    adj = [float("nan")] * len(pvals)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def sign_test(diffs) -> float:
    pos = sum(d > 0 for d in diffs)
    neg = sum(d < 0 for d in diffs)
    return float(stats.binomtest(min(pos, neg), pos + neg, 0.5).pvalue) if pos + neg else 1.0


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

    bad = [r for r in recs if record_status(r) == "invalid"]
    if bad:
        print(f"CẢNH BÁO: {len(bad)} run báo giải được nhưng lời giải không hợp lệ -> loại khỏi phân tích, cần kiểm tra!")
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
                ex = [field(r, "hl_expanded") for r in ok]
                rt = [field(r, "runtime_s") for r in ok]
                rows.append({"map": m, "k": k, "policy": LABEL[p], "n": len(rs), "solved": len(ok),
                             "success_rate": round(len(ok) / len(rs), 3),
                             "ct_expanded_median": q(ex, 50), "ct_expanded_q1": q(ex, 25), "ct_expanded_q3": q(ex, 75),
                             "runtime_median_s": round(q(rt, 50), 4), "runtime_q1_s": round(q(rt, 25), 4),
                             "runtime_q3_s": round(q(rt, 75), 4)})
    with open(os.path.join(args.out_dir, "table_by_level.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)

    # ---------------- kiểm định cặp, đơn vị = scenario (map, loại scen, scen_id)
    def unit(r):
        return (r["map"], r["scen_type"], int(r["scen_id"]))

    units = sorted({unit(r) for r in recs})
    tests = []
    pairs = [("cbs-first", "cbs-earliest"), ("cbs-earliest", "cbs-cardinal"), ("cbs-first", "cbs-cardinal")]
    for a, b in pairs:
        for scope in maps + ["ALL"]:
            us = [u for u in units if scope == "ALL" or u[0] == scope]
            la, lb_, na, nb = [], [], [], []
            for u in us:
                ds = [d for d in by.values() if a in d and b in d and unit(d[a]) == u]
                la.append(sum(solved(d[a]) for d in ds))
                lb_.append(sum(solved(d[b]) for d in ds))
                both = [d for d in ds if solved(d[a]) and solved(d[b])]
                if both:
                    na.append(sum(field(d[a], "hl_expanded") for d in both))
                    nb.append(sum(field(d[b], "hl_expanded") for d in both))
            dl = [y - x for x, y in zip(la, lb_)]
            dn = [y - x for x, y in zip(na, nb)]
            tests.append({
                "A": LABEL[a], "B": LABEL[b], "scope": scope, "scenarios": len(us),
                "levels_solved_A": sum(la), "levels_solved_B": sum(lb_),
                "scen_B_more": sum(d > 0 for d in dl), "scen_A_more": sum(d < 0 for d in dl),
                "scen_equal": sum(d == 0 for d in dl),
                "p_solved_wilcoxon": wilcoxon(la, lb_), "p_solved_sign": sign_test(dl),
                "scen_with_joint": len(na), "ct_total_A": sum(na), "ct_total_B": sum(nb),
                "scen_B_fewer_ct": sum(d < 0 for d in dn), "scen_B_more_ct": sum(d > 0 for d in dn),
                "p_ct_wilcoxon": wilcoxon(na, nb),
            })
    keys = ["p_solved_wilcoxon", "p_solved_sign", "p_ct_wilcoxon"]
    flat = [t[k] for t in tests for k in keys]
    adj = holm(flat)
    for i, t in enumerate(tests):
        for j, k in enumerate(keys):
            t[k + "_holm"] = adj[i * len(keys) + j]
    with open(os.path.join(args.out_dir, "paired_tests.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(tests[0].keys()))
        wr.writeheader()
        wr.writerows(tests)
    for t in tests:
        if t["scope"] == "ALL":
            print(f"{t['A']} vs {t['B']}: {t['scenarios']} scenario; B giải nhiều mức hơn ở {t['scen_B_more']}, "
                  f"A nhiều hơn ở {t['scen_A_more']}, bằng {t['scen_equal']} (Wilcoxon p={t['p_solved_wilcoxon']:.2g}, "
                  f"Holm {t['p_solved_wilcoxon_holm']:.2g}); nút CT: B ít hơn ở {t['scen_B_fewer_ct']}/{t['scen_with_joint']} "
                  f"(p={t['p_ct_wilcoxon']:.2g}, Holm {t['p_ct_wilcoxon_holm']:.2g})")

    # McNemar theo từng mức: 25 scenario độc lập mỗi (map, k)
    lv = []
    for a, b in pairs:
        for m in maps:
            for k in sorted({r["k"] for r in recs if r["map"] == m}):
                ds = [d for d in by.values() if a in d and b in d and d[a]["map"] == m and d[a]["k"] == k]
                oa = sum(solved(d[a]) and not solved(d[b]) for d in ds)
                ob = sum(solved(d[b]) and not solved(d[a]) for d in ds)
                lv.append({"A": LABEL[a], "B": LABEL[b], "map": m, "k": k, "n": len(ds),
                           "solved_A": sum(solved(d[a]) for d in ds), "solved_B": sum(solved(d[b]) for d in ds),
                           "only_A": oa, "only_B": ob, "mcnemar_p": mcnemar_exact(oa, ob)})
    for row, p in zip(lv, holm([r["mcnemar_p"] for r in lv])):
        row["mcnemar_p_holm"] = p
    with open(os.path.join(args.out_dir, "mcnemar_by_level.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(lv[0].keys()))
        wr.writeheader()
        wr.writerows(lv)
    sig = [r for r in lv if r["mcnemar_p_holm"] < 0.05]
    print(f"McNemar theo mức: {len(sig)}/{len(lv)} kiểm định có p (Holm) < 0,05: "
          + ", ".join(f"{r['A']}-{r['B']} {r['map'].split('-')[0]} k={r['k']}" for r in sig))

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
    axes[0][0].set_ylabel("tỉ lệ giải được (%) trong 60 s")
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
                    ys.append(np.median([field(by[i][p], "hl_expanded") for i in ids]))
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
            data.append([math.log2((field(by[i][b], "hl_expanded") + 1) / (field(by[i][a], "hl_expanded") + 1)) for i in ids])
            labels.append(f"{LABEL[b][:4]}/{LABEL[a][:4]}\n{m.split('-')[0]}")
    ax.boxplot(data, showfliers=False)
    ax.set_xticks(range(1, len(labels) + 1), labels, fontsize=7)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_ylabel("log2(CT nodes B / CT nodes A)\n< 0: B nhỏ hơn")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "fig_ratio.png"), dpi=160)

    # độ phức tạp thực nghiệm: thời gian cho mỗi nút CT theo k, thang log–log.
    # Lấy mọi run có ít nhất 50 nút (cả run hết giờ, vì đây là chi phí mỗi nút, không phải tỉ lệ giải được).
    per_node = []
    slopes = []
    fig, axes = plt.subplots(1, len(maps), figsize=(4.2 * len(maps), 3.4), squeeze=False)
    for ax, m in zip(axes[0], maps):
        for p in POLICIES:
            groups = defaultdict(list)
            for r in recs:
                ex, rt = field(r, "hl_expanded"), field(r, "runtime_s")
                if r["map"] == m and r["solver_name"] == p and ex and ex >= 50 and rt and rt > 0:
                    groups[r["k"]].append(1e6 * rt / ex)
            ks = sorted(k for k in groups if len(groups[k]) >= 3)
            meds = [float(np.median(groups[k])) for k in ks]
            for k, md in zip(ks, meds):
                per_node.append({"map": m, "k": k, "policy": LABEL[p], "n": len(groups[k]), "us_per_node_median": round(md, 1)})
            if len(ks) >= 3:
                slope = float(np.polyfit(np.log(ks), np.log(meds), 1)[0])
                slopes.append({"map": m, "policy": LABEL[p], "levels": len(ks), "loglog_slope": round(slope, 2)})
                ax.plot(ks, meds, marker=markers[LABEL[p]], color=colors[LABEL[p]], label=f"{LABEL[p]} (hệ số góc {slope:.2f})")
        ax.set_xscale("log")
        ax.set_yscale("log")
        from matplotlib.ticker import FixedLocator, NullFormatter, ScalarFormatter
        lv = sorted({r["k"] for r in recs if r["map"] == m})
        ax.xaxis.set_major_locator(FixedLocator(lv))
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_formatter(ScalarFormatter())
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_title(m, fontsize=10)
        ax.set_xlabel("số agent k (log)")
        ax.grid(alpha=0.3, which="both")
        ax.legend(fontsize=7)
    axes[0][0].set_ylabel("µs cho mỗi nút CT (median, log)")
    fig.tight_layout()
    fig.savefig(os.path.join(args.out_dir, "fig_loglog.png"), dpi=160)
    with open(os.path.join(args.out_dir, "time_per_node.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(per_node[0].keys()))
        wr.writeheader()
        wr.writerows(per_node)
    with open(os.path.join(args.out_dir, "loglog_slopes.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(slopes[0].keys()))
        wr.writeheader()
        wr.writerows(slopes)
    print("Hệ số góc log–log của thời gian mỗi nút CT theo k:",
          ", ".join(f"{s['policy']} {s['map'].split('-')[0]} {s['loglog_slope']}" for s in slopes))

    # chi phí chọn conflict (MDD) so với tổng runtime, chỉ Cardinal-first
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for m in maps:
        ok = [r for r in recs if r["solver_name"] == "cbs-cardinal" and r["map"] == m and solved(r) and field(r, "runtime_s") > 0.01]
        ax.scatter([field(r, "hl_expanded") for r in ok],
                   [100 * field(r, "runtime_detect_s") / field(r, "runtime_s") for r in ok],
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
