"""Challenger 2 (Champion candidate): Blended ensemble + vol-sizing + drawdown brake."""

from __future__ import annotations

from desk.features import FeatureRow
from desk.models.baseline import (
    ModelPrediction,
    clip_and_round_hedge,
    make_price_bands,
    predict_baseline_seasonal,
)
from desk.models.fundamental import predict_storage_weather
from desk.models.risk import apply_drawdown_brake, apply_vol_sizing, should_engage_drawdown_brake


def predict_ensemble_vol_sized(
    feat: FeatureRow,
    recent_daily_pnl_usd: list[float] | None = None,
    *,
    weight_fundamental: float = 0.72,
    weight_baseline: float = 0.28,
) -> ModelPrediction:
    """Blend baseline + storage/weather, size by volatility, and apply drawdown brake."""
    base = predict_baseline_seasonal(feat)
    fund = predict_storage_weather(feat)

    blended_score = weight_baseline * base.raw_score + weight_fundamental * fund.raw_score
    sized_score = apply_vol_sizing(blended_score, feat.vol_20d_usd)

    brake = should_engage_drawdown_brake(recent_daily_pnl_usd or [])
    final_score = apply_drawdown_brake(sized_score, brake_engaged=brake)
    ratio = clip_and_round_hedge(final_score)

    expected_shift = 0.45 * (blended_score - 0.37) * max(0.08, feat.vol_20d_usd * 2.2)
    p10, p50, p90 = make_price_bands(feat.spot_t1, feat.vol_20d_usd, expected_shift)

    rationale = (
        f"Blend ({int(weight_fundamental*100)}% storage/weather, {int(weight_baseline*100)}% seasonal/trend) "
        f"+ vol-sizing (20d vol ${feat.vol_20d_usd:.2f}/MMBtu)."
    )
    if brake:
        rationale += " Drawdown brake ENGAGED — capped near conservative floor."

    return ModelPrediction(
        model_name="ensemble_vol_sized",
        hedge_ratio=ratio,
        raw_score=round(blended_score, 4),
        p10_usd=p10,
        p50_usd=p50,
        p90_usd=p90,
        brake_engaged=brake,
        rationale=rationale,
    )
