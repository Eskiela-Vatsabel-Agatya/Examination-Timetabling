"""Read results/*.csv and write figures/*.png (300 dpi, sized for an 8.45 cm journal column).

    python experiments/make_figures.py

Axis labels are in Indonesian (the paper body is Indonesian). One color + marker + line style
per algorithm, defined once in STYLE, so identity never depends on color alone (grayscale print).
"""

from __future__ import annotations

import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
RES = os.path.join(ROOT, "results")
FIG = os.path.join(ROOT, "figures")

COL_W = 8.45 / 2.54  # inches, one journal column
DPI = 300

# Categorical slots 1-5 of the validated reference palette, in fixed order.
STYLE = {
    "bnb": dict(color="#257de0", marker="o", ls="-", label="Branch and Bound"),
    "backtracking": dict(color="#f47230", marker="s", ls="--", label="Backtracking"),
    "greedy": dict(color="#00b894", marker="^", ls="-", label="Greedy Welsh–Powell"),
    "greedy-natural": dict(color="#f2a600", marker="v", ls=":", label="Greedy urutan asli"),
    "brute": dict(color="#ee7fac", marker="D", ls="none", label="Brute force"),
}
LB_STYLE = dict(color="#666666", marker="_", ls=(0, (1, 1.5)), label="Batas bawah (klik)")
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SETTING_TITLE = {
    "default": "Kepadatan standar (3–6 MK per mahasiswa)",
    "low": "Kepadatan rendah (2–4 MK per mahasiswa)",
}
ORDER = ["brute", "greedy", "greedy-natural", "backtracking", "bnb"]

plt.rcParams.update({
    "font.size": 7, "axes.titlesize": 7, "axes.labelsize": 7, "legend.fontsize": 6,
    "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "axes.edgecolor": AXIS,
    "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.2,
    "lines.markersize": 3.5, "savefig.dpi": DPI, "figure.dpi": 100,
    "legend.frameon": False,
})


def read(name):
    with open(os.path.join(RES, name), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def save(fig, name):
    os.makedirs(FIG, exist_ok=True)
    path = os.path.join(FIG, name)
    fig.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)
    print("wrote", path)


def settings_in(agg):
    return [s for s in SETTING_TITLE if any(r["setting"] == s for r in agg)]


def series(agg, setting, algo, key):
    pts = [(int(r["n"]), num(r[key]), r) for r in agg
           if r["setting"] == setting and r["algorithm"] == algo and int(r["runs"]) > 0]
    return sorted(pts, key=lambda p: p[0])


def _n_ticks(ax, agg):
    ns = sorted({int(r["n"]) for r in agg})
    ax.set_xticks(ns)
    ax.set_xticklabels([str(n) if n in (10, 30, 50, 75, 100, 150, 200) else "" for n in ns])


def _mem_guard_sizes(setting):
    """Sizes where every B&B run stopped on the live-node memory guard (from the raw CSV)."""
    path = os.path.join(RES, "e1_synthetic.csv")
    if not os.path.exists(path):
        return []
    by = {}
    for r in read("e1_synthetic.csv"):
        if r["setting"] == setting and r["algorithm"] == "bnb":
            by.setdefault(int(r["n"]), []).append("live-node limit" in r["note"])
    return sorted(n for n, v in by.items() if v and all(v))


def _mem_note(ax, setting, agg, key):
    ns = _mem_guard_sizes(setting)
    if not ns:
        return
    pts = [p for p in series(agg, setting, "bnb", key) if p[0] in ns]
    if not pts:
        return
    y = min(p[1] for p in pts)
    xm = (ns[0] + ns[-1]) / 2
    ax.annotate("B&B berhenti: batas memori\n2 juta simpul hidup", xy=(ns[0], y),
                xytext=(xm, y / 9), fontsize=5.5, color=STYLE["bnb"]["color"], ha="center",
                va="top", arrowprops=dict(arrowstyle="-", color=STYLE["bnb"]["color"], lw=0.6))


def legend_handles(algos, extra=()):
    hs = [Line2D([], [], color=STYLE[a]["color"], marker=STYLE[a]["marker"],
                 ls=STYLE[a]["ls"] if STYLE[a]["ls"] != "none" else "", label=STYLE[a]["label"])
          for a in algos]
    return hs + list(extra)


