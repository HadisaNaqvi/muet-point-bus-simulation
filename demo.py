"""
Quick demo: compares the five scheduling scenarios using ONLY numpy
(no pandas / scipy / matplotlib needed).

    python demo.py            # 50 replications per scenario (about 10 s)
    python demo.py 200        # 200 replications (same as the report)

Inputs are the assumed values in muet_sim/config.py.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from muet_sim.config import AFTERNOON, MORNING, SCENARIOS, DEFAULT_SYSTEM
from muet_sim.engine import simulate


def main(n_rep: int):
    seeds = range(1000, 1000 + n_rep)
    for per in (AFTERNOON, MORNING):
        print(f"\n{per.name}  ({n_rep} replications, 95% CI for mean wait)")
        print(f"{'Scenario':26s}{'Mean wait':>16s}{'P90':>8s}{'Over-cap':>10s}{'Idle':>7s}")
        for k, sc in SCENARIOS.items():
            rs = [simulate(per, DEFAULT_SYSTEM, sc, s) for s in seeds]
            w = np.array([r["mean_wait"] for r in rs])
            half = 1.96 * w.std(ddof=1) / np.sqrt(len(w))
            p90 = np.mean([r["p90_wait"] for r in rs])
            over = 100 * np.mean([r["overcap_share"] for r in rs])
            idle = 100 * np.mean([r["terminal_dwell_share"] for r in rs])
            print(f"{k + ' ' + sc.label:26s}{w.mean():9.1f} +/-{half:4.1f}{p90:8.1f}{over:9.0f}%{idle:6.0f}%")
    print("\nWait times in minutes. Over-cap = trips above 50 students. Idle = bus time waiting at terminals.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 50)
