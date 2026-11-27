"""Figures for the report (Okabe-Ito colour-blind-safe palette, IEEE column sizes)."""
from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .config import SCENARIOS
from .engine import simulate

COL = {"S0": "#555555", "S1": "#E69F00", "S2": "#56B4E9", "S3": "#009E73", "S4": "#CC79A7"}
SHORT = {"S0": "S0 Baseline", "S1": "S1 On-demand", "S2": "S2 Dyn. alloc.",
         "S3": "S3 Combined", "S4": "S4 Comb.+cap"}
W1, W2 = 3.45, 7.1          # IEEE single / double column width (inches)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5,
    "figure.dpi": 150, "savefig.dpi": 300, "savefig.bbox": "tight", "pdf.fonttype": 42,
})


def _save(fig, outdir, name):
    fig.savefig(os.path.join(outdir, name + ".pdf"))
    fig.savefig(os.path.join(outdir, name + ".png"))
    plt.close(fig)


def fig_scenarios(summ, outdir):
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.5), sharey=True)
    for ax, (per, title) in zip(axes, (("afternoon", "(a) Afternoon peak, 14:00-15:30"),
                                        ("morning", "(b) Morning peak, 08:00-09:00"))):
        d = summ[summ.period == per].set_index("scenario")
        x = np.arange(len(d))
        w = 0.38
        ax.bar(x - w / 2, d["mean_wait"], w, yerr=d["mean_wait_ci"], capsize=2,
               color=[COL[k] for k in d.index], edgecolor="black", linewidth=0.4, label="Mean wait")
        ax.bar(x + w / 2, d["p90_wait"], w, yerr=d["p90_wait_ci"], capsize=2,
               color=[COL[k] for k in d.index], edgecolor="black", linewidth=0.4, alpha=0.45,
               hatch="///", label="90th percentile")
        ax.set_xticks(x)
        ax.set_xticklabels([SHORT[k].replace(" ", "\n", 1) for k in d.index])
        ax.set_title(title)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Student waiting time (min)")
    h, l = axes[0].get_legend_handles_labels()
    from matplotlib.patches import Patch
    axes[1].legend([Patch(fc="#999", ec="k", lw=.4), Patch(fc="#999", ec="k", lw=.4, alpha=.45, hatch="///")],
                   ["Mean", "90th percentile"], loc="upper left", frameon=False, ncol=2)
    axes[0].set_ylim(0, 50)
    fig.tight_layout()
    _save(fig, outdir, "fig_scenarios")


def fig_wait_cdf(waits, outdir):
    fig, ax = plt.subplots(figsize=(W1, 2.5))
    for k in ("S0", "S1", "S2", "S3", "S4"):
        w = np.sort(waits[k])
        ax.plot(w, np.arange(1, len(w) + 1) / len(w), color=COL[k], lw=1.3, label=SHORT[k])
    ax.axvline(15, color="k", ls=":", lw=0.8)
    ax.text(15.6, 0.04, "15 min", fontsize=6.5)
    ax.set_xlabel("Waiting time (min)")
    ax.set_ylabel("Cumulative fraction of students")
    ax.set_xlim(0, 70)
    ax.set_ylim(0, 1.01)
    ax.legend(loc="lower right", frameon=False)
    fig.tight_layout()
    _save(fig, outdir, "fig_wait_cdf")


def fig_queue_trace(kept, outdir):
    fig, ax = plt.subplots(figsize=(W1, 2.5))
    for k in ("S0", "S3", "S4"):
        grid, q0, q1 = kept[k]["queue_trace"]
        ax.plot(grid, q0 + q1, color=COL[k], lw=1.3, label=SHORT[k])
    ax.set_xlabel("Minutes after 14:00")
    ax.set_ylabel("Students waiting (both terminals)")
    ax.set_xlim(0, 90)
    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    _save(fig, outdir, "fig_queue_trace")


def fig_tradeoff(summ, outdir):
    fig, ax = plt.subplots(figsize=(W1, 2.6))
    mk = {"afternoon": "o", "morning": "s"}
    for per in ("afternoon", "morning"):
        d = summ[summ.period == per]
        for _, r in d.iterrows():
            ax.scatter(100 * r["overcap_share"], r["mean_wait"], s=34, marker=mk[per],
                       color=COL[r["scenario"]], edgecolor="black", linewidth=0.5, zorder=3)
            if per == "afternoon":
                ax.annotate(r["scenario"], (100 * r["overcap_share"], r["mean_wait"]),
                            textcoords="offset points", xytext=(4, 3), fontsize=7)
    ax.scatter([], [], marker="o", color="w", edgecolor="k", label="Afternoon")
    ax.scatter([], [], marker="s", color="w", edgecolor="k", label="Morning")
    ax.set_xlabel("Trips above nominal capacity (%)")
    ax.set_ylabel("Mean waiting time (min)")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    _save(fig, outdir, "fig_tradeoff")