# ------------------------------------------------------------------ 1. runtime
def fig_runtime(agg, timeout_ms):
    sets = settings_in(agg)
    fig, axes = plt.subplots(len(sets), 1, figsize=(COL_W, 1.75 * len(sets) + 0.45), sharex=True)
    axes = [axes] if len(sets) == 1 else axes
    for ax, s in zip(axes, sets):
        for a in ORDER:
            pts = series(agg, s, a, "mean_time_ms")
            if not pts:
                continue
            st = STYLE[a]
            xs, ys = [p[0] for p in pts], [max(p[1], 1e-3) for p in pts]
            ax.plot(xs, ys, color=st["color"], ls=st["ls"], lw=1.2, zorder=2)
            for x, y, (_, _, r) in zip(xs, ys, pts):
                hollow = int(r["timed_out"]) > 0
                ax.plot(x, y, marker=st["marker"], color=st["color"], ls="",
                        mfc="white" if hollow else st["color"], mew=0.9, zorder=3)
        ax.axhline(timeout_ms, color=INK2, lw=0.8, ls=(0, (4, 2)), zorder=1)
        ax.text(max(int(r["n"]) for r in agg), timeout_ms * 1.35,
                f"batas waktu {timeout_ms / 1000:.0f} detik", color=INK2, fontsize=6, ha="right")
        _mem_note(ax, s, agg, "mean_time_ms")
        ax.set_yscale("log")
        ax.set_ylabel("Waktu rata-rata (ms, log)")
        ax.set_title(SETTING_TITLE[s], loc="left", color=INK)
        ax.set_ylim(top=timeout_ms * 4)
    axes[-1].set_xlabel("Jumlah mata kuliah (n)")
    _n_ticks(axes[-1], agg)
    extra = [Line2D([], [], color=INK2, marker="o", mfc="white", ls="",
                    label="≥1 percobaan timeout")]
    fig.legend(handles=legend_handles(ORDER, extra), loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.02), handlelength=2.2, columnspacing=1.0)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    save(fig, "fig_runtime_vs_n.png")


# ------------------------------------------------------------------ 2. slots
def fig_slots(agg):
    sets = settings_in(agg)
    fig, axes = plt.subplots(len(sets), 1, figsize=(COL_W, 1.75 * len(sets) + 0.45), sharex=True)
    axes = [axes] if len(sets) == 1 else axes
    algos = ["greedy", "greedy-natural", "backtracking", "bnb"]
    for ax, s in zip(axes, sets):
        lb = series(agg, s, "greedy", "mean_lb")
        ax.plot([p[0] for p in lb], [p[1] for p in lb], color=LB_STYLE["color"],
                ls=LB_STYLE["ls"], lw=1.0, zorder=1)
        for a in algos:
            pts = series(agg, s, a, "mean_slots")
            st = STYLE[a]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=st["color"], ls=st["ls"],
                    marker=st["marker"], zorder=2)
        ax.set_ylabel("Rata-rata jumlah slot")
        ax.set_title(SETTING_TITLE[s], loc="left")
    axes[-1].set_xlabel("Jumlah mata kuliah (n)")
    _n_ticks(axes[-1], agg)
    extra = [Line2D([], [], color=LB_STYLE["color"], ls=LB_STYLE["ls"], label=LB_STYLE["label"])]
    fig.legend(handles=legend_handles(algos, extra), loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.02), handlelength=2.2, columnspacing=1.0)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    save(fig, "fig_slots_vs_n.png")


# ------------------------------------------------------------------ 3. nodes
def fig_nodes(agg):
    sets = settings_in(agg)
    fig, axes = plt.subplots(len(sets), 1, figsize=(COL_W, 1.6 * len(sets) + 0.4), sharex=True)
    axes = [axes] if len(sets) == 1 else axes
    algos = ["backtracking", "bnb"]
    for ax, s in zip(axes, sets):
        for a in algos:
            pts = [p for p in series(agg, s, a, "mean_nodes") if p[1] and p[1] > 0]
            st = STYLE[a]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=st["color"], ls=st["ls"],
                    zorder=2)
            for x, y, r in pts:
                hollow = int(r["timed_out"]) > 0
                ax.plot(x, y, marker=st["marker"], color=st["color"], ls="",
                        mfc="white" if hollow else st["color"], mew=0.9, zorder=3)
        ax.set_yscale("log")
        _mem_note(ax, s, agg, "mean_nodes")
        ax.set_ylabel("Simpul diekspansi (log)")
        ax.set_title(SETTING_TITLE[s], loc="left")
    axes[-1].set_xlabel("Jumlah mata kuliah (n)")
    _n_ticks(axes[-1], agg)
    extra = [Line2D([], [], color=INK2, marker="o", mfc="white", ls="", label="≥1 percobaan timeout")]
    fig.legend(handles=legend_handles(algos, extra), loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.02), handlelength=2.2)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    save(fig, "fig_nodes_vs_n.png")


