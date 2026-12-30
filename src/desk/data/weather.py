"""Open-Meteo Midwest HDD/CDD weather connector."""

from __future__ import annotations

import json
import urllib.parse
from dataclasses import dataclass
from datetime import date

from desk.config import BASE_TEMP_F, MIDWEST_HUBS, OPEN_METEO_FORECAST_URL
from desk.http import fetch_text


@dataclass(frozen=True)
class WeatherDay:
    obs_date: date
    temp_mean_f: float
    hdd: float
    cdd: float
    hdd_normal: float
    hdd_anomaly: float
    is_forecast: bool
    source: str = "open-meteo"


def compute_hdd_cdd(temp_mean_f: float, base_temp_f: float = BASE_TEMP_F) -> tuple[float, float]:
    """Compute Heating Degree Days (HDD) and Cooling Degree Days (CDD)."""
    hdd = max(0.0, base_temp_f - temp_mean_f)
    cdd = max(0.0, temp_mean_f - base_temp_f)
    return round(hdd, 2), round(cdd, 2)


def seasonal_normal_hdd(obs_date: date) -> float:
    """Simple smooth seasonal Midwest HDD normal curve (peaking mid-Jan ~49 HDD, summer ~0)."""
    import math

    doy = obs_date.timetuple().tm_yday
    # Peak cold around day 15 (mid-January), warmest around day 197 (mid-July)
    cos_val = math.cos(2.0 * math.pi * (doy - 15) / 365.25)
    raw = 22.0 + 27.0 * cos_val
    return round(max(0.0, raw), 2)


def fetch_midwest_forecast(*, forecast_days: int = 7) -> list[WeatherDay]:
    """Fetch weighted Midwest daily mean temperatures and HDD/CDD from Open-Meteo."""
    weighted_temps: dict[date, float] = {}
    total_weight = sum(h.weight for h in MIDWEST_HUBS)

    for hub in MIDWEST_HUBS:
        params = urllib.parse.urlencode(
            {
                "latitude": f"{hub.latitude:.4f}",
                "longitude": f"{hub.longitude:.4f}",
                "daily": "temperature_2m_max,temperature_2m_min",
                "temperature_unit": "fahrenheit",
                "timezone": "America/Chicago",
                "past_days": "14",
                "forecast_days": str(forecast_days),
            }
        )
        raw = fetch_text(f"{OPEN_METEO_FORECAST_URL}?{params}")
        payload = json.loads(raw)
        daily = payload.get("daily", {})
        dates = daily.get("time", [])
        tmax = daily.get("temperature_2m_max", [])
        tmin = daily.get("temperature_2m_min", [])
        for d_str, hi, lo in zip(dates, tmax, tmin):
            if hi is None or lo is None:
                continue
            d = date.fromisoformat(d_str)
            tmean = 0.5 * (float(hi) + float(lo))
            weighted_temps[d] = weighted_temps.get(d, 0.0) + tmean * (hub.weight / total_weight)

    today = date.today()
    out: list[WeatherDay] = []
    for d in sorted(weighted_temps):
        tmean = round(weighted_temps[d], 2)
        hdd, cdd = compute_hdd_cdd(tmean)
        norm = seasonal_normal_hdd(d)
        out.append(
            WeatherDay(
                obs_date=d,
                temp_mean_f=tmean,
                hdd=hdd,
                cdd=cdd,
                hdd_normal=norm,
                hdd_anomaly=round(hdd - norm, 2),
                is_forecast=(d >= today),
                source="open-meteo",
            )
        )
    return out