def _band(ax, x, y, ci, color, label, marker="o"):
    y, ci = np.asarray(y), np.asarray(ci)
    ax.plot(x, y, color=color, marker=marker, ms=3, lw=1.3, label=label)
    ax.fill_between(x, y - ci, y + ci, color=color, alpha=0.18, lw=0)


def fig_fleet(fleet, outdir):
    fig, ax = plt.subplots(figsize=(W1, 2.5))
    for k in ("S0", "S3"):
        d = fleet[fleet.scenario == k]
        _band(ax, d["fleet"], d["mean_wait"], d["ci"], COL[k], SHORT[k])
    ax.set_xlabel("Number of buses in service")
    ax.set_ylabel("Mean waiting time (min)")
    ax.legend(frameon=False)
    fig.tight_layout()
    _save(fig, outdir, "fig_fleet")


def fig_demand(demand, outdir):
    fig, ax = plt.subplots(figsize=(W1, 2.5))
    for k in ("S0", "S3"):
        d = demand[demand.scenario == k]
        _band(ax, 100 * d["demand_scale"], d["mean_wait"], d["ci"], COL[k], SHORT[k])
    ax.set_xlabel("Demand level (% of assumed baseline)")
    ax.set_ylabel("Mean waiting time (min)")
    ax.legend(frameon=False)
    fig.tight_layout()
    _save(fig, outdir, "fig_demand")


def fig_load_hist(_kept, outdir, period, system, seeds):
    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.1), sharey=True)
    for ax, k in zip(axes, ("S0", "S3", "S4")):
        loads = []
        for s in seeds:
            r = simulate(period, system, SCENARIOS[k], s, keep=True)
            loads += [tr[2] for tr in r["trips_log"] if tr[0] <= period.window]
        ax.hist(loads, bins=np.arange(0, 70, 5), color=COL[k], edgecolor="black", linewidth=0.4,
                weights=np.ones(len(loads)) / len(loads) * 100)
        ax.axvline(system.nominal_capacity, color="k", ls="--", lw=0.9)
        ax.set_title(SHORT[k])
        ax.set_xlabel("Students per departing bus")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Share of trips (%)")
    fig.tight_layout()
    _save(fig, outdir, "fig_load_hist")


def fig_tuning(grid, outdir):
    piv = grid.pivot(index="threshold", columns="max_hold", values="mean_wait")
    fig, ax = plt.subplots(figsize=(W1, 2.4))
    im = ax.imshow(piv.values, cmap="viridis_r", aspect="auto", origin="lower")
    ax.set_xticks(range(len(piv.columns)))
    ax.set_xticklabels(piv.columns)
    ax.set_yticks(range(len(piv.index)))
    ax.set_yticklabels(piv.index)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            v = piv.values[i, j]
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=6.5,
                    color="white" if v < piv.values.mean() else "black")
    ax.set_xlabel("Maximum hold time (min)")
    ax.set_ylabel("Dispatch threshold (students)")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.05, pad=0.03)
    cb.set_label("Mean wait (min)", fontsize=7)
    fig.tight_layout()
    _save(fig, outdir, "fig_tuning")


def fig_headway(headway, summ, outdir):
    fig, ax = plt.subplots(figsize=(W1, 2.5))
    for per, ls in (("afternoon", "-"), ("morning", "--")):
        d = headway[headway.period == per]
        ax.errorbar(d["headway"], d["mean_wait"], yerr=d["ci"], color=COL["S0"], ls=ls,
                    marker="o", ms=3, lw=1.2, capsize=2, label=f"S0 static ({per})")
        s3 = summ[(summ.period == per) & (summ.scenario == "S3")]["mean_wait"].iloc[0]
        ax.axhline(s3, color=COL["S3"], ls=ls, lw=1.2, label=f"S3 combined ({per})")
    ax.set_xlabel("Static headway per terminal (min)")
    ax.set_ylabel("Mean waiting time (min)")
    ax.legend(frameon=False, fontsize=6.3)
    fig.tight_layout()
    _save(fig, outdir, "fig_headway")