# ------------------------------------------------------------------ 4. greedy gap
def fig_gap(agg):
    sets = settings_in(agg)
    fig, axes = plt.subplots(len(sets), 1, figsize=(COL_W, 1.6 * len(sets) + 0.4), sharex=False)
    axes = [axes] if len(sets) == 1 else axes
    algos = ["greedy", "greedy-natural"]
    w = 0.38
    for ax, s in zip(axes, sets):
        ns = sorted({int(r["n"]) for r in agg if r["setting"] == s and r["algorithm"] == "greedy"
                     and int(r.get("known_optimum") or 0) > 0})
        for j, a in enumerate(algos):
            vals, labels = [], []
            for n in ns:
                r = next(r for r in agg if r["setting"] == s and r["algorithm"] == a
                         and int(r["n"]) == n)
                k, e = int(r["known_optimum"]), int(r["equals_optimum"])
                vals.append(100.0 * e / k)
                labels.append(k)
            xs = [i + (j - 0.5) * w for i in range(len(ns))]
            ax.bar(xs, vals, width=w - 0.04, color=STYLE[a]["color"], label=STYLE[a]["label"],
                   edgecolor="white", linewidth=0.6, zorder=2,
                   hatch="////" if a == "greedy-natural" else None)
            for x, v in zip(xs, vals):
                if v == 0:
                    ax.text(x, 1.5, "0", ha="center", va="bottom", fontsize=5.5, color=INK2)
        # number of instances with a proven optimum, printed above each group
        for i, n in enumerate(ns):
            r = next(r for r in agg if r["setting"] == s and r["algorithm"] == "greedy"
                     and int(r["n"]) == n)
            ax.text(i, 103, f"{r['known_optimum']}", ha="center", va="bottom", fontsize=5.5,
                    color=INK2)
        ax.set_xticks(range(len(ns)))
        ax.set_xticklabels([str(n) for n in ns])
        ax.set_ylim(0, 118)
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.set_ylabel("Greedy = optimum (%)")
        ax.set_title(SETTING_TITLE[s], loc="left")
        ax.set_xlabel("Jumlah mata kuliah (n)")
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=STYLE[a]["color"],
                                      hatch="////" if a == "greedy-natural" else None,
                                      ec="white", label=STYLE[a]["label"]) for a in algos],
               loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.025))
    fig.text(0.5, 0.0, "Angka di atas kelompok batang: jumlah instans dengan optimum terbukti",
             fontsize=5.5, color=INK2, ha="center")
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    save(fig, "fig_gap_greedy.png")


# ------------------------------------------------------------------ 5. toy graph
SLOT_FILL = {1: ("#9FE1CB", "#0F6E56"), 2: ("#CECBF6", "#534AB7"), 3: ("#F5C4B3", "#993C1D")}


def fig_toy():
    from timetabling import run_algorithm
    from timetabling.io import read_enrollment_csv

    g = read_enrollment_csv(os.path.join(ROOT, "data", "sample", "toy.csv"))
    r = run_algorithm("bnb", g)
    pos = {"ALG": (170, 40), "BD": (256, 102), "KAL": (223, 203), "FIS": (117, 203),
           "WEB": (84, 102)}  # same layout as the HTML demos
    who = {}
    with open(os.path.join(ROOT, "data", "sample", "toy.csv"), encoding="utf-8") as fh:
        rows = list(csv.reader(fh))[1:]
    by = {}
    for sid, c in rows:
        by.setdefault(sid, []).append(c)
    for sid, cs in by.items():
        who[frozenset(cs)] = sid
    fig, ax = plt.subplots(figsize=(COL_W, COL_W * 0.78))
    ax.set_aspect("equal")
    ax.axis("off")
    for u, v in g.edges():
        a, b = g.labels[u], g.labels[v]
        (x1, y1), (x2, y2) = pos[a], pos[b]
        ax.plot([x1, x2], [-y1, -y2], color="#8a8a8a", lw=1.0, zorder=1)
        mx, my = (x1 + x2) / 2, -(y1 + y2) / 2
        dx, dy = mx - 170, my + 125
        nrm = (dx * dx + dy * dy) ** 0.5 or 1
        ax.text(mx + 16 * dx / nrm, my + 16 * dy / nrm, who[frozenset((a, b))], ha="center",
                va="center", fontsize=6, color=INK2, style="italic")
    for v, lab in enumerate(g.labels):
        x, y = pos[lab]
        s = r.coloring[v]
        fill, edge = SLOT_FILL[s]
        ax.add_patch(plt.Circle((x, -y), 22, facecolor=fill, edgecolor=edge, lw=1.2, zorder=2))
        ax.text(x, -y + 4, lab, ha="center", va="center", fontsize=7.5, weight="bold", zorder=3)
        ax.text(x, -y - 9, f"slot {s}", ha="center", va="center", fontsize=5.5, zorder=3)
    ax.set_xlim(30, 330)
    ax.set_ylim(-250, 5)
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor=SLOT_FILL[k][0], edgecolor=SLOT_FILL[k][1],
                             label=f"Slot {k}") for k in (1, 2, 3)]
    ax.legend(handles=handles, loc="upper right", fontsize=6, bbox_to_anchor=(1.02, 1.0))
    ax.text(30, -248, "Sisi = ada mahasiswa yang sama (nama di tengah sisi)", fontsize=5.5,
            color=INK2)
    save(fig, "fig_toy_graph.png")


