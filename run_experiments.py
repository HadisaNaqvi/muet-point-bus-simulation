"""
Run every experiment reported in the paper and write CSVs + figures.

    python run_experiments.py            # full run  (200 replications, ~1 min)
    python run_experiments.py --quick    # smoke test (20 replications)

Outputs: results/*.csv and results/figures/*.pdf|png
"""
import argparse
import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from muet_sim.config import AFTERNOON, MORNING, SCENARIOS, DEFAULT_SYSTEM
from muet_sim.engine import simulate
from muet_sim.stats import run_replications, summarise, paired_vs_baseline, mean_ci
import muet_sim.plots as plots

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(os.path.join(OUT, "figures"), exist_ok=True)

PERIODS = {"afternoon": AFTERNOON, "morning": MORNING}


def main(n_rep: int, n_sens: int):
    seeds = list(range(1000, 1000 + n_rep))          # evaluation seeds
    tune_seeds = list(range(0, n_sens))              # separate seeds for tuning sweeps
    sens_seeds = list(range(2000, 2000 + n_sens))    # sensitivity seeds
    sysc = DEFAULT_SYSTEM

    # ---------------- 1. headline scenario comparison ----------------
    all_reps, all_sum, all_paired = [], [], []
    keep_cache = {}
    for pname, per in PERIODS.items():
        reps = pd.concat([run_replications(per, sysc, sc, seeds) for sc in SCENARIOS.values()])
        reps.insert(0, "period", pname)
        all_reps.append(reps)
        s = summarise(reps)
        s.insert(0, "period", pname)
        all_sum.append(s)
        for m in ("mean_wait", "p90_wait", "overcap_share", "avg_queue"):
            p = paired_vs_baseline(reps, m)
            p.insert(0, "period", pname)
            all_paired.append(p)
        # keep full traces for one representative seed + pooled waits for CDFs
        keep_cache[pname] = {
            k: simulate(per, sysc, sc, seeds[0], keep=True) for k, sc in SCENARIOS.items()}
        keep_cache[pname + "_waits"] = {
            k: np.concatenate([simulate(per, sysc, sc, s_, keep=True)["waits"] for s_ in seeds[:100]])
            for k, sc in SCENARIOS.items()}
    reps = pd.concat(all_reps)
    summ = pd.concat(all_sum)
    paired = pd.concat(all_paired)
    reps.to_csv(os.path.join(OUT, "replications.csv"), index=False)
    summ.to_csv(os.path.join(OUT, "summary.csv"), index=False)
    paired.to_csv(os.path.join(OUT, "paired_vs_baseline.csv"), index=False)

    # ---------------- 2. sensitivity: fleet size ----------------
    rows = []
    for n in range(10, 19):
        for k in ("S0", "S3"):
            df = run_replications(AFTERNOON, sysc, SCENARIOS[k], sens_seeds, n_buses=n)
            mu, h = mean_ci(df["mean_wait"])
            p90, h90 = mean_ci(df["p90_wait"])
            ov, _ = mean_ci(df["overcap_share"])
            rows.append({"fleet": n, "scenario": k, "mean_wait": mu, "ci": h, "p90_wait": p90, "p90_ci": h90, "overcap_share": ov})
    fleet = pd.DataFrame(rows)
    fleet.to_csv(os.path.join(OUT, "sensitivity_fleet.csv"), index=False)

    # ---------------- 3. sensitivity: demand level ----------------
    rows = []
    for sc_ in (0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4):
        for k in ("S0", "S3"):
            df = run_replications(AFTERNOON, sysc, SCENARIOS[k], sens_seeds, demand_scale=sc_)
            mu, h = mean_ci(df["mean_wait"])
            p90, _ = mean_ci(df["p90_wait"])
            rows.append({"demand_scale": sc_, "scenario": k, "mean_wait": mu, "ci": h, "p90_wait": p90})
    demand = pd.DataFrame(rows)
    demand.to_csv(os.path.join(OUT, "sensitivity_demand.csv"), index=False)

    # ---------------- 4. sensitivity: static headway (baseline tuning) ----------------
    rows = []
    for pname, per in PERIODS.items():
        for H in (4, 6, 8, 10, 12, 15):
            df = run_replications(per, replace(sysc, headway=float(H)), SCENARIOS["S0"], sens_seeds)
            mu, h = mean_ci(df["mean_wait"])
            ov, _ = mean_ci(df["overcap_share"])
            rows.append({"period": pname, "headway": H, "mean_wait": mu, "ci": h, "overcap_share": ov})
    headway = pd.DataFrame(rows)
    headway.to_csv(os.path.join(OUT, "sensitivity_headway.csv"), index=False)

    # ---------------- 5. tuning grid for on-demand rule (tuning seeds) ----------------
    rows = []
    for thr in (30, 40, 50, 60, 65):
        for hold in (2, 4, 6, 8, 10, 12):
            df = run_replications(AFTERNOON, replace(sysc, threshold=thr, max_hold=float(hold)),
                                  SCENARIOS["S3"], tune_seeds)
            rows.append({"threshold": thr, "max_hold": hold,
                         "mean_wait": df["mean_wait"].mean(),
                         "overcap_share": df["overcap_share"].mean()})
    grid = pd.DataFrame(rows)
    grid.to_csv(os.path.join(OUT, "tuning_grid.csv"), index=False)

    # ---------------- 6. incident-rate sensitivity ----------------
    rows = []
    for p_inc in (0.0, 0.1, 0.15, 0.25, 0.35):
        for k in ("S0", "S3"):
            df = run_replications(AFTERNOON, replace(sysc, incident_prob=p_inc), SCENARIOS[k], sens_seeds)
            mu, h = mean_ci(df["mean_wait"])
            rows.append({"incident_prob": p_inc, "scenario": k, "mean_wait": mu, "ci": h,
                         "p90_wait": df["p90_wait"].mean()})
    inc = pd.DataFrame(rows)
    inc.to_csv(os.path.join(OUT, "sensitivity_incidents.csv"), index=False)

    # ---------------- figures ----------------
    figdir = os.path.join(OUT, "figures")
    plots.fig_scenarios(summ, figdir)
    plots.fig_wait_cdf(keep_cache["afternoon_waits"], figdir)
    plots.fig_queue_trace(keep_cache["afternoon"], figdir)
    plots.fig_tradeoff(summ, figdir)
    plots.fig_fleet(fleet, figdir)
    plots.fig_demand(demand, figdir)
    plots.fig_load_hist(keep_cache["afternoon"], figdir, AFTERNOON, sysc, seeds[:100])
    plots.fig_tuning(grid, figdir)
    plots.fig_headway(headway, summ, figdir)

    # console digest
    pd.set_option("display.width", 200, "display.max_columns", 30)
    print(summ[["period", "scenario", "mean_wait", "mean_wait_ci", "p90_wait", "avg_queue",
                "load_factor", "overcap_share", "terminal_dwell_share"]].round(2).to_string(index=False))
    print("\nPaired differences vs S0 (mean wait):")
    print(paired[paired.metric == "mean_wait"].round(3).to_string(index=False))
    print("\nResults written to", OUT)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="20 replications (smoke test)")
    a = ap.parse_args()
    main(20, 20) if a.quick else main(200, 100)
