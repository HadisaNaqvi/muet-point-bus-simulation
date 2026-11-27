"""Replication statistics: confidence intervals and paired comparisons."""
from __future__ import annotations

from typing import Dict, Iterable, List

import numpy as np
import pandas as pd
from scipy import stats

from .config import PeriodConfig, Scenario, SystemConfig
from .engine import simulate

METRICS = ["mean_wait", "p90_wait", "max_wait", "avg_queue", "max_queue",
           "load_factor", "overcap_share", "terminal_dwell_share", "wait_gt_15",
           "trips", "end_time"]


def run_replications(period: PeriodConfig, system: SystemConfig, scenario: Scenario,
                     seeds: Iterable[int], **kw) -> pd.DataFrame:
    rows = [simulate(period, system, scenario, s, **kw) for s in seeds]
    df = pd.DataFrame(rows)
    df.insert(0, "scenario", scenario.name)
    return df


def mean_ci(x: np.ndarray, level: float = 0.95):
    x = np.asarray(x, dtype=float)
    n = len(x)
    m = x.mean()
    if n < 2:
        return m, 0.0
    half = stats.t.ppf(0.5 + level / 2, n - 1) * x.std(ddof=1) / np.sqrt(n)
    return m, half


def summarise(df: pd.DataFrame, metrics: List[str] = METRICS) -> pd.DataFrame:
    out = []
    for name, g in df.groupby("scenario", sort=True):
        row = {"scenario": name, "n": len(g)}
        for m in metrics:
            mu, h = mean_ci(g[m].values)
            row[m] = mu
            row[m + "_ci"] = h
        out.append(row)
    return pd.DataFrame(out)


def paired_vs_baseline(df: pd.DataFrame, metric: str, baseline: str = "S0") -> pd.DataFrame:
    """Paired difference (scenario - baseline) per seed (common random numbers)."""
    wide = df.pivot(index="seed", columns="scenario", values=metric)
    rows = []
    for sc in wide.columns:
        if sc == baseline:
            continue
        d = (wide[sc] - wide[baseline]).values
        mu, h = mean_ci(d)
        pct = 100.0 * mu / wide[baseline].mean()
        t, p = stats.ttest_1samp(d, 0.0)
        rows.append({"scenario": sc, "metric": metric, "diff": mu, "ci": h,
                     "pct_change": pct, "p_value": p})
    return pd.DataFrame(rows)
