"""Vẽ toàn bộ hình tv3_*.pdf của báo cáo phần TV3 từ dữ liệu thô.

  python nguon-hinh/ve_hinh_tv3.py <đường dẫn tới TV3_conflict_benchmark> [thư mục ghi hình]

Cần numpy và matplotlib. Các hình số liệu đọc results/ablation_test.jsonl và results/report/*.csv.
Hình minh họa dùng đúng hai bài toán nhỏ đã được giải lại bằng cbs_tv3.
"""
import collections, csv, json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter, NullLocator

ROOT = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
INK, MUTED, GRID = "#222222", "#666666", "#dddddd"
COL = {"cbs-first": "#0072B2", "cbs-earliest": "#D55E00", "cbs-cardinal": "#009E73"}
MK = {"cbs-first": "o", "cbs-earliest": "s", "cbs-cardinal": "^"}
LAB = {"cbs-first": "First", "cbs-earliest": "Earliest", "cbs-cardinal": "Cardinal-first"}
P = list(COL)
MAPS = [("random-32-32-20", "Bản đồ ngẫu nhiên"), ("maze-32-32-2", "Mê cung"), ("warehouse-10-20-10-2-1", "Kho")]
A1, A2, A1L, A2L, RED = "#2b4fa8", "#c46a12", "#d3dcf5", "#fbdfc0", "#b3261e"
CHART = {"font.family": "DejaVu Sans", "font.size": 8, "mathtext.fontset": "dejavusans"}
SCHEMA = {"font.family": "Times New Roman", "font.size": 10, "mathtext.fontset": "stix"}
plt.rcParams.update({"pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#888888", "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.linewidth": .8})


def vn(x, d=0):
    return f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".pdf"), bbox_inches="tight", pad_inches=.03)
    plt.close(fig)


def load():
    r = {}
    for ln in open(os.path.join(ROOT, "results/ablation_test.jsonl"), encoding="utf-8"):
        if ln.strip():
            x = json.loads(ln); r[x["run_id"]] = x
    return list(r.values())


R = load()
ok = lambda r: r["status"] in ("success", "solved")
BY = collections.defaultdict(dict)
for r in R:
    BY[r["instance_id"]][r["solver_name"]] = r
KS = {m: sorted({r["k"] for r in R if r["map"] == m}) for m, _ in MAPS}


def grid_axes(ax, axis="both"):
    ax.grid(True, axis=axis, color=GRID, lw=.6); ax.set_axisbelow(True)


# ------------------------------------------------------------------ hình minh họa
def agent(ax, x, y, s, c, l, r=.27, fs=10):
    ax.add_patch(Circle((x, y), r, fc=l, ec=c, lw=1.3, zorder=5))
    ax.text(x, y - .01, s, ha="center", va="center", fontsize=fs, zorder=6)


def arrow(ax, a, b, c, rad=0, lw=1.4, sh=0, ls="-", z=4):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, color=c, lw=lw, shrinkA=sh, shrinkB=sh,
                                 connectionstyle=f"arc3,rad={rad}", ls=ls, zorder=z))


def box(ax, x, y, w, h, s, ec="#555555", fc="white", fs=9, lw=1.1):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=.08", fc=fc, ec=ec, lw=lw, zorder=3))
    ax.text(x, y, s, ha="center", va="center", fontsize=fs, zorder=4, linespacing=1.25)


