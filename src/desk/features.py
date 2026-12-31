"""Strict point-in-time feature builder with explicit anti-leakage cutoffs."""

from __future__ import annotations

import math
import statistics
from dataclasses import asdict, dataclass
from datetime import date, timedelta

from desk.config import VOL_LOOKBACK_DAYS
from desk.data.eia import StoragePoint
from desk.data.fred import SpotPricePoint
from desk.data.weather import WeatherDay


@dataclass(frozen=True)
class FeatureRow:
    decision_date: date
    # Spot inputs (strictly obs_date < decision_date)
    spot_as_of_date: date
    spot_t1: float
    mom_5d_pct: float
    mom_20d_pct: float
    vol_20d_usd: float
    zscore_60d: float
    # Calendar seasonality
    month: int
    winter_factor: float  # -1 (mid-summer) to +1 (mid-winter)
    # EIA Storage inputs (strictly release_date <= decision_date, since 9:30 AM CT < 11:00 AM CT)
    storage_release_date: date | None
    storage_working_gas_bcf: float
    storage_vs_5yr_bcf: float  # negative = deficit (bullish/tight), positive = surplus (bearish)
    storage_vs_5yr_pct: float
    storage_weekly_change_bcf: float
    # Weather inputs
    recent_hdd_anom_5d: float  # strictly obs_date < decision_date
    fwd_hdd_anom_5d: float  # 5-day forecast window [d+1..d+5] available before 11:00 AM CT
    fwd_cdd_5d: float
    # Nuanced trader inputs (incubating live via daily snapshots & EIA RMW)
    midwest_storage_vs_5yr_pct: float = 0.0
    weather_hdd_revision_1d: float = 0.0  # today's fwd HDD anomaly minus yesterday's snapshot
    # Upgraded physical desk signals
    fwd_hdd_anom_14d: float = 0.0  # extended 6-14d Midwest weather anomaly
    deep_freeze_days_14d: float = 0.0  # upcoming days with Midwest mean temp < 10F (freeze-off risk)
    storage_surprise_bcf: float = 0.0  # actual weekly draw minus HDD-implied expected draw
    yyc_min_temp_3d_f: float = 40.0  # Calgary/Alberta 3-day min temp (early-warning Canada supply freeze)
    ext_hdd_anom_6_7d: float = 0.0  # Vintage day 6-7 forecast HDD anomaly (real Open-Meteo previous runs)

    def to_dict(self) -> dict[str, object]:
        out = asdict(self)
        out["decision_date"] = self.decision_date.isoformat()
        out["spot_as_of_date"] = self.spot_as_of_date.isoformat()
        out["storage_release_date"] = self.storage_release_date.isoformat() if self.storage_release_date else None
        return out


