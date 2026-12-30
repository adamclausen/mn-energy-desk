"""FRED Henry Hub daily spot price connector (DHHNGSP)."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date

from desk.config import FRED_DHHNGSP_URL
from desk.http import fetch_text


@dataclass(frozen=True)
class SpotPricePoint:
    obs_date: date
    price_usd_mmbtu: float
    source: str = "fred"


def parse_fred_csv(raw_csv: str, *, source: str = "fred") -> list[SpotPricePoint]:
    """Parse FRED CSV (DATE,DHHNGSP) into chronologically sorted observations."""
    reader = csv.DictReader(io.StringIO(raw_csv.strip()))
    rows: list[SpotPricePoint] = []
    for row in reader:
        date_str = (row.get("observation_date") or row.get("DATE") or "").strip()
        val_str = (row.get("DHHNGSP") or "").strip()
        if not date_str or not val_str or val_str == ".":
            continue
        try:
            obs_date = date.fromisoformat(date_str)
            price = float(val_str)
        except ValueError:
            continue
        if price > 0:
            rows.append(SpotPricePoint(obs_date=obs_date, price_usd_mmbtu=round(price, 4), source=source))
    rows.sort(key=lambda p: p.obs_date)
    return rows


def fetch_henry_hub_spot(url: str = FRED_DHHNGSP_URL) -> list[SpotPricePoint]:
    """Fetch Henry Hub daily spot history from FRED public CSV endpoint."""
    raw = fetch_text(url)
    points = parse_fred_csv(raw, source="fred")
    if not points:
        raise RuntimeError("FRED DHHNGSP CSV returned zero valid rows")
    return points