def fig_mdd():
    plt.rcParams.update(SCHEMA)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.7, 2.75), gridspec_kw={"width_ratios": [1, 1.75], "wspace": .05})
    walls = {(0, 1), (2, 0)}
    for x in range(4):
        for y in range(4):
            fc = "#8a8a8a" if (x, y) in walls else "#f6cfcb" if (x, y) == (3, 1) else "#fdeeee" if (x, y) == (2, 1) else "white"
            ax.add_patch(Rectangle((x - .5, y - .5), 1, 1, fc=fc, ec="#555555", lw=1))
    p1, p2 = [(2, 3), (2, 2), (2, 1), (3, 1), (3, 0)], [(1, 2), (1, 1), (2, 1), (3, 1)]
    for p, c, o in ((p1, A1, .09), (p2, A2, -.09)):
        q = [(x + o, y + o) for x, y in p]
        ax.plot(*zip(*q), color=c, lw=1.8, zorder=3, solid_joinstyle="round")
        arrow(ax, q[-2], q[-1], c, z=3)
    agent(ax, 2, 3, "$a_1$", A1, A1L); agent(ax, 1, 2, "$a_2$", A2, A2L)
    ax.text(3.27, -.27, "$g_1$", color=A1, ha="center", va="center"); ax.text(3.3, 1.32, "$g_2$", color=A2, ha="center", va="center")
    ax.text(1.68, .68, "$u$", ha="center", va="center"); ax.text(2.68, .68, "$v$", ha="center", va="center")
    ax.set_xlim(-.6, 3.6); ax.set_ylim(4.05, -.6); ax.set_aspect("equal"); ax.axis("off")
    ax.text(1.5, 3.95, "(a) Bản đồ và đường đi ở nút gốc", ha="center", fontsize=10, weight="bold")
    # MDD
    X = 1.35
    n1 = {(0, 0): "$s_1$", (1, .42): "", (1, -.42): "", (2, .42): "$u$", (2, -.42): "", (3, 0): "$v$", (4, 0): "$g_1$"}
    e1 = [((0, 0), (1, .42)), ((0, 0), (1, -.42)), ((1, .42), (2, .42)), ((1, .42), (2, -.42)), ((1, -.42), (2, -.42)), ((2, .42), (3, 0)), ((2, -.42), (3, 0)), ((3, 0), (4, 0))]
    n2 = {(0, 0): "$s_2$", (1, .42): "", (1, -.42): "", (2, .42): "$u$", (2, -.42): "", (3, 0): "$g_2$"}
    e2 = [((0, 0), (1, .42)), ((0, 0), (1, -.42)), ((1, .42), (2, .42)), ((1, -.42), (2, .42)), ((1, -.42), (2, -.42)), ((2, .42), (3, 0)), ((2, -.42), (3, 0))]
    for y0, ns, es, c, l, nm in ((2.2, n1, e1, A1, A1L, "$a_1$"), (0, n2, e2, A2, A2L, "$a_2$")):
        bx.text(-.75, y0, nm, ha="center", va="center", fontsize=11)
        for a, b in es:
            arrow(bx, (a[0] * X, y0 + a[1]), (b[0] * X, y0 + b[1]), c, lw=1.1, sh=9)
        for (t, dy), s in ns.items():
            hot = t == 3
            bx.add_patch(Circle((t * X, y0 + dy), .25, fc=l, ec=RED if hot else c, lw=2 if hot else 1.1, zorder=5))
            bx.text(t * X, y0 + dy - .01, s, ha="center", va="center", fontsize=9.5, zorder=6)
    for t in range(5):
        bx.text(t * X, 3.12, f"$t={t}$", ha="center", fontsize=9, color=MUTED)
    bx.plot([2 * X] * 2, [2.2 + .42 - .27 - .84 - .02, .42 + .27], color="none")
    bx.add_patch(FancyArrowPatch((2 * X + .22, 2.2 + .28), (2 * X + .22, .42 + .15), arrowstyle="-", color="#999999", lw=1.2, ls=(0, (4, 3)), connectionstyle="arc3,rad=-.35", zorder=2))
    bx.plot([3 * X] * 2, [2.2 - .27, .27], color=RED, lw=1.5, ls=(0, (4, 3)))
    bx.text(3 * X + .15, 1.1, "cardinal tại $(v,3)$", color=RED, fontsize=9.5, va="center")
    bx.text(2 * X - .3, 1.1, "non-cardinal tại $(u,2)$", color=MUTED, fontsize=9.5, va="center", ha="right")
    bx.set_xlim(-1, 6.6); bx.set_ylim(-1.3, 3.45); bx.set_aspect("equal"); bx.axis("off")
    bx.text(2.7, -1.2, "(b) MDD của hai tác tử ở nút gốc", ha="center", fontsize=10, weight="bold")
    save(fig, "tv3_mdd")