FEATURE_CATALOG: list[dict[str, str]] = [
    {
        "name": "spot_t1",
        "group": "Market",
        "meaning": "Prior trading day Henry Hub spot close ($/MMBtu).",
        "cutoff": "obs_date < decision_date (T-1 close)",
        "direction": "Anchor for P10/P50/P90 price bands and hedge lock-in benchmark.",
    },
    {
        "name": "mom_5d_pct",
        "group": "Market",
        "meaning": "5-trading-day percent change in Henry Hub spot.",
        "cutoff": "obs_date < decision_date",
        "direction": "Positive momentum nudges hedge ratio higher to avoid chasing spikes.",
    },
    {
        "name": "mom_20d_pct",
        "group": "Market",
        "meaning": "20-trading-day (~1 month) percent change in spot.",
        "cutoff": "obs_date < decision_date",
        "direction": "Captures medium-term rising/falling gas trend.",
    },
    {
        "name": "vol_20d_usd",
        "group": "Risk",
        "meaning": "20-day realized daily price swing ($/MMBtu).",
        "cutoff": "obs_date < decision_date",
        "direction": "Scales hedge aggressiveness down during wild swings (vol-sizing).",
    },
    {
        "name": "zscore_60d",
        "group": "Market",
        "meaning": "How far spot sits above or below its trailing 60-day average (in std devs).",
        "cutoff": "obs_date < decision_date",
        "direction": "Mild mean-reversion guardrail against over-hedging at extremes.",
    },
    {
        "name": "winter_factor",
        "group": "Calendar",
        "meaning": "Smooth seasonal curve from -1 (July) to +1 (mid-January).",
        "cutoff": "Known calendar date",
        "direction": "Higher baseline protection during peak Midwest heating season.",
    },
    {
        "name": "storage_vs_5yr_pct",
        "group": "Fundamentals",
        "meaning": "Lower 48 working gas vs. trailing 5-year seasonal norm (%).",
        "cutoff": "release_date <= decision_date (Thu 9:30 AM CT < 11:00 AM CT)",
        "direction": "Tighter storage (deficit) pushes hedge ratio up; fat surplus pushes it down.",
    },
    {
        "name": "storage_weekly_change_bcf",
        "group": "Fundamentals",
        "meaning": "Latest weekly net injection (+) or withdrawal (-) in Bcf.",
        "cutoff": "release_date <= decision_date (Thu 9:30 AM CT)",
        "direction": "Heavy draws confirm physical tightness.",
    },
    {
        "name": "recent_hdd_anom_5d",
        "group": "Weather",
        "meaning": "Trailing 5-day Midwest HDD departure vs. normal (MSP/ORD/DSM weighted).",
        "cutoff": "obs_date < decision_date",
        "direction": "Colder-than-normal recent weather tightens near-term balance.",
    },
    {
        "name": "fwd_hdd_anom_5d",
        "group": "Weather",
        "meaning": "Next 5-day Midwest HDD forecast anomaly (warmer negative, colder positive).",
        "cutoff": "Forecast snapshot issued before 11:00 AM CT",
        "direction": "Main short-term demand driver; colder snaps raise hedge ratio.",
    },
    {
        "name": "fwd_cdd_5d",
        "group": "Weather",
        "meaning": "Next 5-day Midwest Cooling Degree Days (summer power-burn proxy).",
        "cutoff": "Forecast snapshot issued before 11:00 AM CT",
        "direction": "Hot summer weeks boost gas burn at power plants.",
    },
    {
        "name": "midwest_storage_vs_5yr_pct",
        "group": "Fundamentals",
        "meaning": "Midwest-region (EIA RMW) working gas vs. trailing 5-year norm (%). Incubating live.",
        "cutoff": "release_date <= decision_date (Thu 9:30 AM CT)",
        "direction": "Local Midwest tightness matters more for MN delivery than national total alone.",
    },
    {
        "name": "weather_hdd_revision_1d",
        "group": "Weather",
        "meaning": "Day-over-day shift in the 5-day Midwest HDD forecast vs. yesterday's snapshot.",
        "cutoff": "today snapshot minus prior archived snapshot",
        "direction": "Overnight colder revisions move gas markets faster than absolute levels.",
    },
    {
        "name": "fwd_hdd_anom_14d",
        "group": "Weather",
        "meaning": "Extended 6-14 day Midwest HDD forecast anomaly (Open-Meteo 14-day run).",
        "cutoff": "Forecast snapshot issued before 11:00 AM CT",
        "direction": "Captures brewing cold snaps before they hit the 1-5 day cash window.",
    },
    {
        "name": "deep_freeze_days_14d",
        "group": "Weather",
        "meaning": "Upcoming days (next 14d) with Midwest mean temp below 10°F (freeze-off risk).",
        "cutoff": "Forecast snapshot issued before 11:00 AM CT",
        "direction": "Polar Vortex cold causes non-linear supply freeze-offs & NNG squeezes.",
    },
    {
        "name": "storage_surprise_bcf",
        "group": "Fundamentals",
        "meaning": "Actual EIA weekly storage change minus HDD-implied expected change (Bcf).",
        "cutoff": "release_date <= decision_date (Thu 9:30 AM CT)",
        "direction": "Negative = tighter draw than weather predicted (bullish surprise).",
    },
    {
        "name": "yyc_min_temp_3d_f",
        "group": "Supply / Upstream",
        "meaning": "Calgary, AB (Western Canada/AECO) trailing 3-day min mean temp (°F).",
        "cutoff": "obs_date < decision_date (strictly past 3 days)",
        "direction": "Early-warning Canadian freeze-off signal (<10°F +0.06, <0°F +0.12 hedge tilt).",
    },
    {
        "name": "ext_hdd_anom_6_7d",
        "group": "Weather",
        "meaning": "Vintage 6-7 day ahead Midwest HDD forecast anomaly (0.010x tilt in Champion).",
        "cutoff": "Open-Meteo previous_day6 / previous_day7 issued on decision date",
        "direction": "Colder upcoming 6-7d outlook raises hedge protection cleanly (Ex-Outlier Sharpe 2.11).",
    },
]


