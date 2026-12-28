"""Plot the public study tables next to this script. No instance files required.

Run python study/plot_study.py OUTPUT_DIR from a checkout of main.
Use a new directory. Requires pandas, matplotlib and numpy.
Figures 2 and 3 use local schedule rows and the interactive report,
available separately with the manuscript. No optimization is run.
"""

import sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.colors import LinearSegmentedColormap

r = Path(__file__).resolve().parent
ink = "#173450"
sea = "#007A71"
red = "#BD492C"
grey = "#516B80"
gold = "#CA821C"
pale = "#E4EFF3"
blue = "#3561A1"
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#A8B7C3",
        "text.color": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "axes.labelcolor": ink,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "svg.hashsalt": "pairshop-v2",
    }
)


def finish(i, df):
    for ext in ["png", "svg", "pdf"]:
        plt.savefig(
            f / f"Fig{i}.{ext}",
            dpi=400,
            bbox_inches="tight",
            pad_inches=0.055,
            facecolor="white",
        )
    df.to_csv(f / f"Fig{i}.csv", index=False)
    plt.close()


def grid(ax):
    ax.grid(axis="x", color="#DFE6E9", lw=0.65)
    ax.set_axisbelow(True)


def architecture():
    fig, ax = plt.subplots(figsize=(8.6, 4.25))
    ax.set(xlim=(0, 12), ylim=(0, 6))
    ax.axis("off")
    rows = []

    def box(x, y, title, sub, c=ink):
        rows.append((x, y, title, sub))
        ax.add_patch(
            FancyBboxPatch(
                (x - 1.82, y - 0.72),
                3.64,
                1.44,
                boxstyle="round,pad=.008,rounding_size=.10",
                ec=c,
                lw=1.1,
                fc=c + "0B",
            )
        )
        ax.text(
            x,
            y + 0.34,
            title,
            color=c,
            fontsize=10.2,
            ha="center",
            va="center",
            weight="bold",
        )
        ax.text(
            x, y - 0.23, sub, fontsize=8.95, ha="center", va="center", linespacing=1.35
        )

    def link(x, y, a, b):
        ax.annotate(
            "",
            (a, b),
            (x, y),
            arrowprops=dict(arrowstyle="-|>", lw=1.3, color=grey, shrinkA=0, shrinkB=0),
        )

    box(
        2, 5.18, "Routing data", "Jobs, modes, durations\n.fjs or instance object", blue
    )
    box(
        6,
        5.18,
        "External schedules",
        "PyJobShop · JobShopLib\nUser algorithm or CSV",
        blue,
    )
    box(
        10,
        5.18,
        "Simulation settings",
        "Deadline · seed · variation\nMachine dependence",
        blue,
    )
    box(
        2,
        3,
        "Optional constructor",
        "List dispatch · screening\nSeparate selection draws",
        ink,
    )
    box(
        6,
        3,
        "Plan validator",
        "Eligibility · timing · capacity\nPrecedence and queue graph",
        ink,
    )
    box(
        10, 3, "Shared draws", "Machine and option shocks\nOne column per scenario", ink
    )
    for x in (2, 6, 10):
        link(x, 4.44, x, 3.75)
    link(3.84, 3, 4.16, 3)
    box(
        2, 0.82, "Local report", "Gantt views · filtered events\nCSV · HTML · JSON", sea
    )
    box(
        6,
        0.82,
        "Paired outcomes",
        "Both on time · both late\nRescues · new misses",
        sea,
    )
    box(
        10,
        0.82,
        "Fixed-queue replay",
        "Earliest feasible starts\nor booked start floors",
        sea,
    )
    link(10, 2.25, 10, 1.57)
    ax.plot([7.35, 7.35, 8.75], [2.27, 1.91, 1.91], color=grey, lw=1.3)
    link(8.75, 1.91, 8.75, 1.56)
    ax.text(
        6.98,
        1.91,
        "Two validated queues",
        ha="right",
        va="center",
        color=grey,
        fontsize=8.4,
    )
    link(8.16, 0.82, 7.84, 0.82)
    link(4.16, 0.82, 3.84, 0.82)
    finish(1, pd.DataFrame(rows, columns=["x", "y", "module", "detail"]))