# ------------------------------------------------------------------ 6. Toronto
def fig_toronto(e2):
    rows = list(reversed(e2))  # first instance at the top
    fig, ax = plt.subplots(figsize=(COL_W, 0.36 * len(rows) + 0.8))
    ys = list(range(len(rows)))
    keys = [("greedy", "greedy_slots"), ("greedy-natural", "greedy_natural_slots"),
            ("backtracking", "bt_slots"), ("bnb", "bnb_slots")]
    off = {"greedy": 0.27, "greedy-natural": 0.09, "backtracking": -0.09, "bnb": -0.27}
    for y, r in zip(ys, rows):
        lb = num(r["lb"])
        vals = [num(r[k]) for _, k in keys if num(r[k]) is not None]
        ax.plot([lb, max(vals)], [y, y], color=GRID, lw=2.2, zorder=1, solid_capstyle="round")
        ax.plot(lb, y, marker="|", ms=13, mew=1.6, color=LB_STYLE["color"], zorder=2)
        if r.get("qu_timeslots"):
            ax.plot(num(r["qu_timeslots"]), y, marker="x", ms=4, mew=0.9, color=INK, zorder=4)
        for a, k in keys:
            v = num(r.get(k))
            if v is None:
                continue
            proven = (a == "backtracking" and r.get("bt_proven") == "True") or \
                     (a == "bnb" and r.get("bnb_proven") == "True")
            st = STYLE[a]
            ax.plot(v, y + off[a], marker=st["marker"], color=st["color"], ls="", ms=3.6,
                    mfc=st["color"] if (proven or a.startswith("greedy")) else "white",
                    mew=0.9, zorder=3)
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{r['instance']} (n={r['n']})" for r in rows])
    ax.set_xlabel("Jumlah slot")
    ax.grid(axis="y", visible=False)
    extra = [Line2D([], [], color=LB_STYLE["color"], marker="|", ls="", ms=7, mew=1.6,
                    label="Batas bawah (klik)"),
             Line2D([], [], color=INK, marker="x", ls="", label="Slot pada laman benchmark"),
             Line2D([], [], color=INK2, marker="o", mfc="white", ls="",
                    label="Eksak tidak selesai (batas waktu/memori)")]
    hs = [Line2D([], [], color=STYLE[a]["color"], marker=STYLE[a]["marker"], ls="",
                 label=STYLE[a]["label"]) for a, _ in keys]
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.legend(handles=hs + extra, loc="upper center", bbox_to_anchor=(0.42, -0.1), ncol=2,
              fontsize=5.8, handletextpad=0.3, columnspacing=0.8)
    save(fig, "fig_toronto_bar.png")


# ------------------------------------------------------------------ 7. flowchart
FLOW = [
    ("Data pendaftaran\n(CSV sintetis / benchmark Toronto)", "#eef4fc"),
    ("Pembentukan graf konflik\n(simpul = ujian, sisi = mahasiswa sama)", "#eef4fc"),
    ("Batas bawah (klik) dan\nbatas atas (greedy Welsh–Powell)", "#eef4fc"),
    ("Algoritma: brute force, greedy,\nbacktracking, branch and bound", "#fdf0e9"),
    ("Validasi pewarnaan\n(tidak ada bentrok)", "#fdf0e9"),
    ("Evaluasi: jumlah slot, waktu, simpul\ndiekspansi, penyebab berhenti", "#e8f7f2"),
]
MERMAID = """flowchart TD
    A["Data pendaftaran (CSV sintetis / benchmark Toronto)"] --> B["Pembentukan graf konflik"]
    B --> C["Batas bawah (klik) dan batas atas (greedy Welsh-Powell)"]
    C --> D["Algoritma: brute force, greedy, backtracking, branch and bound"]
    D --> E["Validasi pewarnaan (tidak ada bentrok)"]
    E --> F["Evaluasi: jumlah slot, waktu, simpul diekspansi, penyebab berhenti"]
"""


