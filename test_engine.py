"""Verification tests for the simulator.  Run with:  python -m pytest -q"""
import os
import sys
from dataclasses import replace

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from muet_sim.config import AFTERNOON, MORNING, SCENARIOS, DEFAULT_SYSTEM as SYS
from muet_sim.engine import simulate

SEEDS = range(5)


@pytest.mark.parametrize("key", list(SCENARIOS))
def test_conservation_and_causality(key):
    """Every arriving student is served exactly once, never before arriving."""
    for s in SEEDS:
        r = simulate(AFTERNOON, SYS, SCENARIOS[key], s, keep=True)
        assert r["unserved"] == 0
        assert r["served"] == r["arrivals"]
        for j in (0, 1):
            w = r["board_t"][j] - r["arr"][j]
            assert np.all(w >= -1e-9)                      # no boarding before arrival
            assert np.all(np.diff(r["board_t"][j]) >= -1e-9)  # FIFO order


@pytest.mark.parametrize("key", list(SCENARIOS))
def test_capacity_never_exceeded(key):
    for s in SEEDS:
        r = simulate(MORNING, SYS, SCENARIOS[key], s, keep=True)
        assert max(tr[2] for tr in r["trips_log"]) <= r["cap"]


def test_littles_law():
    """Time-average queue (from the trace) equals arrival rate x mean wait."""
    r = simulate(AFTERNOON, SYS, SCENARIOS["S0"], 3, keep=True)
    arr, bt = r["arr"], r["board_t"]
    T = r["end_time"]
    grid = np.linspace(0, T, 40001)
    q = 0
    for j in (0, 1):
        q = q + np.searchsorted(arr[j], grid, side="right") - np.searchsorted(bt[j], grid, side="right")
    L = q.mean()
    lam = r["arrivals"] / T
    W = r["mean_wait"]
    assert L == pytest.approx(lam * W, rel=0.02)


def test_reproducible():
    a = simulate(AFTERNOON, SYS, SCENARIOS["S3"], 11)
    b = simulate(AFTERNOON, SYS, SCENARIOS["S3"], 11)
    assert a["mean_wait"] == b["mean_wait"]


def test_more_buses_means_shorter_waits():
    w = [np.mean([simulate(AFTERNOON, SYS, SCENARIOS["S0"], s, n_buses=n)["mean_wait"] for s in range(20)])
         for n in (10, 14, 18)]
    assert w[0] > w[1] > w[2]


def test_limiting_case_huge_fleet():
    """With a huge fleet and on-demand dispatch, waits collapse to the hold/dwell time."""
    r = [simulate(AFTERNOON, replace(SYS, n_buses=80, staged_buses=80), SCENARIOS["S3"], s)["mean_wait"]
         for s in range(5)]
    assert np.mean(r) < SYS.max_hold


def test_zero_demand_is_trivial():
    r = simulate(AFTERNOON, SYS, SCENARIOS["S0"], 1, demand_scale=1e-9)
    assert r["arrivals"] == 0 or r["mean_wait"] >= 0


def test_common_random_numbers():
    """Same seed -> identical demand in every scenario (paired comparison valid)."""
    arrivals = {k: simulate(AFTERNOON, SYS, sc, 7)["arrivals"] for k, sc in SCENARIOS.items()}
    assert len(set(arrivals.values())) == 1
