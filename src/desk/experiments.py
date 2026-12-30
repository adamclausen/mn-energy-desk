"""Isolated Promotion Gate experiment runner -> reports/experiments/*.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from desk.backtest import BacktestResult, ModelMetrics, run_walk_forward_backtest
from desk.config import (
    EXPERIMENTS_DIR,
    PROMOTION_MAX_DD_REGRESSION,
    PROMOTION_MIN_SHARPE_DELTA,
    PROMOTION_REQUIRE_EX_OUTLIER_BEAT,
)
from desk.data.eia import StoragePoint
from desk.data.fred import SpotPricePoint
from desk.data.weather import WeatherDay
from desk.models.baseline import ModelPrediction, clip_and_round_hedge, make_price_bands
from desk.models.ensemble import predict_ensemble_vol_sized


@dataclass(frozen=True)
class ExperimentRecord:
    experiment_id: str
    title: str
    hypothesis: str
    tested_at_utc: str
    status: str  # PROMOTED | REJECTED | INCUBATING
    verdict_reason: str
    champion_name: str
    champion_sharpe: float
    candidate_sharpe: float
    champion_ex_outlier_sharpe: float
    candidate_ex_outlier_sharpe: float
    champion_max_dd_usd: float
    candidate_max_dd_usd: float
    champion_calmar: float
    candidate_calmar: float
    candidate_savings_usd: float
    outlier_month: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def evaluate_promotion_gate(champion: ModelMetrics, candidate: ModelMetrics) -> tuple[str, str]:
    """Check whether candidate clears the strict Promotion Gate vs. champion."""
    sharpe_gain = candidate.sharpe - champion.sharpe
    ex_out_gain = candidate.ex_outlier_sharpe - champion.ex_outlier_sharpe
    max_allowed_dd = champion.max_drawdown_usd * (1.0 + PROMOTION_MAX_DD_REGRESSION)

    if candidate.max_drawdown_usd > max_allowed_dd and champion.max_drawdown_usd > 0:
        return (
            "REJECTED",
            f"Max drawdown worsened from ${champion.max_drawdown_usd:,.0f} to ${candidate.max_drawdown_usd:,.0f} (exceeds 5% tolerance).",
        )
    if PROMOTION_REQUIRE_EX_OUTLIER_BEAT and ex_out_gain <= 0:
        return (
            "REJECTED",
            f"Failed ex-outlier check: without biggest month ({candidate.biggest_month}), Sharpe {candidate.ex_outlier_sharpe:.2f} did not beat champion {champion.ex_outlier_sharpe:.2f}.",
        )
    if sharpe_gain < PROMOTION_MIN_SHARPE_DELTA:
        return (
            "REJECTED",
            f"Sharpe delta {sharpe_gain:+.2f} is below required +{PROMOTION_MIN_SHARPE_DELTA:.2f} promotion bar.",
        )
    return (
        "PROMOTED",
        f"Cleared Promotion Gate: Sharpe {sharpe_gain:+.2f}, ex-outlier Sharpe {ex_out_gain:+.2f}, MaxDD within tolerance.",
    )


def run_initial_experiments(
    spot_history: list[SpotPricePoint],
    storage_history: list[StoragePoint],
    weather_history: list[WeatherDay],
    base_backtest: BacktestResult,
    *,
    out_dir: Path = EXPERIMENTS_DIR,
) -> list[ExperimentRecord]:
    """Run two illustrative offline experiments so research.html is populated from day one."""
    out_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    champ = base_backtest.metrics["ensemble_vol_sized"]

    def _always_50(_f, _hist) -> ModelPrediction:
        p10, p50, p90 = make_price_bands(_f.spot_t1, _f.vol_20d_usd, 0.0)
        return ModelPrediction("exp_const_50", 0.50, 0.50, p10, p50, p90, rationale="Constant 50% hedge policy.")

    def _unbraked_aggressive(_f, _hist) -> ModelPrediction:
        base = predict_ensemble_vol_sized(_f, [], weight_fundamental=0.88, weight_baseline=0.12)
        agg = clip_and_round_hedge(base.raw_score * 1.25)
        return ModelPrediction("exp_agg_no_brake", agg, base.raw_score * 1.25, base.p10_usd, base.p50_usd, base.p90_usd)

    def _equal_blend(_f, hist) -> ModelPrediction:
        return predict_ensemble_vol_sized(_f, hist, weight_fundamental=0.50, weight_baseline=0.50)

    exp_bt = run_walk_forward_backtest(
        spot_history,
        storage_history,
        weather_history,
        extra_models={
            "exp_const_50": ("Constant 50% Hedge", _always_50),
            "exp_agg_no_brake": ("Aggressive 88/12 (No Brake)", _unbraked_aggressive),
            "exp_equal_blend": ("50/50 Blend (Vol-Sized)", _equal_blend),
        },
    )

    specs = [
        (
            "exp_001_constant_50_hedge",
            "Constant 50% Mechanical Hedge",
            "Does a simple fixed 50% hedge every day match the adaptive ensemble after friction?",
            "exp_const_50",
        ),
        (
            "exp_002_aggressive_no_brake",
            "Aggressive 88/12 Tilt Without Drawdown Brake",
            "Does removing the drawdown brake and cranking leverage 1.25x improve risk-adjusted savings?",
            "exp_agg_no_brake",
        ),
        (
            "exp_003_equal_50_50_blend",
            "Equal 50/50 Fundamental + Seasonal Blend",
            "Does giving seasonal/trend the same weight as storage/weather smooth drawdowns?",
            "exp_equal_blend",
        ),
    ]

    records: list[ExperimentRecord] = []
    for exp_id, title, hypothesis, model_key in specs:
        cand = exp_bt.metrics[model_key]
        status, reason = evaluate_promotion_gate(champ, cand)
        rec = ExperimentRecord(
            experiment_id=exp_id,
            title=title,
            hypothesis=hypothesis,
            tested_at_utc=now,
            status=status,
            verdict_reason=reason,
            champion_name=champ.display_name,
            champion_sharpe=champ.sharpe,
            candidate_sharpe=cand.sharpe,
            champion_ex_outlier_sharpe=champ.ex_outlier_sharpe,
            candidate_ex_outlier_sharpe=cand.ex_outlier_sharpe,
            champion_max_dd_usd=champ.max_drawdown_usd,
            candidate_max_dd_usd=cand.max_drawdown_usd,
            champion_calmar=champ.calmar,
            candidate_calmar=cand.calmar,
            candidate_savings_usd=cand.total_savings_usd,
            outlier_month=cand.biggest_month,
        )
        (out_dir / f"{exp_id}.json").write_text(json.dumps(rec.to_dict(), indent=2), encoding="utf-8")
        records.append(rec)

    return records


def load_experiments(out_dir: Path = EXPERIMENTS_DIR) -> list[dict[str, object]]:
    if not out_dir.exists():
        return []
    out: list[dict[str, object]] = []
    for p in sorted(out_dir.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return out


def main() -> None:
    from desk.data.seed import generate_seed_dataset

    spot, storage, weather, _ = generate_seed_dataset()
    bt = run_walk_forward_backtest(spot, storage, weather)
    records = run_initial_experiments(spot, storage, weather, bt)
    for r in records:
        print(f"[{r.status}] {r.experiment_id}: {r.verdict_reason}")


if __name__ == "__main__":
    main()