def fig_trees():
    plt.rcParams.update(SCHEMA)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.7, 2.9), gridspec_kw={"width_ratios": [2.35, 1], "wspace": .04})
    G, S = "#eef0f3", "#d8efe5"
    N = {0: (3.1, 3), 1: (1.2, 2), 2: (5.0, 2), 3: (.45, 1), 4: (1.95, 1), 5: (4.05, 1), 6: (5.95, 1), 7: (3.3, 0), 8: (4.8, 0)}
    txt = {0: "7\nnon", 1: "7\ncardinal", 2: "7\nsemi", 5: "7\ncardinal"}
    for a, b, s in ((0, 1, "$(1,u,2)$"), (0, 2, "$(2,u,2)$"), (1, 3, ""), (1, 4, ""), (2, 5, ""), (2, 6, ""), (5, 7, ""), (5, 8, "")):
        ax.plot([N[a][0], N[b][0]], [N[a][1] - .29, N[b][1] + .29], color="#888888", lw=1)
        if s:
            ax.text((N[a][0] + N[b][0]) / 2 + (-.12 if b == 1 else .12), 2.56, s, fontsize=8.5, ha="right" if b == 1 else "left", color=MUTED)
    for i, (x, y) in N.items():
        if i in txt:
            box(ax, x, y, 1.12, .58, txt[i], fc=G, fs=9.5)
        else:
            box(ax, x, y, .62, .5, "8", fc=S if i == 4 else "white", ec="#1b7f5c" if i == 4 else "#555555", lw=1.8 if i == 4 else 1.1, fs=9.5)
    ax.set_xlim(0, 6.4); ax.set_ylim(-.85, 3.4); ax.axis("off")
    ax.text(3.2, -.75, "(a) First và Earliest: sinh 9 nút, mở rộng 5 nút", ha="center", fontsize=10, weight="bold")
    M = {0: (1.5, 3), 1: (.7, 2), 2: (2.3, 2)}
    for b, s in ((1, "$(1,v,3)$"), (2, "$(2,v,3)$")):
        bx.plot([1.5, M[b][0]], [2.71, 2.25], color="#888888", lw=1)
        bx.text(M[b][0] + (.15 if b == 1 else -.15), 2.56, s, fontsize=8.5, ha="right" if b == 1 else "left", color=MUTED)
    box(bx, 1.5, 3, 1.12, .58, "7\ncardinal", fc=G, fs=9.5)
    box(bx, .7, 2, .62, .5, "8", fs=9.5); box(bx, 2.3, 2, .62, .5, "8", fc=S, ec="#1b7f5c", lw=1.8, fs=9.5)
    bx.set_xlim(-.1, 3.1); bx.set_ylim(-.85, 3.4); bx.axis("off")
    bx.text(1.5, -.75, "(b) Cardinal-first:\nsinh 3 nút, mở rộng 2 nút", ha="center", va="center", fontsize=10, weight="bold")
    save(fig, "tv3_trees")


def fig_goal():
    plt.rcParams.update(SCHEMA)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.7, 2.35), gridspec_kw={"width_ratios": [1.15, 1], "wspace": .18})
    for x in range(7):
        ax.add_patch(Rectangle((x - .5, .5), 1, 1, fc="#f6cfcb" if x == 2 else "white", ec="#555555", lw=1))
        ax.add_patch(Rectangle((x - .5, -.5), 1, 1, fc="white" if x == 1 else "#8a8a8a", ec="#555555", lw=1))
    agent(ax, 1, 0, "$a_1$", A1, A1L); agent(ax, 6, 1, "$a_2$", A2, A2L)
    ax.text(2, 1, "$g_1$", color=A1, ha="center", va="center"); ax.text(0, 1, "$g_2$", color=A2, ha="center", va="center")
    ax.plot([1, 1, 1.62], [.3, 1, 1], color=A1, lw=1.6); arrow(ax, (1.2, 1), (1.78, 1), A1)
    arrow(ax, (5.7, 1), (2.32, 1), A2)
    ax.set_xlim(-.6, 6.6); ax.set_ylim(2.15, -.6); ax.set_aspect("equal"); ax.axis("off")
    ax.text(3, 2.1, "(a) Bản đồ và đường đi", ha="center", fontsize=10, weight="bold")
    t = range(7)
    bx.axvspan(2, 6.4, color="#f0f2f8", zorder=0)
    bx.plot([1, 2, 6], [1, 2, 2], color=A1, lw=1.8, marker="o", ms=0)
    bx.plot(range(1, 7), [1, 2, 2, 2, 2, 2], "o", color=A1, ms=5)
    bx.plot(list(t), [6 - i for i in t], "-s", color=A2, lw=1.8, ms=5)
    bx.plot(4, 2, "o", ms=13, mfc="none", mec=RED, mew=1.8)
    bx.annotate("vertex conflict\ntại $(g_1,4)$", (4.12, 2.2), (4.35, 4.2), fontsize=9, color=RED, arrowprops=dict(arrowstyle="-", color=RED, lw=.8))
    bx.text(1.1, .35, "$a_1$", color=A1); bx.text(.45, 5.75, "$a_2$", color=A2)
    bx.text(2.12, 6.25, "$a_1$ đã dừng ở đích ($t\\geq T_1=2$)", fontsize=8.5, color=MUTED, va="center")
    bx.set_xlim(-.2, 6.4); bx.set_ylim(-.3, 6.7); bx.set_xticks(range(7)); bx.set_yticks([0, 2, 4, 6])
    bx.set_xlabel("thời điểm $t$"); bx.set_ylabel("ô trên hành lang"); bx.tick_params(labelsize=8.5)
    bx.text(3.1, -2.75, "(b) Vị trí theo thời gian", ha="center", fontsize=10, weight="bold")
    save(fig, "tv3_goal")


