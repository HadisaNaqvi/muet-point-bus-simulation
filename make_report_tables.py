"""Generate LaTeX table fragments for the report from results/*.csv."""
import os
import pandas as pd

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report")
NAME = {"S0": "S0 Baseline (static)", "S1": "S1 On-demand dispatch", "S2": "S2 Dynamic allocation",
        "S3": "S3 Combined (S1+S2)", "S4": "S4 Combined + 50 cap"}

s = pd.read_csv(os.path.join(R, "summary.csv"))
p = pd.read_csv(os.path.join(R, "paired_vs_baseline.csv"))

# ---- main results table (both periods side by side) ----
L = [r"\begin{tabular}{l|cccc|cccc}", r"\hline",
     r" & \multicolumn{4}{c|}{Afternoon peak} & \multicolumn{4}{c}{Morning peak}\\",
     r"Scenario & Mean wait & P90 & Over-cap. & Idle & Mean wait & P90 & Over-cap. & Idle\\",
     r" & (min) & (min) & (\%) & (\%) & (min) & (min) & (\%) & (\%)\\ \hline"]
for k in NAME:
    cells = []
    for per in ("afternoon", "morning"):
        r = s[(s.period == per) & (s.scenario == k)].iloc[0]
        cells += [f"{r.mean_wait:.1f}$\\pm${r.mean_wait_ci:.1f}", f"{r.p90_wait:.1f}",
                  f"{100*r.overcap_share:.0f}", f"{100*r.terminal_dwell_share:.0f}"]
    L.append(NAME[k] + " & " + " & ".join(cells) + r"\\")
L += [r"\hline", r"\end{tabular}"]
open(os.path.join(OUT, "tab_main.tex"), "w").write("\n".join(L))

# ---- paired differences ----
L = [r"\begin{tabular}{lcc}", r"\hline",
     r"Scenario & Afternoon & Morning\\", r" & $\Delta$ mean wait (min) & $\Delta$ mean wait (min)\\ \hline"]
for k in ("S1", "S2", "S3", "S4"):
    cells = []
    for per in ("afternoon", "morning"):
        r = p[(p.period == per) & (p.scenario == k) & (p.metric == "mean_wait")].iloc[0]
        cells.append(f"{r['diff']:+.1f}$\\pm${r['ci']:.1f} ({r['pct_change']:+.0f}\\%)")
    L.append(NAME[k] + " & " + " & ".join(cells) + r"\\")
L += [r"\hline", r"\end{tabular}"]
open(os.path.join(OUT, "tab_paired.tex"), "w").write("\n".join(L))
print("tables written")