def switch():
    d = pd.read_csv(r / "all_pairs.csv")
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.42), sharey=True)
    fig.subplots_adjust(wspace=0.13)
    for ax, k, h in zip(
        axs, ["early", "floor"], ["A    Early release", "B    Booked starts"]
    ):
        z = d[d.rule == k]
        ax.plot([0, 51], [0, 51], ls="--", lw=1, color=grey)
        ax.set(xlim=(-2, 52), ylim=(-2, 55), xlabel="Absolute net change (pp)")
        ax.set_title(h, loc="left", weight="bold", fontsize=10)
        for size, col, mask, lab in [
            (40, grey, ~z.distinct, "Same plan × 97"),
            (37, sea, z.distinct & (z.net >= 0), "Net gain or tie"),
            (37, red, z.net < 0, "Net loss"),
        ]:
            q = z[mask]
            ax.scatter(
                q.net.abs(),
                q.switch,
                s=size,
                c=col,
                edgecolors="white",
                lw=0.55,
                label=lab,
                zorder=3,
            )
        ax.grid(axis="y", color=pale)
        ax.set_axisbelow(True)
        if k == "early":
            for case, dx, dy in [("dev119", 5, -5), ("mk03", 4, -5)]:
                v = z[(z.case == case) & (z.rho == 0.5)].iloc[0]
                ax.annotate(
                    case,
                    (abs(v.net), v.switch),
                    (abs(v.net) + dx, v.switch + dy),
                    fontsize=8,
                    arrowprops=dict(arrowstyle="-", lw=0.7, color=grey),
                )
    axs[0].set_ylabel("Scenarios changing status (%)")
    axs[0].legend(frameon=False, loc="upper left", bbox_to_anchor=(0.06, -0.25), ncol=3)
    finish(4, d)


def packages():
    d = pd.read_csv(r / "common_summary.csv")
    fig, axs = plt.subplots(1, 2, figsize=(8.2, 3.2), sharey=True)
    fig.subplots_adjust(wspace=0.11, left=0.2)
    for ax, k, h in zip(
        axs, ["all", "public"], ["A    Complete cases  (31)", "B    Public subset  (7)"]
    ):
        ax.set_title(h, loc="left", weight="bold", fontsize=10)
        grid(ax)
        for y, arm in enumerate(["pair", "pj", "js_avail", "js"]):
            q = (
                d[(d.panel == k) & (d.arm == arm) & (d.rule == "early")]
                .set_index("calibration")
                .pct
            )
            ax.plot(
                [q.original, q.pooled], [y + 0.14, y - 0.14], color="#A1B1BA", lw=1.5
            )
            for key, col, offset, m, lab in [
                ("pooled", sea, -0.14, "o", "Pooled deadline"),
                ("original", blue, 0.14, "s", "Nominal-plan deadline"),
            ]:
                x = q[key]
                ax.scatter(
                    x,
                    y + offset,
                    c=col,
                    marker=m,
                    s=28,
                    label=lab if y == 0 else None,
                    zorder=3,
                )
                ax.text(
                    x + 3, y + offset, f"{x:.2f}", va="center", color=col, fontsize=8.3
                )
        ax.set(
            yticks=range(4),
            yticklabels=["PairShop", "PyJobShop", "MWR available", "MWR first"],
            ylim=(3.52, -0.55),
            xticks=range(0, 91, 20),
            xlim=(0, 99),
            xlabel="On-time batches (%)",
        )
    axs[0].legend(frameon=False, ncol=2, loc="upper left", bbox_to_anchor=(0, -0.22))
    finish(5, d[d.rule == "early"])


def cost():
    p = pd.read_csv(r / "precision_summary.csv").merge(
        pd.read_csv(r / "precision_intervals.csv")
    )
    a = pd.read_csv(r / "scale_summary.csv")
    fig, axs = plt.subplots(1, 3, figsize=(9.1, 3.38))
    fig.subplots_adjust(wspace=0.41)
    for k, lab, c in [("i", "Independent", blue), ("p", "Paired", sea)]:
        suf = lab.lower()
        axs[0].fill_between(p.n, p[suf + "_low"], p[suf + "_high"], color=c, alpha=0.14)
        axs[0].plot(p.n, p["rmse_" + k], "-o", c=c, ms=3.5, label=lab)
    for n, c, mark in zip(
        [50, 200, 300, 800], [blue, gold, sea, red], ["o", "s", "^", "D"]
    ):
        d = a[a.ops == n]
        for ax, v in zip(axs[1:], ["report_s", "peak_mib"]):
            ax.plot(d.n, d[v], c=c, marker=mark, ms=3.7, label=str(n))
    for i, (ax, lab) in enumerate(
        zip(axs, ["A    RMSE (pp)", "B    Report time (s)", "C    Peak RSS (MiB)"])
    ):
        ax.set_xscale("log", base=2)
        ax.set_title(lab, loc="left", weight="bold", fontsize=10)
        vals = [128, 512, 2048, 4096] if not i else [256, 1024, 4096, 16384]
        ax.set(xticks=vals, xticklabels=list(map(str, vals)), xlabel="Scenarios")
        ax.tick_params(axis="x", labelsize=8, rotation=30)
        ax.grid(axis="y", color=pale)
        ax.set_axisbelow(True)
    axs[1].set_yscale("log")
    axs[1].set_yticks([0.03, 0.1, 0.3, 1, 3], ["0.03", "0.1", "0.3", "1", "3"])
    axs[0].legend(frameon=False, fontsize=8.5)
    axs[1].legend(
        frameon=False,
        loc="upper left",
        bbox_to_anchor=(-0.12, -0.32),
        title="Operations",
        ncol=4,
    )
    finish(6, pd.concat([p.assign(panel="A"), a.assign(panel="BC")], ignore_index=True))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass a new output directory")
    f = Path(sys.argv[1])
    f.mkdir(parents=True, exist_ok=False)
    architecture()
    switch()
    packages()
    cost()