def fig_pipeline():
    plt.rcParams.update(SCHEMA)
    fig, ax = plt.subplots(figsize=(6.7, 2.3))
    T = [(1.0, "Dữ liệu MovingAI\n33 bản đồ,\n1.650 file scenario"), (3.35, "Sinh manifest\nmake_manifest.py\n450 instance, SHA-1"),
         (5.7, "Chạy solver\nrun_benchmark.py\n1.350 lần, 60 giây"), (8.05, "Kết quả thô\nJSONL, mỗi dòng\nmột lần chạy")]
    for x, s in T:
        box(ax, x, 2.2, 2.0, 1.15, s, fs=8.7, fc="#f4f6f9")
    B = [(8.05, "Bảng, hình, kiểm định\nablation_report.py"), (5.7, "Validator độc lập\naudit.py"), (3.35, "Mô phỏng\nPlanViz")]
    for x, s in B:
        box(ax, x, .5, 2.0, .85, s, fs=8.7, fc="#eef6f2" if x > 8 else "white")
    for a, b in ((2.0, 2.35), (4.35, 4.7), (6.7, 7.05)):
        arrow(ax, (a, 2.2), (b, 2.2), "#555555")
    arrow(ax, (8.05, 1.62), (8.05, .93), "#555555"); arrow(ax, (5.7, 1.62), (5.7, .93), "#555555"); arrow(ax, (4.7, .5), (4.35, .5), "#555555")
    ax.text(5.82, 1.27, "đường đi (--paths)", fontsize=8.8, color=MUTED, va="center")
    ax.text(3.35, 1.27, "dev: scenario even 1–5\ntest: scenario random 1–25", fontsize=8.8, color=MUTED, va="center", ha="center")
    ax.set_xlim(-.05, 9.1); ax.set_ylim(0, 2.85); ax.axis("off")
    save(fig, "tv3_pipeline")


def read_map(m):
    f = open(find(m + ".map"), encoding="utf-8").read().split("\n")
    h = int(f[1].split()[1]); w = int(f[2].split()[1])
    return np.array([[c in ".GS" for c in ln[:w]] for ln in f[4:4 + h]])


def find(name):
    for d, _, fs in os.walk(os.path.join(ROOT, "data")):
        if name in fs:
            return os.path.join(d, name)
    raise SystemExit("không thấy " + name)


def fig_maps():
    plt.rcParams.update(CHART)
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 1.75), gridspec_kw={"width_ratios": [1, 1, 2.45], "wspace": .08})
    for a, (m, t) in zip(ax, MAPS):
        g = read_map(m)
        a.imshow(np.where(g, 1., .25), cmap="gray", vmin=0, vmax=1, interpolation="nearest")
        a.set_xticks([]); a.set_yticks([])
        for s in a.spines.values():
            s.set_visible(True); s.set_color("#888888")
        a.set_title(f"{t}\n{g.shape[1]}×{g.shape[0]}, {vn(int(g.sum()))} ô trống", fontsize=8)
    save(fig, "tv3_maps")


def fig_demo():
    plt.rcParams.update(CHART)
    ps = []
    for ln in open(os.path.join(ROOT, "results/demo/random-32-32-20-k25-cardinal.paths"), encoding="utf-8").read().split("\n")[1:]:
        if ln.strip():
            ps.append([tuple(map(int, c.split(","))) for c in ln.split()[1:]])
    g = read_map("random-32-32-20")
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 2.4), gridspec_kw={"wspace": .06})
    for a, t in zip(ax, (0, 12, 48)):
        a.imshow(np.where(g, 1., .45), cmap="gray", vmin=0, vmax=1, interpolation="nearest")
        done = 0
        for p in ps:
            x, y = p[min(t, len(p) - 1)]; d = t >= len(p) - 1; done += d
            if not d:
                q = p[t:]; a.plot(*zip(*q), color="#0072B2", lw=.6, alpha=.45)
                a.plot(*p[-1], "s", ms=3.2, mfc="none", mec="#0072B2", mew=.7)
            a.plot(x, y, "o", ms=4.2, color="#009E73" if d else "#0072B2", mec="white", mew=.4)
        a.set_xticks([]); a.set_yticks([]); a.set_title(f"t = {t}, đã đến đích {done}/25", fontsize=8)
        for s in a.spines.values():
            s.set_visible(True); s.set_color("#888888")
    save(fig, "tv3_demo")


