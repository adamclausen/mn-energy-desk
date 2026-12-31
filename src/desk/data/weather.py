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


NWS_GRID_URLS: dict[str, str] = {
    "MSP": "https://api.weather.gov/gridpoints/MPX/110,68/forecast",
    "ORD": "https://api.weather.gov/gridpoints/LOT/66,77/forecast",
    "DSM": "https://api.weather.gov/gridpoints/DMX/71,44/forecast",
}


def _fetch_nws_hub_temps(hub_code: str) -> dict[date, float]:
    """Fetch daily mean temperature (°F) from NOAA/NWS weather.gov for a Midwest hub."""
    url = NWS_GRID_URLS.get(hub_code)
    if not url:
        return {}
    raw = fetch_text(url, max_retries=2, headers={"User-Agent": "mn-energy-desk/0.1 (paper-research)", "Accept": "application/geo+json"})
    payload = json.loads(raw)
    periods = payload.get("properties", {}).get("periods", [])
    by_day: dict[date, list[float]] = {}
    for p in periods:
        start = str(p.get("startTime", ""))[:10]
        temp = p.get("temperature")
        if not start or temp is None:
            continue
        try:
            d = date.fromisoformat(start)
            by_day.setdefault(d, []).append(float(temp))
        except (TypeError, ValueError):
            continue
    return {d: sum(vs) / len(vs) for d, vs in by_day.items() if vs}


def fetch_yyc_recent_min_temp_3d() -> float:
    """Fetch Calgary, AB (Western Canada/AECO) trailing 3-day min daily mean temp (°F)."""
    params = urllib.parse.urlencode(
        {
            "latitude": "51.1215",
            "longitude": "-114.0076",
            "daily": "temperature_2m_max,temperature_2m_min",
            "temperature_unit": "fahrenheit",
            "timezone": "America/Chicago",
            "past_days": "4",
            "forecast_days": "1",
        }
    )
    raw = fetch_text(f"{OPEN_METEO_FORECAST_URL}?{params}", max_retries=2)
    daily = json.loads(raw).get("daily", {})
    today = date.today()
    past_means: list[float] = []
    for ds, hi, lo in zip(daily.get("time", []), daily.get("temperature_2m_max", []), daily.get("temperature_2m_min", [])):
        if hi is None or lo is None:
            continue
        if date.fromisoformat(ds) < today:
            past_means.append(0.5 * (float(hi) + float(lo)))
    if not past_means:
        return 40.0
    return round(min(past_means[-3:]), 2)


def fetch_midwest_forecast(*, forecast_days: int = 14, nws_weight: float = 0.50) -> list[WeatherDay]:
    """Fetch weighted Midwest daily mean temps blending Open-Meteo + weather.gov (NOAA/NWS).

    Falls back cleanly to Open-Meteo alone for any date/hub where weather.gov is unavailable.
    """
    weighted_om: dict[date, float] = {}
    weighted_nws: dict[date, float] = {}
    nws_weight_used: dict[date, float] = {}
    total_weight = sum(h.weight for h in MIDWEST_HUBS)

    for hub in MIDWEST_HUBS:
        w = hub.weight / total_weight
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
        for d_str, hi, lo in zip(daily.get("time", []), daily.get("temperature_2m_max", []), daily.get("temperature_2m_min", [])):
            if hi is None or lo is None:
                continue
            d = date.fromisoformat(d_str)
            weighted_om[d] = weighted_om.get(d, 0.0) + (0.5 * (float(hi) + float(lo))) * w

        try:
            nws_temps = _fetch_nws_hub_temps(hub.code)
            for d, tmean in nws_temps.items():
                weighted_nws[d] = weighted_nws.get(d, 0.0) + tmean * w
                nws_weight_used[d] = nws_weight_used.get(d, 0.0) + w
        except Exception:  # noqa: BLE001 — graceful fallback to Open-Meteo alone
            continue

    today = date.today()
    out: list[WeatherDay] = []
    for d in sorted(weighted_om):
        t_om = weighted_om[d]
        if d in weighted_nws and nws_weight_used.get(d, 0.0) > 0.5:
            t_nws = weighted_nws[d] / nws_weight_used[d]
            tmean = round((1.0 - nws_weight) * t_om + nws_weight * t_nws, 2)
            src = "open-meteo+weather.gov"
        else:
            tmean = round(t_om, 2)
            src = "open-meteo"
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
                source=src,
            )
        )
    return out
