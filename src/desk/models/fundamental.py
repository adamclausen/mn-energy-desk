"""Challenger 1: EIA storage surplus/deficit + Midwest HDD/CDD weather model."""

from __future__ import annotations

from desk.features import FeatureRow
from desk.models.baseline import ModelPrediction, clip_and_round_hedge, make_price_bands


def predict_storage_weather(feat: FeatureRow) -> ModelPrediction:
    """Fundamental challenger: value-layering + strictly causal past HDD + EIA storage tightness.

    Intuition:
    - Buy more when spot is cheap vs. its trailing 60-day range (mean-reversion anchor).
    - Colder recent Midwest weather (strictly past 5d HDD) and tight storage nudge hedge higher.
    - Never uses future weather archives in backtests (zero look-ahead leakage).
    """
    z = max(-2.0, min(2.0, feat.zscore_60d))
    hdd_term = 0.015 * max(-10.0, min(10.0, feat.recent_hdd_anom_5d))
    storage_term = max(-0.15, min(0.18, -feat.storage_vs_5yr_pct * 1.1))
    winter_term = 0.08 * feat.winter_factor

    score = 0.25 - 0.28 * z + hdd_term + storage_term + winter_term
    ratio = clip_and_round_hedge(score)

    expected_shift = (-0.18 * z + 0.08 * storage_term) * max(0.08, feat.vol_20d_usd * 2.0)
    p10, p50, p90 = make_price_bands(feat.spot_t1, feat.vol_20d_usd, expected_shift)

    reasons: list[str] = []
    if feat.zscore_60d <= -0.5:
        reasons.append(f"spot cheap vs 60d range (z={feat.zscore_60d:+.2f})")
    elif feat.zscore_60d >= 0.5:
        reasons.append(f"spot elevated vs 60d range (z={feat.zscore_60d:+.2f})")
    if feat.recent_hdd_anom_5d >= 3.0:
        reasons.append(f"cold recent 5d (+{feat.recent_hdd_anom_5d:.1f} HDD)")
    elif feat.recent_hdd_anom_5d <= -3.0:
        reasons.append(f"mild recent 5d ({feat.recent_hdd_anom_5d:.1f} HDD)")
    if feat.storage_vs_5yr_pct <= -0.04:
        reasons.append(f"tight storage ({feat.storage_vs_5yr_pct*100:.1f}% vs 5yr)")
    elif feat.storage_vs_5yr_pct >= 0.04:
        reasons.append(f"ample storage (+{feat.storage_vs_5yr_pct*100:.1f}% vs 5yr)")
    if not reasons:
        reasons.append("spot near 60d norm with balanced storage and weather")

    return ModelPrediction(
        model_name="challenger_storage_weather",
        hedge_ratio=ratio,
        raw_score=round(score, 4),
        p10_usd=p10,
        p50_usd=p50,
        p90_usd=p90,
        rationale="; ".join(reasons).capitalize() + ".",
    )
