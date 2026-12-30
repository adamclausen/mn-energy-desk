"""Challenger 1: EIA storage surplus/deficit + Midwest HDD/CDD weather model."""

from __future__ import annotations

from desk.features import FeatureRow
from desk.models.baseline import ModelPrediction, clip_and_round_hedge, make_price_bands


def predict_storage_weather(feat: FeatureRow) -> ModelPrediction:
    """Fundamental challenger driven by weather forecast anomalies and storage tightness.

    Intuition:
    - Colder-than-normal Midwest forecast (fwd_hdd_anom_5d > 0) -> hedge MORE.
    - Storage below trailing 5-yr norm (storage_vs_5yr_pct < 0) -> hedge MORE.
    - Warmer forecast or fat storage surplus -> stay closer to spot.
    """
    hdd_term = max(-0.45, min(0.55, feat.fwd_hdd_anom_5d / 20.0))
    recent_hdd_term = max(-0.15, min(0.15, feat.recent_hdd_anom_5d / 40.0))
    cdd_term = max(0.0, min(0.18, feat.fwd_cdd_5d / 35.0))
    # Negative storage_vs_5yr_pct means tight/deficit -> positive hedge signal
    storage_term = max(-0.30, min(0.35, -feat.storage_vs_5yr_pct * 1.9))
    draw_term = max(-0.08, min(0.08, -feat.storage_weekly_change_bcf / 1500.0))

    score = 0.36 + 0.10 * feat.winter_factor + hdd_term + recent_hdd_term + cdd_term + storage_term + draw_term
    ratio = clip_and_round_hedge(score)

    expected_shift = 0.50 * (score - 0.36) * max(0.08, feat.vol_20d_usd * 2.2)
    p10, p50, p90 = make_price_bands(feat.spot_t1, feat.vol_20d_usd, expected_shift)

    reasons: list[str] = []
    if feat.fwd_hdd_anom_5d >= 3.0:
        reasons.append(f"colder 5d forecast (+{feat.fwd_hdd_anom_5d:.1f} HDD)")
    elif feat.fwd_hdd_anom_5d <= -3.0:
        reasons.append(f"warmer 5d forecast ({feat.fwd_hdd_anom_5d:.1f} HDD)")
    if feat.storage_vs_5yr_pct <= -0.04:
        reasons.append(f"tight storage ({feat.storage_vs_5yr_pct*100:.1f}% vs 5yr)")
    elif feat.storage_vs_5yr_pct >= 0.04:
        reasons.append(f"ample storage (+{feat.storage_vs_5yr_pct*100:.1f}% vs 5yr)")
    if not reasons:
        reasons.append("balanced storage and near-normal Midwest weather")

    return ModelPrediction(
        model_name="challenger_storage_weather",
        hedge_ratio=ratio,
        raw_score=round(score, 4),
        p10_usd=p10,
        p50_usd=p50,
        p90_usd=p90,
        rationale="; ".join(reasons).capitalize() + ".",
    )