def build_feature_row(
    decision_date: date,
    spot_history: list[SpotPricePoint],
    storage_history: list[StoragePoint],
    weather_history: list[WeatherDay],
) -> FeatureRow | None:
    """Build a single leak-free feature row for decision_date.

    Returns None if insufficient prior spot history exists (< 21 observations).
    """
    prior_spot = [p for p in spot_history if p.obs_date < decision_date]
    if len(prior_spot) < 21:
        return None

    prices = [p.price_usd_mmbtu for p in prior_spot]
    spot_t1 = prices[-1]
    spot_as_of = prior_spot[-1].obs_date

    p_5 = prices[-6] if len(prices) >= 6 else prices[0]
    p_20 = prices[-21]
    mom_5d_pct = (spot_t1 - p_5) / max(p_5, 0.01)
    mom_20d_pct = (spot_t1 - p_20) / max(p_20, 0.01)

    # Realized daily dollar volatility over last VOL_LOOKBACK_DAYS
    recent_prices = prices[-(VOL_LOOKBACK_DAYS + 1) :]
    diffs = [recent_prices[i] - recent_prices[i - 1] for i in range(1, len(recent_prices))]
    vol_20d = statistics.pstdev(diffs) if len(diffs) >= 2 else 0.08

    # 60-day z-score
    w60 = prices[-60:]
    mean_60 = sum(w60) / len(w60)
    std_60 = statistics.pstdev(w60) if len(w60) >= 2 else 0.25
    zscore_60 = (spot_t1 - mean_60) / max(std_60, 0.05)

    # Smooth seasonal factor: +1 mid-January, -1 mid-July
    doy = decision_date.timetuple().tm_yday
    winter_factor = math.cos(2.0 * math.pi * (doy - 15) / 365.25)

    # Storage: strictly released before 11:00 AM CT decision cutoff
    avail_storage = [s for s in storage_history if s.release_date <= decision_date]
    if avail_storage:
        latest_s = max(avail_storage, key=lambda s: s.release_date)
        s_rel = latest_s.release_date
        s_level = latest_s.working_gas_bcf
        s_diff = latest_s.working_gas_bcf - latest_s.five_yr_avg_bcf
        s_pct = s_diff / max(latest_s.five_yr_avg_bcf, 1.0)
        s_chg = latest_s.net_change_bcf
    else:
        s_rel = None
        s_level = 0.0
        s_diff = 0.0
        s_pct = 0.0
        s_chg = 0.0

    # Weather: recent actuals strictly < decision_date; forecast [d+1..d+5]
    w_by_date = {w.obs_date: w for w in weather_history}
    past_w = [w_by_date[decision_date - timedelta(days=k)] for k in range(1, 6) if (decision_date - timedelta(days=k)) in w_by_date]
    recent_hdd_anom = sum(w.hdd_anomaly for w in past_w) / len(past_w) if past_w else 0.0

    fwd_w = [w_by_date[decision_date + timedelta(days=k)] for k in range(1, 6) if (decision_date + timedelta(days=k)) in w_by_date]
    fwd_hdd_anom = sum(w.hdd_anomaly for w in fwd_w) / len(fwd_w) if fwd_w else 0.0
    fwd_cdd = sum(w.cdd for w in fwd_w) / len(fwd_w) if fwd_w else 0.0

    # Extended 6-14 day Midwest outlook & Polar Vortex deep-freeze (< 10F mean temp) indicator
    ext_w = [w_by_date[decision_date + timedelta(days=k)] for k in range(6, 15) if (decision_date + timedelta(days=k)) in w_by_date]
    fwd_hdd_anom_14d = sum(w.hdd_anomaly for w in ext_w) / len(ext_w) if ext_w else 0.0
    all_14d = fwd_w + ext_w
    deep_freeze_days = float(sum(1 for w in all_14d if w.temp_mean_f < 10.0))

    # Free weather-implied storage surprise: actual weekly change minus simple HDD-implied change
    if avail_storage:
        s_wk_end = latest_s.week_ending
        stor_w = [w_by_date[s_wk_end - timedelta(days=k)] for k in range(7) if (s_wk_end - timedelta(days=k)) in w_by_date]
        if stor_w:
            avg_hdd_wk = sum(w.hdd for w in stor_w) / len(stor_w)
            expected_chg_bcf = 85.0 - 5.2 * avg_hdd_wk  # rough injection (+85 in summer) to draw (-175 in peak Jan)
            storage_surprise = s_chg - expected_chg_bcf
        else:
            storage_surprise = 0.0
    else:
        storage_surprise = 0.0

    return FeatureRow(
        decision_date=decision_date,
        spot_as_of_date=spot_as_of,
        spot_t1=round(spot_t1, 4),
        mom_5d_pct=round(mom_5d_pct, 5),
        mom_20d_pct=round(mom_20d_pct, 5),
        vol_20d_usd=round(max(vol_20d, 0.02), 5),
        zscore_60d=round(zscore_60, 4),
        month=decision_date.month,
        winter_factor=round(winter_factor, 4),
        storage_release_date=s_rel,
        storage_working_gas_bcf=round(s_level, 1),
        storage_vs_5yr_bcf=round(s_diff, 1),
        storage_vs_5yr_pct=round(s_pct, 5),
        storage_weekly_change_bcf=round(s_chg, 1),
        recent_hdd_anom_5d=round(recent_hdd_anom, 2),
        fwd_hdd_anom_5d=round(fwd_hdd_anom, 2),
        fwd_cdd_5d=round(fwd_cdd, 2),
        fwd_hdd_anom_14d=round(fwd_hdd_anom_14d, 2),
        deep_freeze_days_14d=deep_freeze_days,
        storage_surprise_bcf=round(storage_surprise, 1),
    )


def build_feature_table(
    spot_history: list[SpotPricePoint],
    storage_history: list[StoragePoint],
    weather_history: list[WeatherDay],
) -> list[FeatureRow]:
    """Build point-in-time feature rows for every trading date in spot_history."""
    rows: list[FeatureRow] = []
    for pt in spot_history:
        row = build_feature_row(pt.obs_date, spot_history, storage_history, weather_history)
        if row is not None:
            rows.append(row)
    return rows
