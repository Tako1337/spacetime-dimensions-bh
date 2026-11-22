"""LaTeX tables and macros for the paper (Task 4).

Reads the Task 2/3 artefacts (raw log, processed CSVs, run metadata, guardrail
summary) and writes three files into ``paper/tables/``:

    macros.tex       \\newcommand values quoted in the text (counts, ratios, hardware)
    tab_physics.tex  scientific result per dimension (deterministic)
    tab_latency.tex  latency at the reference workload (machine dependent)

Every number in the paper's Results and Discussion comes from here, so after
a new run on another machine the paper is refreshed with one command:

    python -m src.paper_tables
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from src import process_data as pdt

_TEX_SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def tex_escape(text):
    """Escape characters that LaTeX treats specially."""
    return "".join(_TEX_SPECIAL.get(ch, ch) for ch in str(text))


def sci(x):
    """Format a float as LaTeX scientific notation, e.g. $4.3\\times10^{-14}$."""
    if x == 0:
        return "$0$"
    exp = int(math.floor(math.log10(abs(x))))
    mant = x / 10 ** exp
    return rf"${mant:.1f}\times10^{{{exp}}}$"


def define(name, value):
    return rf"\newcommand{{\{name}}}{{{value}}}"


def warmup_ratios(warm, bench):
    """First warm-up run of each cell divided by the benchmark median of the cell."""
    med = bench[bench["ok"]].groupby(pdt.KEYS)["latency_ms"].median()
    first = warm[warm["rep"] == warm["rep"].min()].groupby(pdt.KEYS)["latency_ms"].first()
    ratio = (first / med).dropna()
    return float(ratio.median()), float(ratio.max())


def loglog_slope(summary, D):
    """Least-squares slope of log10(median latency) against log10(N) for one D."""
    g = summary[summary["D"] == D].sort_values("n_grid")
    return float(np.polyfit(np.log10(g["n_grid"]), np.log10(g["p50_ms"]), 1)[0])


def physics_table(phys):
    rows = []
    for _, r in phys.iterrows():
        orbit = "yes" if bool(r["has_stable_circular_orbit"]) else "no"
        rows.append(rf"{int(r['D'])} & {int(r['B_horizon_at_chi_cap'])} & "
                    rf"{r['chi_max_on_grid']:.1f} & {r['r_ph_over_r_h']:.3f} & "
                    rf"{orbit} & {r['temperature_M1']:.4f} \\")
    head = (r"\begin{table}[t]" "\n"
            r"\caption{Result per dimension $D$ ($M=1$). $B(D)$ is the primary "
            r"metric, $\chi_{\max}$ the largest admissible spin on the grid "
            r"(step $0.1$), $T_H$ the Tangherlini Hawking temperature.}" "\n"
            r"\label{tab:physics}" "\n"
            r"\centering\footnotesize" "\n"
            r"\begin{tabular}{@{}rccccc@{}}" "\n"
            r"\toprule" "\n"
            r"$D$ & $B(D)$ & $\chi_{\max}$ & $r_{\mathrm{ph}}/r_h$ & "
            r"stable orbit & $T_H$ \\" "\n"
            r"\midrule")
    return head + "\n" + \
        "\n".join(rows) + "\n" + r"\bottomrule" "\n" r"\end{tabular}" "\n" r"\end{table}" "\n"


def latency_table(summary, n_ref, n_runs):
    sub = summary[summary["n_grid"] == n_ref].sort_values("D")
    base = float(sub[sub["D"] == 4]["p50_ms"].iloc[0])
    n_math = f"{n_ref:,}".replace(",", "{,}")
    rows = []
    for _, r in sub.iterrows():
        D = int(r["D"])
        dl = f"{D}*" if D == 4 else f"{D}"
        rows.append(rf"{dl} & {r['p50_ms']:.3f} "
                    rf"({r['p50_ci_low_ms']:.3f}--{r['p50_ci_high_ms']:.3f}) & "
                    rf"{r['p99_ms']:.3f} & {r['p50_ms'] / base:.2f} \\")
    head = (r"\begin{table}[t]" "\n"
            rf"\caption{{Orbit-scan latency at $N={n_math}$ ({n_runs} timed runs per row). "
            r"Median with 95\,\% bootstrap CI and $p_{99}$ in ms; ratio to the "
            r"baseline (*, $D=4$).}" "\n"
            r"\label{tab:latency}" "\n"
            r"\centering\footnotesize" "\n"
            r"\begin{tabular}{@{}rccr@{}}" "\n"
            r"\toprule" "\n"
            r"$D$ & Median (95\,\% CI) & $p_{99}$ & Ratio \\" "\n"
            r"\midrule")
    return head + "\n" + "\n".join(rows) + "\n" + r"\bottomrule" "\n" \
        r"\end{tabular}" "\n" r"\end{table}" "\n"


def build(cfg, summary_json, out_dir):
    a = cfg["analysis"]
    col = cfg["collect"]
    n_ref = a["box_n_grid"]
    raw = pdt.load_raw(a["raw"])
    warm, bench = pdt.split_phases(raw)
    bench = pdt.flag_outliers(bench, a["iqr_factor"])
    summary = pd.read_csv(a["processed"])
    phys = pd.read_csv(a["physics_summary"])
    meta = json.loads(Path(col["metadata"]).read_text(encoding="utf-8"))
    gr_json = json.loads(Path(summary_json).read_text(encoding="utf-8"))
    gr, thr = gr_json["guardrails"], cfg["guardrails"]

    warm_med, warm_max = warmup_ratios(warm, bench)
    sub = summary[summary["n_grid"] == n_ref].set_index("D")
    ratio = (sub["p50_ms"] / sub.loc[4, "p50_ms"]).drop(index=4)
    all_slower = bool((ratio > 1.0).all())
    tail = (summary["p99_ms"] / summary["p50_ms"])
    ram = meta.get("ram_gb")
    slower = ("Every dimension above the baseline is slower than $D=4$ at this workload"
              if all_slower else
              "The dimensions above the baseline are not uniformly slower than $D=4$ "
              "at this workload")

    macros = [
        define("NRecords", f"{int(meta['n_records']):,}".replace(",", r"\,")),
        define("NCells", int(meta["n_cells"])),
        define("NWarmupRuns", len(warm)),
        define("NBenchRuns", len(bench)),
        define("NWarmup", int(col["n_warmup"])),
        define("NRepeats", int(col["n_repeats"])),
        define("NRef", f"{n_ref:,}".replace(",", r"\,")),
        define("MaxErrPct", f"{100 * summary['error_rate'].max():.1f}"),
        define("WarmRatioMed", f"{warm_med:.2f}"),
        define("WarmRatioMax", f"{warm_max:.1f}"),
        define("OutlierPct", f"{100 * bench['is_outlier'].mean():.1f}"),
        define("SlopeBase", f"{loglog_slope(summary, 4):.2f}"),
        define("RatioMin", f"{ratio.min():.2f}"),
        define("RatioMax", f"{ratio.max():.2f}"),
        define("SlowerClaim", slower),
        define("TailMedian", f"{tail.median():.2f}"),
        define("TailMax", f"{tail.max():.1f}"),
        define("NBoot", int(a["n_bootstrap"])),
        define("BootSeed", int(a["seed"])),
        define("HwCpu", tex_escape(meta.get("cpu_model", "unknown"))),
        define("HwCores", tex_escape(meta.get("cpu_count", "?"))),
        define("HwPlatform", tex_escape(meta.get("platform", "unknown"))),
        define("HwPython", tex_escape(meta.get("python", "?"))),
        define("HwRam", "not recorded" if ram in (None, "") else f"{ram} GB"),
        define("InDocker", "inside" if meta.get("in_docker") else "outside"),
        define("GitCommit", tex_escape(str(meta.get("git_commit", ""))[:7] or "n/a")),
        define("NCellsFull", int(gr_json["n_cells"])),
        define("GrResidual", sci(gr["max_root_residual"])),
        define("GrResidualLimit", sci(thr["max_residual"])),
        define("GrSmarr", sci(gr["max_smarr_rel_err"])),
        define("GrSmarrLimit", sci(thr["max_smarr_err"])),
        define("GrLatency", f"{gr['max_latency_ms']:.2f}"),
        define("GrLatencyLimit", f"{thr['max_latency_ms']:.0f}"),
        define("GrBaseline", "reproduced" if gr["baseline_D4_reproduced"] else "NOT reproduced"),
    ]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "macros.tex").write_text("\n".join(macros) + "\n", encoding="utf-8")
    (out / "tab_physics.tex").write_text(physics_table(phys), encoding="utf-8")
    (out / "tab_latency.tex").write_text(
        latency_table(summary, n_ref, int(col["n_repeats"])), encoding="utf-8")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/config.yaml")
    ap.add_argument("--summary", default="paper/data/summary_full.json",
                    help="guardrail summary written by `python -m src.benchmark --full`")
    ap.add_argument("--out", default="paper/tables")
    args = ap.parse_args(argv)
    out = build(pdt.load_config(args.config), args.summary, args.out)
    print(f"wrote {out}/macros.tex, tab_physics.tex, tab_latency.tex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
