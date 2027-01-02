"""EIA Weekly Natural Gas Storage connector (with graceful missing-key fallback)."""

from __future__ import annotations

import json
import os
import urllib.parse
from dataclasses import dataclass
from datetime import date, timedelta

from desk.config import EIA_STORAGE_URL
from desk.http import fetch_text


@dataclass(frozen=True)
class StoragePoint:
    week_ending: date
    release_date: date  # Thursday following week_ending (typically +6 days)
    working_gas_bcf: float
    net_change_bcf: float
    five_yr_avg_bcf: float
    source: str = "eia"


def _estimate_release_date(week_ending: date) -> date:
    """EIA weekly storage reports cover the week ending Friday and drop next Thursday."""
    days_ahead = (3 - week_ending.weekday()) % 7  # Thursday = 3
    if days_ahead == 0:
        days_ahead = 7
    return week_ending + timedelta(days=days_ahead)


def fetch_eia_storage(
    api_key: str | None = None, *, duoarea: str = "R48", limit: int = 320
) -> list[StoragePoint]:
    """Fetch weekly working gas in storage from EIA API v2 (R48 = Lower 48, R32 = Midwest).

    Raises RuntimeError if no EIA_API_KEY is configured so caller can fall back cleanly.
    """
    key = (api_key or os.environ.get("EIA_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("EIA_API_KEY not set — using neutral/cached storage fallback")

    params = urllib.parse.urlencode(
        {
            "api_key": key,
            "frequency": "weekly",
            "data[0]": "value",
            "facets[duoarea][]": duoarea,
            "facets[process][]": "SWO",
            "sort[0][column]": "period",
            "sort[0][direction]": "desc",
            "length": str(limit),
        }
    )
    raw = fetch_text(f"{EIA_STORAGE_URL}?{params}")
    payload = json.loads(raw)
    data = payload.get("response", {}).get("data", [])
    if not data:
        raise RuntimeError("EIA storage response contained no data rows")

    parsed: list[tuple[date, float]] = []
    for item in data:
        period = str(item.get("period", "")).strip()
        val = item.get("value")
        if not period or val is None:
            continue
        try:
            parsed.append((date.fromisoformat(period), float(val)))
        except (TypeError, ValueError):
            continue

    parsed.sort(key=lambda x: x[0])
    out: list[StoragePoint] = []
    for idx, (wk, level) in enumerate(parsed):
        prev_level = parsed[idx - 1][1] if idx > 0 else level
        # Strict prior-only 5-year seasonal average: only prior years within +/- 10 day-of-year.
        doy = wk.timetuple().tm_yday
        prior_same_season = [
            p_val
            for p_date, p_val in parsed[:idx]
            if (wk - p_date).days >= 300
            and (wk - p_date).days <= 365 * 5 + 30
            and min(abs(p_date.timetuple().tm_yday - doy), 365 - abs(p_date.timetuple().tm_yday - doy)) <= 10
        ]
        five_yr = sum(prior_same_season) / len(prior_same_season) if prior_same_season else level
        out.append(
            StoragePoint(
                week_ending=wk,
                release_date=_estimate_release_date(wk),
                working_gas_bcf=round(level, 1),
                net_change_bcf=round(level - prev_level, 1),
                five_yr_avg_bcf=round(five_yr, 1),
                source="eia",
            )
        )
    return out
