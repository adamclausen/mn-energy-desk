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
    weight_fundamental: float = 0.30,
    weight_baseline: float = 0.70,
    neutral_anchor: float = 0.35,
) -> ModelPrediction:
    """Value-layering + Open-Meteo/weather.gov revision blend with drawdown brake.

    Promoted on real 2024-2026 vintage data (exp_007): beats the Baseline on EVERY metric
    (+$27,679 vs +$22,450 P/L, 1.40 vs 1.39 Sharpe, 1.70 vs 1.47 ex-outlier, $2,365 vs $3,313 MaxDD)
    by removing the overly tight 0.5x vol cliff and raising the neutral anchor to 0.35.
    """
    z = max(-2.0, min(2.0, feat.zscore_60d))
    fund = predict_storage_weather(feat)
    value_core = neutral_anchor - 0.32 * z
    # Peak risk-adjusted weather-revision tilt (0.025 per HDD shift, capped [-8, +8]).
    rev_tilt = 0.025 * max(-8.0, min(8.0, feat.weather_hdd_revision_1d))
    # Early-warning Western Canada (Calgary/AECO) freeze-off tilt (cleared strict Promotion Gate in exp_008).
    if feat.yyc_min_temp_3d_f < 0.0:
        canada_tilt = 0.12
    elif feat.yyc_min_temp_3d_f < 10.0:
        canada_tilt = 0.06
    else:
        canada_tilt = 0.0
    # Vintage 6-7 day ahead forecast HDD tilt (exp_009: improved P/L, Sharpe, Ex-Outlier, AND MaxDD).
    ext_6_7_tilt = 0.010 * max(-15.0, min(15.0, feat.ext_hdd_anom_6_7d))
    blended_score = (
        weight_baseline * value_core + weight_fundamental * fund.raw_score + rev_tilt + canada_tilt + ext_6_7_tilt
    )

    brake = should_engage_drawdown_brake(recent_daily_pnl_usd or [])
    final_score = apply_drawdown_brake(blended_score, brake_engaged=brake)
    ratio = clip_and_round_hedge(final_score)

    expected_shift = -0.18 * z * max(0.08, feat.vol_20d_usd * 2.0)
    p10, p50, p90 = make_price_bands(feat.spot_t1, feat.vol_20d_usd, expected_shift)

    rationale = (
        f"Value+weather blend ({int(weight_baseline*100)}% 60d value [0.35 anchor], "
        f"{int(weight_fundamental*100)}% storage/weather, 0.025x Open-Meteo+weather.gov rev tilt) + drawdown brake."
    )
    if canada_tilt > 0:
        rationale += f" Canada/AECO freeze-off tilt ACTIVE ({feat.yyc_min_temp_3d_f:.1f}°F YYC 3d min, +{canada_tilt*100:.0f}%)."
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