# ------------------------------------------------------------------ hình số liệu
def legend(fig, ps=P, y=1.0, extra=()):
    h = [plt.Line2D([], [], color=COL[p], marker=MK[p], lw=1.8, ms=5, label=LAB[p]) for p in ps] + list(extra)
    fig.legend(handles=h, loc="lower center", bbox_to_anchor=(.5, y), ncol=len(h), frameon=False, fontsize=8)


def fig_success():
    plt.rcParams.update(CHART)
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 2.2), sharey=True, gridspec_kw={"wspace": .1})
    for a, (m, t) in zip(ax, MAPS):
        for p in P:
            y = [100 * np.mean([ok(r) for r in R if r["map"] == m and r["k"] == k and r["solver_name"] == p]) for k in KS[m]]
            a.plot(KS[m], y, color=COL[p], marker=MK[p], lw=1.8, ms=5.5, mec="white", mew=.7, clip_on=False, zorder=3)
        a.set_title(t, fontsize=8.5); a.set_xticks(KS[m]); a.set_xlabel("Số tác tử k"); a.set_ylim(0, 100); grid_axes(a, "y")
    ax[0].set_ylabel("Tỷ lệ giải được (%)")
    legend(fig, y=.98); save(fig, "tv3_success")


def fig_scatter():
    plt.rcParams.update(CHART)
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 2.55), sharey=True, gridspec_kw={"wspace": .17})
    TO = 1e6
    for a, (m, t) in zip(ax, MAPS):
        a.axvspan(4.5e5, 2.2e6, color="#f1f1f1", zorder=0)
        a.plot([1, 3e5], [1, 3e5], color=MUTED, lw=1.1, ls=(0, (6, 4)), zorder=1)
        rng = np.random.default_rng(1)
        for p in P[:2]:
            X, Y = [], []
            for d in BY.values():
                if d[p]["map"] == m and ok(d["cbs-cardinal"]):
                    X.append(d[p]["result"]["expanded"] if ok(d[p]) else TO * 10 ** rng.uniform(-.22, .22)); Y.append(d["cbs-cardinal"]["result"]["expanded"])
            a.scatter(X, Y, s=13, marker=MK[p], color=COL[p], alpha=.6, lw=.3, ec="white", zorder=3)
        a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(.8, 2.2e6); a.set_ylim(.8, 3e5); a.set_title(t, fontsize=8.5)
        a.xaxis.set_major_locator(FixedLocator([1, 1e2, 1e4, TO])); a.xaxis.set_minor_locator(NullLocator())
        a.set_xticklabels(["1", "$10^2$", "$10^4$", "hết giờ"]); a.set_xlabel("Số nút của First / Earliest"); grid_axes(a)
    ax[0].set_ylabel("Số nút của Cardinal-first")
    h = [plt.Line2D([], [], color=COL[p], marker=MK[p], lw=0, ms=5, label="so với " + LAB[p]) for p in P[:2]] + [plt.Line2D([], [], color=MUTED, lw=1.1, ls=(0, (6, 4)), label="bằng nhau")]
    fig.legend(handles=h, loc="lower center", bbox_to_anchor=(.5, .97), ncol=3, frameon=False, fontsize=8)
    save(fig, "tv3_scatter")


