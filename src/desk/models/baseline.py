"""Baseline model: simple calendar seasonality + recent momentum hedge rule."""

from __future__ import annotations

from dataclasses import dataclass

from desk.config import MIN_HEDGE_STEP
from desk.features import FeatureRow


@dataclass(frozen=True)
class ModelPrediction:
    model_name: str
    hedge_ratio: float  # 0.0 to 1.0
    raw_score: float
    p10_usd: float
    p50_usd: float
    p90_usd: float
    brake_engaged: bool = False
    rationale: str = ""


def clip_and_round_hedge(raw_ratio: float, step: float = MIN_HEDGE_STEP) -> float:
    clipped = max(0.0, min(1.0, raw_ratio))
    rounded = round(clipped / step) * step
    return round(max(0.0, min(1.0, rounded)), 2)


def make_price_bands(spot_t1: float, vol_20d_usd: float, expected_shift_usd: float) -> tuple[float, float, float]:
    """Produce P10 / P50 / P90 5-day average price-risk bands around spot_t1."""
    weekly_sigma = max(0.06, vol_20d_usd * (5.0**0.5))
    p50 = max(0.50, spot_t1 + expected_shift_usd)
    p10 = max(0.50, p50 - 1.2816 * weekly_sigma)
    p90 = max(p50, p50 + 1.2816 * weekly_sigma)
    return round(p10, 3), round(p50, 3), round(p90, 3)


def predict_spot_benchmark(feat: FeatureRow) -> ModelPrediction:
    """'Do nothing' benchmark: always buy spot (0% hedged)."""
    p10, p50, p90 = make_price_bands(feat.spot_t1, feat.vol_20d_usd, 0.0)
    return ModelPrediction(
        model_name="spot_benchmark",
        hedge_ratio=0.0,
        raw_score=0.0,
        p10_usd=p10,
        p50_usd=p50,
        p90_usd=p90,
        rationale="Always buy spot at delivery (0% hedged yardstick).",
    )


def predict_baseline_seasonal(feat: FeatureRow) -> ModelPrediction:
    """Simple value-layering baseline: hedge more when cheap vs 60d range, trim after spikes.

    Promoted over v1 momentum baseline (which chased cold-snap spikes and lost in 6/6 years
    on 2021-2026 real data). Uses zero future data.
    """
    z = max(-2.0, min(2.0, feat.zscore_60d))
    score = 0.35 - 0.30 * z
    ratio = clip_and_round_hedge(score)
    expected_shift = -0.20 * z * feat.vol_20d_usd * 2.0
    p10, p50, p90 = make_price_bands(feat.spot_t1, feat.vol_20d_usd, expected_shift)
    return ModelPrediction(
        model_name="baseline_seasonal",
        hedge_ratio=ratio,
        raw_score=round(score, 4),
        p10_usd=p10,
        p50_usd=p50,
        p90_usd=p90,
        rationale="Value layering: hedge more below 60d average, step back after spikes.",
    )
