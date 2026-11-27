"""
Discrete-event simulation (DES) of the MUET Point bus system.

System in one paragraph
-----------------------
Students arrive at two campus terminals (STC, Main Gate) according to a
non-homogeneous Poisson process.  Each terminal has ONE loading bay and a
FIFO line of waiting buses.  A bus loads students, departs, makes a round trip
(outbound leg + turnaround + return leg, random with occasional incidents),
and re-enters the system at a terminal.  Scheduling policies decide
  (a) WHEN a bus in the bay departs   -> static timetable | on-demand dispatch
  (b) WHERE a returning bus goes      -> fixed home terminal | dynamic allocation
  (c) HOW MANY students may board     -> crush limit | comfort (nominal) limit

The simulator is event-driven (future-event list implemented with heapq).
Passengers are not individual events: arrival times are pre-generated and kept
in sorted arrays, so the queue length at time t is
        (#arrivals <= t) - (#already boarded)
which keeps the model fast and exactly FIFO.

Common random numbers: demand, bus-trip draws and initial bus positions use
independent seeded streams, so every scenario sees identical demand and
identical traffic for the same seed (paired comparison).
"""
from __future__ import annotations

import heapq
import math
from collections import deque
from dataclasses import replace
from typing import Dict, List, Optional

import numpy as np

from .config import PeriodConfig, Scenario, SystemConfig

BUS_AVAIL, DEPART = 0, 1        # event types
INF = float("inf")


# --------------------------------------------------------------------------
# Demand model
# --------------------------------------------------------------------------
def _trapz(y: np.ndarray, x: np.ndarray) -> float:
    return float(np.sum((y[1:] + y[:-1]) * 0.5 * np.diff(x)))


def demand_shape(period: PeriodConfig, n: int = 1201):
    """Normalised arrival-time density f(t) on [0, window] and its CDF."""
    grid = np.linspace(0.0, period.window, n)
    f = np.full(n, period.base_share / period.window)
    wsum = sum(w for _, _, w in period.bumps)
    for centre, sigma, w in period.bumps:
        g = np.exp(-0.5 * ((grid - centre) / sigma) ** 2)
        g /= _trapz(g, grid)
        f += (1.0 - period.base_share) * (w / wsum) * g
    f /= _trapz(f, grid)
    cdf = np.concatenate(([0.0], np.cumsum((f[1:] + f[:-1]) * 0.5 * np.diff(grid))))
    cdf /= cdf[-1]
    return grid, f, cdf


def generate_arrivals(period: PeriodConfig, system: SystemConfig,
                      rng: np.random.Generator, demand_scale: float = 1.0):
    """Sample one day of arrivals; returns [times_STC, times_MainGate]."""
    s2 = math.log(1.0 + system.daily_cv ** 2)
    day_factor = rng.lognormal(-0.5 * s2, math.sqrt(s2))      # E[factor] = 1
    total = rng.poisson(period.total_demand * demand_scale * day_factor)
    grid, _, cdf = demand_shape(period)
    times = np.sort(np.interp(rng.random(total), cdf, grid))
    terminal = (rng.random(total) >= period.split[0]).astype(int)  # 0=STC 1=MG
    return [times[terminal == 0], times[terminal == 1]], day_factor


def generate_trip_draws(period: PeriodConfig, system: SystemConfig,
                        rng: np.random.Generator, n_buses: int) -> np.ndarray:
    """draws[bus, trip, (outbound, turnaround, return)] in minutes."""
    m = system.max_trips_per_bus
    s2 = math.log(1.0 + system.travel_cv ** 2)
    mu = math.log(period.one_way_mean) - 0.5 * s2
    legs = rng.lognormal(mu, math.sqrt(s2), size=(n_buses, m, 2))
    hit = rng.random((n_buses, m, 2)) < system.incident_prob
    legs = legs + hit * rng.exponential(system.incident_mean, size=(n_buses, m, 2))
    turn = system.turnaround * rng.uniform(0.8, 1.2, size=(n_buses, m))
    return np.stack([legs[:, :, 0], turn, legs[:, :, 1]], axis=2)


def home_terminals(n_buses: int, split0: float) -> np.ndarray:
    """Static allocation: buses spread over terminals in proportion to demand."""
    n0 = int(round(n_buses * split0))
    home = np.ones(n_buses, dtype=int)
    for k in range(n0):
        home[int((k + 0.5) * n_buses / n0)] = 0
    return home