def fig_cactus():
    plt.rcParams.update(CHART)
    fig, a = plt.subplots(figsize=(4.6, 2.5))
    for p in P:
        t = np.sort([r["result"]["runtime"] for r in R if r["solver_name"] == p and ok(r)])
        a.step(np.r_[t, 60], np.r_[np.arange(1, len(t) + 1), len(t)], where="post", color=COL[p], lw=1.8, ls="--" if p == "cbs-earliest" else "-")
        if p != "cbs-earliest":
            a.text(66, len(t), "Cardinal-first: 349" if p == P[2] else "First, Earliest: 239", va="center", fontsize=8)
    a.set_xscale("log"); a.set_xlim(1e-3, 60); a.set_ylim(0, 450); a.set_xticks([1e-3, 1e-2, .1, 1, 10, 60])
    a.set_xticklabels(["0,001", "0,01", "0,1", "1", "10", "60"]); a.xaxis.set_minor_locator(NullLocator())
    a.set_xlabel("Giới hạn thời gian (giây)"); a.set_ylabel("Số instance giải được (trên 450)"); grid_axes(a)
    h = [plt.Line2D([], [], color=COL[p], lw=1.8, ls="--" if p == "cbs-earliest" else "-", label=LAB[p]) for p in P]
    a.legend(handles=h, frameon=False, loc="upper left", fontsize=8); save(fig, "tv3_cactus")


def stacked(ax, rows, colors, inks, names):
    for i, (lab, v) in enumerate(rows):
        left = 0
        for x, c, k in zip(v, colors, inks):
            ax.barh(i, x, left=left, height=.56, color=c, ec="white", lw=1.4)
            if x >= 7:
                ax.text(left + x / 2, i, vn(x, 1), ha="center", va="center", color=k, fontsize=7.5)
            left += x
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows]); ax.set_ylim(len(rows) - .5, -.5); ax.set_xticks([0, 25, 50, 75, 100]); ax.set_xlim(0, 100)
    ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)


def fig_profile():
    plt.rcParams.update(CHART)
    C, K, names = ["#4a3aa7", "#d99a1c", "#c9ccd1"], ["white", INK, INK], ["chọn xung đột (gồm MDD)", "low-level search", "phần còn lại"]
    fig, ax = plt.subplots(1, 2, figsize=(6.7, 1.55), sharey=True, gridspec_kw={"wspace": .1})
    for a, st, t in zip(ax, (True, False), ("Các lần giải được", "Các lần hết thời gian")):
        rows = []
        for p in P:
            q = [r["result"] for r in R if r["solver_name"] == p and ok(r) == st and r["result"]["runtime"] > .05]
            T = sum(x["runtime"] for x in q); s = 100 * sum(x["select_s"] for x in q) / T; l = 100 * sum(x["lowlevel_s"] for x in q) / T
            rows.append((LAB[p], (s, l, 100 - s - l))); print("profile", st, p, len(q), round(s, 1), round(l, 1), round(100 - s - l, 1))
        stacked(a, rows, C, K, names); a.set_title(t, fontsize=8.5); a.set_xlabel("Tỷ trọng trong tổng runtime (%)")
    fig.legend(handles=[Rectangle((0, 0), 1, 1, color=c, label=n) for c, n in zip(C, names)], loc="lower center", bbox_to_anchor=(.5, 1.0), ncol=3, frameon=False, fontsize=8)
    save(fig, "tv3_profile")


def fig_types():
    plt.rcParams.update(CHART)
    C, K, names = ["#00573f", "#3fae88", "#c4e6d9"], ["white", INK, INK], ["cardinal", "semi-cardinal", "non-cardinal"]
    fig, a = plt.subplots(figsize=(5.6, 1.65)); rows = []
    for m, t in MAPS + [(None, "Cả ba bản đồ")]:
        q = [r["result"] for r in R if r["solver_name"] == P[2] and ok(r) and m in (None, r["map"])]
        T = sum(x["classified"] for x in q); rows.append((t, [100 * sum(x[k] for x in q) / T for k in ("cardinal", "semi", "non")]))
    stacked(a, rows, C, K, names); a.set_xlabel("Tỷ lệ trong số xung đột đã phân loại (%)")
    fig.legend(handles=[Rectangle((0, 0), 1, 1, color=c, label=n) for c, n in zip(C, names)], loc="lower center", bbox_to_anchor=(.5, .9), ncol=3, frameon=False, fontsize=8)
    save(fig, "tv3_types")


