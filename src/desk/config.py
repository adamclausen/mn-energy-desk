"""Central configuration for mn-energy-desk."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
LEDGER_DIR = DATA_DIR / "ledger"
REPORTS_DIR = ROOT_DIR / "reports"
EXPERIMENTS_DIR = REPORTS_DIR / "experiments"
DOCS_DIR = ROOT_DIR / "docs"
ASSETS_DIR = DOCS_DIR / "assets"

# Decision & procurement parameters
DECISION_CUTOFF_CT = "11:00"  # 11:00 AM CT (after Thu 9:30 AM CT EIA release)
HORIZON_TRADING_DAYS = 5  # 1-week forward burn window
REFERENCE_LOAD_MMBTU_PER_DAY = 1000.0
REFERENCE_LOAD_MMBTU_PER_WEEK = REFERENCE_LOAD_MMBTU_PER_DAY * HORIZON_TRADING_DAYS
FRICTION_USD_PER_MMBTU = 0.04  # Conservative round-trip hedge + basis friction
MIN_HEDGE_STEP = 0.05  # Round target hedge ratios to 5% increments

# Risk controls
VOL_LOOKBACK_DAYS = 20
TARGET_DAILY_VOL_USD = 0.08  # Reference daily price vol ($/MMBtu) for vol-sizing
DRAWDOWN_BRAKE_LOOKBACK_DAYS = 20
DRAWDOWN_BRAKE_TRIGGER_USD = 1200.0  # Cut hedge aggressiveness if rolling lag > $1,200
DRAWDOWN_BRAKE_FLOOR_HEDGE = 0.20  # Move toward conservative 20% hedge when brake engages

# Base temperature for HDD/CDD (degrees Fahrenheit)
BASE_TEMP_F = 65.0

# Walk-forward settings
MIN_TRAIN_DAYS = 60


@dataclass(frozen=True)
class WeatherHub:
    code: str
    name: str
    latitude: float
    longitude: float
    weight: float


MIDWEST_HUBS: tuple[WeatherHub, ...] = (
    WeatherHub(code="MSP", name="Minneapolis / St. Paul, MN", latitude=44.8848, longitude=-93.2223, weight=0.50),
    WeatherHub(code="ORD", name="Chicago, IL", latitude=41.9742, longitude=-87.9073, weight=0.30),
    WeatherHub(code="DSM", name="Des Moines, IA", latitude=41.5340, longitude=-93.6631, weight=0.20),
)

# HTTP defaults (generous timeout + retry backoff for daily GitHub Actions reliability)
HTTP_TIMEOUT_SECONDS = 60
HTTP_MAX_RETRIES = 3
HTTP_BACKOFF_SECONDS = 2.0

# Public feed URLs
FRED_DHHNGSP_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DHHNGSP"
EIA_STORAGE_URL = "https://api.eia.gov/v2/natural-gas/stor/wkly/data/"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
NNG_NOTICES_URL = "https://www.northernnaturalgas.com/infopostings/Pages/CriticalNotices.aspx"

# Promotion Gate thresholds (relative to current champion)
PROMOTION_MIN_SHARPE_DELTA = 0.05
PROMOTION_MAX_DD_REGRESSION = 0.05  # Allowed relative worsening in max drawdown (5%)
PROMOTION_REQUIRE_EX_OUTLIER_BEAT = True
