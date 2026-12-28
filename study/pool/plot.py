"""Create main graphics from the public count files."""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.ticker import ScalarFormatter
from matplotlib.patches import Rectangle

base = Path(__file__).resolve().parent
ink = "#18364f"
sea = "#00786f"
red = "#ba4d27"
blue = "#365da3"
grey = "#526d80"
gold = "#d69827"
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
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
        "svg.hashsalt": "pairshop-v6",
    }
)


def finish(fig, folder, i, data):
    for ext in ["png", "svg", "pdf"]:
        fig.savefig(
            folder / f"Fig{i}.{ext}",
            dpi=350,
            bbox_inches="tight",
            pad_inches=0.07,
            facecolor="white",
        )
    data.to_csv(folder / f"Fig{i}.csv", index=False)
    plt.close(fig)


def header(ax, s):
    ax.set_title(s, fontsize=10.8, weight="bold", loc="left", pad=9)
    ax.grid(axis="y", color="#dce5ec", lw=0.7)
    ax.set_axisbelow(True)


def pool(folder):
    p = pd.read_csv(base / "pool.csv.gz")
    p = p[(p.rho == 0.5) & (p.rule == "early") & (p["mode"] == "option")].copy()
    p["gap"] = 100 * abs(p.rescued - p.new_misses) / p.n
    p["changed"] = 100 * (p.rescued + p.new_misses) / p.n
    z = pd.read_csv(base / "instances.csv")
    fig, axs = plt.subplots(
        2, 2, figsize=(9.5, 6.15), gridspec_kw={"height_ratios": [1, 0.8]}
    )
    fig.subplots_adjust(hspace=0.70, wspace=0.25)
    cm = LinearSegmentedColormap.from_list(
        "bins", ["#b5dce2", "#3b9e9c", "#174f7e", "#132043"]
    )
    norm = mpl.colors.LogNorm(vmin=1, vmax=100000)
    for ax, size, title in zip(
        axs[0], [36, 128], ["A   Archived pools", "B   800-operation stress test"]
    ):
        a = p[p.raw == size]
        header(ax, title + "   ·   " + f"{len(a):,} pairs")
        h, x, y = np.histogram2d(a.gap, a.changed, bins=np.arange(102))
        mesh = ax.pcolormesh(
            x, y, np.ma.masked_equal(h.T, 0), cmap=cm, norm=norm, rasterized=True
        )
        ax.plot([0, 100], [0, 100], ls="--", lw=0.8, color=grey)
        ax.set(
            xlim=(-2, 102),
            ylim=(-2, 102),
            xlabel="Absolute on-time gap (pp)",
            ylabel="Changed (%)",
        )
        near = a[a.gap < 1]
        ax.text(
            0.97,
            0.37,
            "Near ties with >10% changed",
            ha="right",
            color=grey,
            fontsize=8.6,
            transform=ax.transAxes,
        )
        ax.text(
            0.97,
            0.22,
            f"{sum(near.changed > 10):,} / {len(near):,}",
            ha="right",
            color=red,
            weight="bold",
            fontsize=12,
            transform=ax.transAxes,
        )
        ax.plot([0, 0], [10, 100], lw=1.4, color=red, alpha=0.83)
    side = fig.add_axes([0.924, 0.516, 0.011, 0.356])
    fig.colorbar(mesh, cax=side, ticks=[1, 10, 100, 1000, 10000, 100000]).set_label(
        "Pairs per bin"
    )
    for ax, rule, title in zip(
        axs[1], ["early", "floor"], ["C   Early release", "D   Booked starts"]
    ):
        header(ax, title + "   ·   60 instances")
        a = z[(z.raw == 36) & (z.rule == rule)]
        for j, rho in enumerate([0, 0.5]):
            w = a[a.rho == rho].sort_values("case")
            q = w[w["mode"] == "option"]
            for k, (vals, c, m) in enumerate(
                [
                    (q.switch, blue, "o"),
                    (w[w["mode"] == "operation"].switch, sea, "s"),
                    (q.shuffled, red, "^"),
                ]
            ):
                pos = j * 4 + k
                ax.scatter(
                    pos + np.linspace(-0.23, 0.23, len(vals)),
                    np.sort(vals),
                    s=6,
                    color=c,
                    alpha=0.45,
                    linewidths=0,
                )
                ax.scatter(
                    pos,
                    vals.mean(),
                    s=47,
                    color=c,
                    marker=m,
                    edgecolors="white",
                    lw=0.85,
                    zorder=5,
                )
                ax.text(
                    pos,
                    54,
                    f"{vals.mean():.2f}",
                    ha="center",
                    fontsize=8.7,
                    weight="bold",
                    color=c,
                )
        ax.set(
            xlim=(-0.65, 6.65),
            ylim=(0, 61),
            xticks=[1, 5],
            xticklabels=["ρ = 0", "ρ = 0.5"],
            ylabel="Changed (%)",
        )
    fig.legend(
        [
            Line2D([], [], color=c, marker=m, ls="")
            for c, m in [(blue, "o"), (sea, "s"), (red, "^")]
        ],
        ["Option shocks", "Operation shocks", "Random alignment (expected)"],
        frameon=False,
        ncol=3,
        bbox_to_anchor=(0.52, -0.037),
        loc="lower center",
    )
    finish(
        fig,
        folder,
        4,
        pd.concat(
            [
                p[["case", "raw", "i", "j", "gap", "changed"]].assign(panel="AB"),
                z[z.raw == 36].assign(panel="CD"),
            ],
            ignore_index=True,
        ),
    )