def fig_loglog():
    plt.rcParams.update(CHART)
    rows = list(csv.DictReader(open(os.path.join(ROOT, "results/report/time_per_node.csv"), encoding="utf-8")))
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 2.3), sharey=True, gridspec_kw={"wspace": .1})
    for a, (m, t) in zip(ax, MAPS):
        for p in P:
            q = [(int(r["k"]), float(r["us_per_node_median"]) / 1000) for r in rows if r["map"] == m and r["policy"] == LAB[p]]
            a.plot(*zip(*q), color=COL[p], marker=MK[p], lw=1.8, ms=5.5, mec="white", mew=.7)
        if m != "maze-32-32-2":
            k = np.array([KS[m][1], KS[m][-1]], float); y0 = .125 if m.startswith("random") else .3
            a.plot(k, y0 * k / k[0], color=MUTED, lw=1.1, ls=(0, (6, 4))); a.text(k[1], y0 * .92, "tuyến tính theo k", ha="right", va="top", fontsize=7.5, color=MUTED)
        a.set_xscale("log"); a.set_yscale("log"); a.set_ylim(.08, 12); a.set_title(t, fontsize=8.5)
        a.xaxis.set_major_locator(FixedLocator([k for k in KS[m] if k not in (70,)])); a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}")); a.xaxis.set_minor_formatter(NullFormatter()); a.xaxis.set_minor_locator(NullLocator())
        a.yaxis.set_major_locator(FixedLocator([.1, 1, 10])); a.set_yticklabels(["0,1", "1", "10"]); a.set_xlabel("Số tác tử k (thang log)"); grid_axes(a)
    ax[0].set_ylabel("Thời gian mỗi nút CT (ms)"); legend(fig, y=.98); save(fig, "tv3_loglog")


def fig_inherit():
    """Phần mở rộng: cặp phải dò lại và ô MDD dùng chung."""
    plt.rcParams.update(SCHEMA)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.7, 2.95), gridspec_kw={"width_ratios": [1, 1.55], "wspace": .08})
    keep, new, a = "#e3e8f4", "#f0a35a", 4
    for i in range(1, 9):
        for j in range(i + 1, 9):
            ax.add_patch(Rectangle((j - .5, i - .5), 1, 1, fc=new if a in (i, j) else keep, ec="white", lw=1.6))
        if i > 1:
            ax.text(i, .1, f"$a_{i}$", ha="center", va="center", fontsize=9, color=RED if i == a else INK)
        if i < 8:
            ax.text(i + .3, i, f"$a_{i}$", ha="right", va="center", fontsize=9, color=RED if i == a else INK)
    for y, c, t in ((7.2, keep, "giữ từ nút cha: 21 cặp"), (8.05, new, "dò lại: 7 cặp")):
        ax.add_patch(Rectangle((-.2, y - .28), .56, .56, fc=c, ec="none")); ax.text(.55, y, t, va="center", fontsize=9)
    ax.set_xlim(-.4, 8.6); ax.set_ylim(8.6, -.4); ax.set_aspect("equal"); ax.axis("off")
    ax.text(4.1, 9.35, "(a) Các cặp tác tử ở nút con", ha="center", fontsize=9.5, weight="bold")

    def row(x0, y, title, changed=None, empty=(3,)):
        bx.text(x0 + 1.7, y + (.62 if changed is None else -.7), title, ha="center", fontsize=9.5)
        for i in range(5):
            own = changed == i
            fc = new if own else ("white" if i in empty else "#7f97cf") if changed is None else keep
            bx.add_patch(Rectangle((x0 + i * .7, y - .3), .6, .6, fc=fc, ec=A1 if not own else A2, lw=1.1,
                                   ls=(0, (3, 2)) if (changed is None and i in empty) else "-"))
            bx.text(x0 + i * .7 + .3, y, f"$a_{i + 1}$", ha="center", va="center", fontsize=9, color="white" if changed is None and i not in empty else INK)
    row(2.35, 3.1, "nút cha")
    row(0, .75, "nút con 1 ($a=a_2$)", 1)
    row(4.7, .75, "nút con 2 ($a=a_5$)", 4)
    for x0, ch in ((0, 1), (4.7, 4)):
        for i in range(5):
            if i != ch:
                bx.plot([x0 + i * .7 + .3, 2.35 + i * .7 + .3], [1.07, 2.78], color=A1 if i != 3 else RED, lw=.7 if i != 3 else 1.3, alpha=.45 if i != 3 else .95, zorder=1)
    for x, fc, ec, ls, t in ((-.1, "#7f97cf", A1, "-", "MDD đã dựng"), (2.75, "white", A1, (0, (3, 2)), "ô trống dùng chung"), (6.25, new, A2, "-", "ô mới")):
        bx.add_patch(Rectangle((x, -.97), .34, .34, fc=fc, ec=ec, ls=ls, lw=1)); bx.text(x + .46, -.8, t, va="center", fontsize=9)
    bx.set_xlim(-.2, 8.4); bx.set_ylim(-2.05, 4.1); bx.axis("off")
    bx.text(4.1, -1.75, "(b) Ô MDD của nút cha và hai nút con", ha="center", fontsize=9.5, weight="bold")
    save(fig, "tv3_inherit")