def fig_flowchart():
    h = 0.62
    fig, ax = plt.subplots(figsize=(COL_W, h * len(FLOW) + 0.1))
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, len(FLOW))
    bw, bh = 0.86, 0.6
    for i, (txt, fill) in enumerate(FLOW):
        y = len(FLOW) - i - 0.5
        ax.add_patch(FancyBboxPatch((0.5 - bw / 2, y - bh / 2), bw, bh,
                                    boxstyle="round,pad=0.0,rounding_size=0.06",
                                    fc=fill, ec="#7a7a7a", lw=0.8))
        ax.text(0.5, y, txt, ha="center", va="center", fontsize=6.8, linespacing=1.25)
        if i < len(FLOW) - 1:
            ax.annotate("", xy=(0.5, y - 1 + bh / 2), xytext=(0.5, y - bh / 2),
                        arrowprops=dict(arrowstyle="-|>", color="#555555", lw=0.9))
    save(fig, "fig_flowchart.png")
    with open(os.path.join(FIG, "fig_flowchart.mmd"), "w", encoding="utf-8") as fh:
        fh.write(MERMAID)


# ------------------------------------------------------------------ 8. E3 orders
def fig_e3(e3, refs):
    sets = [r["setting"] for r in refs]
    fig, axes = plt.subplots(len(sets), 1, figsize=(COL_W, 1.45 * len(sets) + 0.4))
    axes = [axes] if len(sets) == 1 else axes
    for ax, ref in zip(axes, refs):
        s = ref["setting"]
        vals = [int(r["slots"]) for r in e3 if r["setting"] == s]
        lo, hi = min(vals + [int(ref["optimum"])]), max(vals + [int(ref["natural"])])
        counts = {k: vals.count(k) for k in range(lo, hi + 1)}
        ax.bar(list(counts), list(counts.values()), width=0.8, color="#b6d5f8",
               edgecolor="white", zorder=2, label="Greedy urutan acak (100 urutan)")
        for key, a, lab in (("optimum", "bnb", "Optimum (B&B)"),
                            ("welsh_powell", "greedy", "Welsh–Powell"),
                            ("natural", "greedy-natural", "Urutan asli")):
            x = int(ref[key])
            ax.axvline(x, color=STYLE[a]["color"], ls=STYLE[a]["ls"], lw=1.4, zorder=3)
        ax.set_xticks(range(lo, hi + 1))
        ax.set_xlim(lo - 0.7, hi + 0.7)
        ax.set_ylabel("Frekuensi")
        ax.set_title(f"{SETTING_TITLE[s]}, n = 50", loc="left")
    axes[-1].set_xlabel("Jumlah slot")
    hs = [Line2D([], [], color=STYLE["bnb"]["color"], ls="-", lw=1.4, label="Optimum (B&B)"),
          Line2D([], [], color=STYLE["greedy"]["color"], ls="-", lw=1.4, label="Welsh–Powell"),
          Line2D([], [], color=STYLE["greedy-natural"]["color"], ls=":", lw=1.4,
                 label="Greedy urutan asli"),
          plt.Rectangle((0, 0), 1, 1, color="#b6d5f8",
                        label=f"Greedy urutan acak ({len(vals)} urutan)")]
    fig.legend(handles=hs, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    save(fig, "fig_greedy_orders.png")


def main(argv=None):
    import argparse
    global RES, FIG
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", default=RES)
    ap.add_argument("--figures", default=FIG)
    a = ap.parse_args(argv)
    RES, FIG = a.results, a.figures
    agg = read("e1_synthetic_agg.csv")
    env = open(os.path.join(RES, "environment.txt"), encoding="utf-8").read()
    timeout_ms = 60000.0
    for line in env.splitlines():
        if line.startswith("timeout E0/E1"):
            timeout_ms = float(line.split(":")[1].split()[0]) * 1000
    fig_runtime(agg, timeout_ms)
    fig_slots(agg)
    fig_nodes(agg)
    fig_gap(agg)
    fig_toy()
    fig_toronto(read("e2_toronto.csv"))
    fig_flowchart()
    if os.path.exists(os.path.join(RES, "e3_greedy_orders.csv")):
        fig_e3(read("e3_greedy_orders.csv"), read("e3_greedy_orders_ref.csv"))


if __name__ == "__main__":
    main()
