"""Single-column figure for the IEEE paper (Task 4).

The Task 3 figures are sized for a notebook; in a 3.5-inch IEEE column their
text would be unreadable. This module redraws the key result (median latency
against workload, per spacetime dimension, with 95% bootstrap bands) at the
real column width with 7-8 pt text. Same data, same colour-blind-safe palette,
markers and line styles as src/visualize.py.

    python -m src.paper_figures        # writes paper/figures/fig_latency.pdf
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src import process_data
from src.visualize import LINESTYLES, MARKERS

COLUMN_WIDTH_IN = 3.45      # IEEE column is 3.5 in wide
HEIGHT_IN = 2.15


def plot_column_figure(summary, dims, baseline_dim=4):
    sns.set_theme(style="whitegrid", palette="colorblind")
    plt.rcParams.update({
        "pdf.fonttype": 42, "font.size": 7.5, "axes.labelsize": 7.5,
        "legend.fontsize": 6.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "axes.titlesize": 7.5, "grid.linewidth": 0.4,
    })
    pal = sns.color_palette("colorblind", len(dims))
    fig, ax = plt.subplots(figsize=(COLUMN_WIDTH_IN, HEIGHT_IN))
    for i, D in enumerate(dims):
        g = summary[summary["D"] == D].sort_values("n_grid")
        label = f"$D={D}$" + (" (baseline)" if D == baseline_dim else "")
        ax.plot(g["n_grid"], g["p50_ms"], color=pal[i], marker=MARKERS[i],
                linestyle=LINESTYLES[i], linewidth=1.2, markersize=3.5, label=label)
        ax.fill_between(g["n_grid"], g["p50_ci_low_ms"], g["p50_ci_high_ms"],
                        color=pal[i], alpha=0.25, linewidth=0)
    ax.set(xscale="log", yscale="log",
           xlabel="Workload $N$ (radial grid points)",
           ylabel="Median latency (ms)")
    ax.legend(loc="upper left", ncol=1, frameon=True, framealpha=0.9,
              borderpad=0.3, labelspacing=0.25, handlelength=2.2)
    fig.tight_layout(pad=0.3)
    return fig


def plot_horizon_figure(dims, chi_cap=4.0, n=161):
    """Horizon radius r_h / r_h(chi=0) against spin chi, one line per D."""
    import numpy as np
    from src import physics
    sns.set_theme(style="whitegrid", palette="colorblind")
    plt.rcParams.update({
        "pdf.fonttype": 42, "font.size": 7.5, "axes.labelsize": 7.5,
        "legend.fontsize": 6.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "grid.linewidth": 0.4,
    })
    pal = sns.color_palette("colorblind", len(dims))
    fig, ax = plt.subplots(figsize=(COLUMN_WIDTH_IN, 2.0))
    for i, D in enumerate(dims):
        r0 = physics.myers_perry(D, 0.0)["r_h"]
        xs, ys = [], []
        for chi in np.linspace(0.0, chi_cap, n):
            res = physics.myers_perry(D, float(chi))
            if res["horizon_exists"]:
                xs.append(chi)
                ys.append(res["r_h"] / r0)
        ax.plot(xs, ys, color=pal[i], linestyle=LINESTYLES[i], linewidth=1.2,
                label=f"$D={D}$")
    ax.set(xlabel=r"Dimensionless spin $\chi$", ylabel=r"$r_h / r_h(\chi=0)$",
           xlim=(0, chi_cap), ylim=(0, 1.05))
    ax.legend(loc="lower left", ncol=2, frameon=True, framealpha=0.9,
              borderpad=0.3, labelspacing=0.25, handlelength=2.2)
    fig.tight_layout(pad=0.3)
    return fig


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/config.yaml")
    ap.add_argument("--out", default="paper/figures/fig_latency.pdf")
    args = ap.parse_args(argv)
    cfg = process_data.load_config(args.config)
    a = cfg["analysis"]
    summary = pd.read_csv(a["processed"])
    fig = plot_column_figure(summary, a["fig_dimensions"])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    print(out)
    fig2 = plot_horizon_figure([4, 5, 6, 8, 11])
    out2 = out.with_name("fig_horizon.pdf")
    fig2.savefig(out2, bbox_inches="tight")
    print(out2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