def costs(folder):
    r = base.parent
    p = pd.read_csv(r / "precision_summary.csv").merge(
        pd.read_csv(r / "precision_intervals.csv")
    )
    a = pd.read_csv(r / "scale_summary.csv")
    t = pd.read_csv(base / "timings.csv")
    fig, axs = plt.subplots(2, 2, figsize=(9.4, 6.0))
    fig.subplots_adjust(hspace=0.65, wspace=0.29)
    ax = axs[0, 0]
    header(ax, "A   Estimation error   ·   12 cases")
    for k, lab, c, m in [("i", "Independent", blue, "s"), ("p", "Paired", sea, "o")]:
        suf = lab.lower()
        ax.fill_between(p.n, p[suf + "_low"], p[suf + "_high"], color=c, alpha=0.17)
        ax.plot(p.n, p["rmse_" + k], marker=m, c=c, ms=4, label=lab)
    ax.set_ylabel("RMSE (pp)")
    ax.legend(frameon=False, fontsize=8.4)
    ax = axs[0, 1]
    header(ax, "B   Two-plan report   ·   wall time")
    for n, c, m in zip(
        [50, 200, 300, 800], [blue, gold, sea, red], ["o", "s", "^", "D"]
    ):
        d = a[a.ops == n]
        ax.plot(d.n, d.report_s, color=c, marker=m, ms=4, label=f"{n} ops")
    ax.set_yscale("log")
    ax.set_yticks([0.03, 0.1, 0.3, 1, 3], ["0.03", "0.1", "0.3", "1", "3"])
    ax.set_ylabel("Seconds")
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper left", columnspacing=0.7)
    for ax, vals in zip(axs[0], [p.n, sorted(a.n.unique())]):
        ax.set_xscale("log", base=2)
        ax.set(xticks=vals, xticklabels=list(map(str, vals)), xlabel="Scenarios")
        ax.tick_params(axis="x", labelsize=8)
    ax = axs[1, 0]
    header(ax, "C   66 pairs   ·   2,048 scenarios")
    for j, (k, c, l, h) in enumerate(
        [
            ("naive", blue, "Per pair", "///"),
            ("draws", gold, "Reuse draws", "..."),
            ("cached", sea, "Reuse both", ""),
        ]
    ):
        d = t[t.n == 2048].groupby("ops")[k]
        pos = np.arange(4) + 0.24 * (j - 1)
        ax.bar(
            pos,
            d.median(),
            width=0.235,
            color=c,
            hatch=h,
            edgecolor="white",
            lw=0.45,
            label=l,
        )
        ax.vlines(pos, d.quantile(0.25), d.quantile(0.75), lw=1.5, color=ink, zorder=4)
    ax.set_yscale("log")
    ax.set_yticks([0.1, 0.3, 1, 3, 10, 30], ["0.1", "0.3", "1", "3", "10", "30"])
    ax.set(
        xticks=range(4),
        xticklabels=[50, 200, 300, 800],
        ylim=(0.08, 140),
        ylabel="Seconds",
        xlabel="Operations",
    )
    ax.legend(
        frameon=False,
        fontsize=8.2,
        ncol=3,
        columnspacing=0.7,
        handlelength=1.3,
        loc="upper left",
    )
    ax = axs[1, 1]
    header(ax, "D   Speedup over pairwise replay")
    for n, j, c, label in [
        (512, -0.18, blue, "512 draws"),
        (2048, 0.18, sea, "2,048 draws"),
    ]:
        for i, ops in enumerate([50, 200, 300, 800]):
            v = t[(t.ops == ops) & (t.n == n)].total
            ax.scatter(
                i + j + np.linspace(-0.086, 0.086, len(v)),
                v,
                color=c,
                s=12,
                alpha=0.48,
                linewidths=0,
            )
            ax.plot(
                [i + j - 0.12, i + j + 0.12],
                [v.median()] * 2,
                color=c,
                lw=2.5,
                label=label if i == 0 else None,
            )
    ax.set(
        xticks=range(4),
        xticklabels=[50, 200, 300, 800],
        xlabel="Operations",
        ylabel="Time ratio (×)",
        ylim=(0, t.total.max() * 1.12),
    )
    ax.legend(loc="lower left", frameon=False, ncol=2, fontsize=8.3)
    finish(
        fig,
        folder,
        6,
        pd.concat(
            [p.assign(panel="A"), a.assign(panel="B"), t.assign(panel="CD")],
            ignore_index=True,
        ),
    )


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(exist_ok=False, parents=True)
    pool(dest)
    costs(dest)
