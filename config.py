"""
Configuration for the MUET Point bus simulation.

IMPORTANT: no field measurements were available when this model was built.
Every number below is an ASSUMED, illustrative value. Replace them with
observed data (see README, section "Calibrating with real data") and re-run.
All times are in minutes. Clock time is measured from the start of the peak
window (t = 0 is 14:00 for the afternoon peak, 08:00 for the morning peak).
"""
from dataclasses import dataclass, field, replace
from typing import Dict, Tuple

TERMINALS = ("STC", "Main Gate")


@dataclass(frozen=True)
class PeriodConfig:
    """Demand profile of one peak period."""
    name: str
    window: float                      # length of the arrival window (min)
    total_demand: float                # expected students in the window (mean)
    # demand intensity = sum of Gaussian bumps  (centre, width, weight)
    bumps: Tuple[Tuple[float, float, float], ...]
    base_share: float                  # fraction of demand that is flat background
    split: Tuple[float, float]         # share of demand at (STC, Main Gate)
    one_way_mean: float                # mean one-way travel time (min)


AFTERNOON = PeriodConfig(
    name="Afternoon peak (14:00-15:30)",
    window=90.0,
    total_demand=1050.0,
    bumps=((15.0, 8.0, 0.6), (60.0, 10.0, 0.4)),   # classes end ~14:15 and ~15:00
    base_share=0.25,
    split=(0.55, 0.45),
    one_way_mean=33.0,
)

MORNING = PeriodConfig(
    name="Morning peak (08:00-09:00)",
    window=60.0,
    total_demand=780.0,
    bumps=((20.0, 10.0, 1.0),),                      # arrivals peak ~08:20
    base_share=0.25,
    split=(0.50, 0.50),
    one_way_mean=36.0,                               # heavier morning traffic
)


@dataclass(frozen=True)
class SystemConfig:
    """Fleet, bus and terminal parameters shared by all scenarios."""
    n_buses: int = 14
    nominal_capacity: int = 50         # seats + comfortable standing
    hard_capacity: int = 65            # crush-load limit
    board_time: float = 0.05           # min per boarding student (3 s)
    turnaround: float = 8.0            # unload + turn at the far end (min)
    travel_cv: float = 0.20            # coefficient of variation of travel time
    incident_prob: float = 0.15        # P(a trip leg suffers an incident)
    incident_mean: float = 12.0        # mean extra delay of an incident (min)
    daily_cv: float = 0.15             # day-to-day demand variability (lognormal)
    staged_buses: int = 5              # buses already waiting at t = 0
    max_trips_per_bus: int = 16        # pre-generated trip draws per bus
    horizon_cap: float = 420.0         # safety stop (min)

    # static-timetable parameters (baseline)
    headway: float = 10.0              # min between scheduled departures / terminal
    # on-demand dispatch parameters
    dwell_min: float = 1.0
    threshold: int = 50                # dispatch when this many are waiting ...
    max_hold: float = 10.0             # ... or after holding this long (min)


@dataclass(frozen=True)
class Scenario:
    name: str
    label: str
    dispatch: str      # "static" | "ondemand"
    allocation: str    # "fixed"  | "dynamic"
    capacity: str      # "hard"   | "nominal"


SCENARIOS: Dict[str, Scenario] = {
    "S0": Scenario("S0", "Baseline (static)", "static", "fixed", "hard"),
    "S1": Scenario("S1", "On-demand dispatch", "ondemand", "fixed", "hard"),
    "S2": Scenario("S2", "Dynamic allocation", "static", "dynamic", "hard"),
    "S3": Scenario("S3", "Combined (S1+S2)", "ondemand", "dynamic", "hard"),
    "S4": Scenario("S4", "Combined + comfort cap", "ondemand", "dynamic", "nominal"),
}

DEFAULT_SYSTEM = SystemConfig()