# --------------------------------------------------------------------------
# Simulator
# --------------------------------------------------------------------------
def simulate(period: PeriodConfig, system: SystemConfig, scenario: Scenario,
             seed: int, *, n_buses: Optional[int] = None,
             demand_scale: float = 1.0, keep: bool = False) -> Dict:
    """Run ONE replication and return a dictionary of performance measures."""
    nb = system.n_buses if n_buses is None else n_buses
    W = period.window
    rng_demand = np.random.default_rng([seed, 0])
    rng_trips = np.random.default_rng([seed, 1])
    rng_init = np.random.default_rng([seed, 2])

    arr, day_factor = generate_arrivals(period, system, rng_demand, demand_scale)
    n_tot = [len(a) for a in arr]
    draws = generate_trip_draws(period, system, rng_trips, nb)
    cap = system.hard_capacity if scenario.capacity == "hard" else system.nominal_capacity
    home = home_terminals(nb, period.split[0])

    # initial availability: a few buses staged at t=0, the rest are returning
    round_trip = 2 * period.one_way_mean + system.turnaround
    avail0 = rng_init.uniform(0.0, round_trip, size=nb)
    avail0[: min(system.staged_buses, nb)] = 0.0

    # historical-profile forecast used by dynamic allocation (no look-ahead
    # at realised arrivals): expected students in the next `lookahead` minutes
    g_grid, _, cdf = demand_shape(period)
    lookahead = 10.0

    def forecast(j: int, t: float) -> float:
        if t >= W:
            return 0.0
        hi = min(t + lookahead, W)
        share = period.split[j]
        return period.total_demand * share * (np.interp(hi, g_grid, cdf) - np.interp(t, g_grid, cdf))

    heads = [0, 0]
    board_t = [np.full(n, INF) for n in n_tot]
    line = [deque(), deque()]
    bay_busy = [False, False]
    last_k = [-1, -1]
    offset = [0.0, system.headway / 2.0]
    trips_done = np.zeros(nb, dtype=int)
    trips: List[tuple] = []          # (depart_time, terminal, load, dwell)

    fel: list = []                   # future-event list
    seq = 0

    def push(t, kind, data):
        nonlocal seq
        heapq.heappush(fel, (t, seq, kind, data))
        seq += 1

    def waiting(j: int, t: float) -> int:
        return int(np.searchsorted(arr[j], t, side="right")) - heads[j]

    def try_start(j: int, t: float):
        if bay_busy[j] or not line[j]:
            return
        b, t_arrive = line[j].popleft()
        bay_busy[j] = True
        nboard = min(waiting(j, t), cap)
        ready = t + max(system.dwell_min, system.board_time * nboard)
        if scenario.dispatch == "static":
            k = max(last_k[j] + 1, math.ceil((ready - offset[j]) / system.headway - 1e-12))
            last_k[j] = k
            d = offset[j] + k * system.headway
        else:  # on-demand: leave when `threshold` waiting, or after max_hold
            idx = heads[j] + system.threshold - 1
            thr = arr[j][idx] if idx < n_tot[j] else INF
            d = max(ready, min(thr, t + system.max_hold))
        push(d, DEPART, (j, b, t_arrive))

    def choose_terminal(b: int, t: float) -> int:
        if scenario.allocation == "fixed":
            return int(home[b])
        best, best_score = 0, -1.0
        for j in (0, 1):
            present = len(line[j]) + (1 if bay_busy[j] else 0)
            score = (waiting(j, t) + forecast(j, t)) / (cap * (1 + present))
            if score > best_score + 1e-12:
                best, best_score = j, score
        return best

    for b in range(nb):
        push(avail0[b], BUS_AVAIL, b)

    end_time = 0.0
    while fel:
        t, _, kind, data = heapq.heappop(fel)
        if t > system.horizon_cap:
            end_time = system.horizon_cap
            break
        if kind == BUS_AVAIL:
            j = choose_terminal(data, t)
            line[j].append((data, t))
            try_start(j, t)
        else:
            j, b, t_arrive = data
            n = min(waiting(j, t), cap)
            if n > 0:
                board_t[j][heads[j]:heads[j] + n] = t
                heads[j] += n
            trips.append((t, j, n, t - t_arrive))
            bay_busy[j] = False
            m = min(trips_done[b], system.max_trips_per_bus - 1)
            out, turn, back = draws[b, m]
            trips_done[b] += 1
            push(t + out + turn + back, BUS_AVAIL, b)
            end_time = t
            if heads[0] == n_tot[0] and heads[1] == n_tot[1]:
                break
            try_start(j, t)

    # ---------------- performance measures ----------------
    waits = [board_t[j][: heads[j]] - arr[j][: heads[j]] for j in (0, 1)]
    allw = np.concatenate(waits) if sum(len(w) for w in waits) else np.array([0.0])
    served = int(sum(heads))
    unserved = int(sum(n_tot) - served)

    win = [tr for tr in trips if tr[0] <= W]
    loads = np.array([tr[2] for tr in win], dtype=float) if win else np.array([0.0])
    dwell = np.array([tr[3] for tr in win], dtype=float) if win else np.array([0.0])

    grid = np.arange(0.0, W + 1e-9, 0.25)
    q = [np.searchsorted(arr[j], grid, side="right") - np.searchsorted(np.sort(board_t[j]), grid, side="right")
         for j in (0, 1)]
    qtot = q[0] + q[1]

    out = {
        "seed": seed, "day_factor": day_factor, "arrivals": int(sum(n_tot)),
        "served": served, "unserved": unserved, "end_time": end_time,
        "mean_wait": float(allw.mean()),
        "p90_wait": float(np.percentile(allw, 90)),
        "p95_wait": float(np.percentile(allw, 95)),
        "max_wait": float(allw.max()),
        "wait_stc": float(waits[0].mean()) if len(waits[0]) else 0.0,
        "wait_mg": float(waits[1].mean()) if len(waits[1]) else 0.0,
        "trips": len(win),
        "mean_load": float(loads.mean()),
        "load_factor": float(loads.sum() / (len(win) * system.nominal_capacity)) if win else 0.0,
        "overcap_share": float((loads > system.nominal_capacity).mean()) if win else 0.0,
        "terminal_dwell_share": float(dwell.sum() / (nb * W)),
        "mean_dwell": float(dwell.mean()),
        "avg_queue": float(qtot.mean()),
        "max_queue": int(qtot.max()),
        "wait_gt_15": float((allw > 15).mean()),
    }
    if keep:
        out["waits"] = allw
        out["queue_trace"] = (grid, q[0], q[1])
        out["arr"] = arr
        out["board_t"] = board_t
        out["trips_log"] = trips
        out["cap"] = cap
    return out
