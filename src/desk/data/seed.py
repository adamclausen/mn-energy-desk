"""Deterministic offline seed dataset so the desk runs immediately with zero API keys."""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

from desk.data.eia import StoragePoint
from desk.data.fred import SpotPricePoint
from desk.data.nng import RiskBrief
from desk.data.weather import WeatherDay, compute_hdd_cdd, seasonal_normal_hdd


def _iter_weekdays(start: date, end: date) -> list[date]:
    days: list[date] = []
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            days.append(cur)
        cur += timedelta(days=1)
    return days


def generate_seed_dataset(
    *,
    start_date: date = date(2024, 1, 2),
    end_date: date = date(2026, 12, 30),
    seed: int = 42,
) -> tuple[list[SpotPricePoint], list[StoragePoint], list[WeatherDay], RiskBrief]:
    """Generate realistic Midwest natural gas spot, EIA storage, and weather history.

    Clearly tagged with source='seeded' so dashboards always disclose when placeholder
    data is shown before live API feeds / keys are wired up.
    """
    rng = random.Random(seed)
    weekdays = _iter_weekdays(start_date, end_date)

    # 1. Weather (Midwest HDD/CDD) with autocorrelated cold snaps & heat waves
    weather: list[WeatherDay] = []
    anom_state = 0.0
    cur_d = start_date - timedelta(days=10)
    while cur_d <= end_date + timedelta(days=7):
        norm = seasonal_normal_hdd(cur_d)
        anom_state = 0.72 * anom_state + rng.gauss(0.0, 5.2)
        hdd = max(0.0, norm + anom_state)
        # Convert roughly back to mean temp
        doy = cur_d.timetuple().tm_yday
        seasonal_temp = 47.0 - 29.0 * math.cos(2.0 * math.pi * (doy - 15) / 365.25)
        temp_mean = seasonal_temp - anom_state * 0.85
        hdd_calc, cdd_calc = compute_hdd_cdd(temp_mean)
        # Keep anomaly consistent with calculated HDD vs normal
        weather.append(
            WeatherDay(
                obs_date=cur_d,
                temp_mean_f=round(temp_mean, 2),
                hdd=hdd_calc,
                cdd=cdd_calc,
                hdd_normal=norm,
                hdd_anomaly=round(hdd_calc - norm, 2),
                is_forecast=(cur_d > end_date),
                source="seeded",
            )
        )
        cur_d += timedelta(days=1)

    weather_by_date = {w.obs_date: w for w in weather}

    # 2. Weekly EIA Lower 48 storage (seasonal injection Apr-Oct, withdrawal Nov-Mar)
    storage: list[StoragePoint] = []
    level = 3350.0  # Bcf starting Jan 2024
    # Align to Fridays
    wk = start_date
    while wk.weekday() != 4:
        wk -= timedelta(days=1)
    while wk <= end_date + timedelta(days=7):
        doy = wk.timetuple().tm_yday
        # Typical 5-yr average curve: trough ~1750 Bcf end of March (doy ~90), peak ~3800 Bcf early Nov (doy ~310)
        five_yr = 2775.0 - 1025.0 * math.sin(2.0 * math.pi * (doy - 15) / 365.25)
        five_yr = max(1600.0, min(3900.0, five_yr))
        expected_wk_change = -1025.0 * (2.0 * math.pi / 52.14) * math.cos(2.0 * math.pi * (doy - 15) / 365.25)
        # Weather impact on weekly storage draw/injection
        w_days = [weather_by_date.get(wk - timedelta(days=k)) for k in range(7)]
        avg_anom = sum(w.hdd_anomaly for w in w_days if w) / max(1, sum(1 for w in w_days if w))
        net_change = expected_wk_change - 4.2 * avg_anom + rng.gauss(0.0, 18.0)
        # Gentle mean reversion toward realistic bounds
        net_change += -0.04 * (level - five_yr)
        level = max(1250.0, min(4250.0, level + net_change))
        storage.append(
            StoragePoint(
                week_ending=wk,
                release_date=wk + timedelta(days=6),  # Next Thursday
                working_gas_bcf=round(level, 1),
                net_change_bcf=round(net_change, 1),
                five_yr_avg_bcf=round(five_yr, 1),
                source="seeded",
            )
        )
        wk += timedelta(days=7)

    # 3. Daily Henry Hub spot prices responding mildly to weather anomalies & storage tightness
    spot: list[SpotPricePoint] = []
    price = 2.75
    for d in weekdays:
        doy = d.timetuple().tm_yday
        # Mild winter seasonal anchor
        seasonal_anchor = 2.95 + 0.55 * math.cos(2.0 * math.pi * (doy - 15) / 365.25)
        # Latest released storage strictly before d
        rel_stor = [s for s in storage if s.release_date < d]
        stor_gap = (rel_stor[-1].five_yr_avg_bcf - rel_stor[-1].working_gas_bcf) if rel_stor else 0.0
        # Forward 5-day weather anomaly creates genuine physical demand signal
        fwd_w = [weather_by_date.get(d + timedelta(days=k)) for k in range(1, 6)]
        fwd_anom = sum(w.hdd_anomaly for w in fwd_w if w) / max(1, sum(1 for w in fwd_w if w))
        drift = (
            0.035 * (seasonal_anchor - price)
            + 0.00018 * stor_gap
            + 0.0065 * fwd_anom
            + rng.gauss(0.0, 0.085)
        )
        price = max(1.35, min(11.50, price + drift))
        # Occasional winter spike day
        if doy < 55 and fwd_anom > 10.0 and rng.random() < 0.05:
            price = round(price + rng.uniform(0.35, 1.15), 4)
        spot.append(SpotPricePoint(obs_date=d, price_usd_mmbtu=round(price, 4), source="seeded"))

    brief = RiskBrief(
        status="GREEN",
        headline="Seeded mode — normal pipeline assumptions",
        detail="Initial build uses deterministic offline seed data (no API keys configured yet). Live NNG scan runs automatically when online.",
        notices_found=[],
        source_url="https://www.northernnaturalgas.com/infopostings/Pages/CriticalNotices.aspx",
        checked_at_utc=f"{end_date.isoformat()}T17:17:00+00:00",
        feed_ok=True,
    )

    return spot, storage, weather, brief