GOC, MR = "#7a7f87", "#009E73"   # bản gốc, bản mở rộng (cùng màu Cardinal-first)


def fig_ext_node():
    """Phần mở rộng: thời gian mỗi nút CT theo số tác tử, bản gốc và bản mở rộng."""
    plt.rcParams.update(CHART)
    rows = list(csv.DictReader(open(os.path.join(ROOT, "results/report/extension_by_level.csv"), encoding="utf-8")))
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 2.3), sharey=True, gridspec_kw={"wspace": .1})
    for a, (m, t) in zip(ax, MAPS):
        for e, c, mk, ls in (("none", GOC, "s", (0, (4, 2))), ("all", MR, "^", "-")):
            q = [(int(r["k"]), float(r["ms_per_node_" + e])) for r in rows if r["map"] == m and r["ms_per_node_" + e]]
            a.plot(*zip(*q), color=c, marker=mk, ls=ls, lw=1.8, ms=5.5, mec="white", mew=.7)
        a.set_yscale("log"); a.set_ylim(.05, 12); a.set_title(t, fontsize=8.5); a.set_xticks(KS[m])
        a.yaxis.set_major_locator(FixedLocator([.1, 1, 10])); a.set_yticklabels(["0,1", "1", "10"]); a.set_xlabel("Số tác tử k"); grid_axes(a)
    ax[0].set_ylabel("Thời gian mỗi nút CT (ms)")
    h = [plt.Line2D([], [], color=GOC, marker="s", ls=(0, (4, 2)), label="bản gốc"), plt.Line2D([], [], color=MR, marker="^", label="bản mở rộng")]
    fig.legend(handles=h, loc="lower center", bbox_to_anchor=(.5, .98), ncol=2, frameon=False, fontsize=8); save(fig, "tv3_ext_node")


def fig_ext_steps():
    """Phần mở rộng: tổng runtime sau khi bật thêm từng kỹ thuật, tách theo bước."""
    plt.rcParams.update(CHART)
    rows = list(csv.DictReader(open(os.path.join(ROOT, "results/report/extension_steps.csv"), encoding="utf-8")))
    names = [("none", "bản gốc"), ("inc", "+ kế thừa xung đột"), ("lazy", "+ lười, MDD chung"), ("all", "+ dùng lại khoảng cách")]
    C = ["#4a3aa7", "#d99a1c", "#c9ccd1"]
    fig, ax = plt.subplots(1, 3, figsize=(6.7, 1.7), sharey=True, gridspec_kw={"wspace": .14})
    for a, (m, t) in zip(ax, MAPS):
        top = 0
        for y, (e, _) in enumerate(names):
            r = next(x for x in rows if x["map"] == m and x["ext"] == e); tot = float(r["runtime_s"]); x0 = 0; top = max(top, tot)
            sel, ll = float(r["select_s"]), float(r["lowlevel_s"])
            for v, c in zip((sel, ll, tot - sel - ll), C):
                a.barh(y, v, left=x0, height=.62, color=c, ec="white", lw=1); x0 += v
            a.text(x0, y, " " + vn(tot, 0 if tot >= 100 else 1), va="center", fontsize=7.5)
        a.set_xlim(0, top * 1.24); a.set_title(t, fontsize=8.5); a.set_xlabel("Tổng runtime (giây)"); grid_axes(a, "x")
        a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: vn(v)))
    ax[0].set_yticks(range(4)); ax[0].set_yticklabels([n for _, n in names]); ax[0].invert_yaxis()
    fig.legend(handles=[Rectangle((0, 0), 1, 1, color=c, label=n) for c, n in zip(C, ("chọn xung đột (gồm MDD)", "low-level search", "phần còn lại"))],
               loc="lower center", bbox_to_anchor=(.5, .98), ncol=3, frameon=False, fontsize=8)
    save(fig, "tv3_ext_steps")


if __name__ == "__main__":
    for f in (fig_mdd, fig_trees, fig_goal, fig_pipeline, fig_maps, fig_demo, fig_success, fig_scatter, fig_cactus, fig_profile, fig_types, fig_loglog, fig_inherit, fig_ext_node, fig_ext_steps):
        f()
