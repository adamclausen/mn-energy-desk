"""Forward-only walk-forward backtest engine with realistic friction & outlier-month check."""

from __future__ import annotations

import json
import math
import statistics
from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import Callable

from desk.config import (
    FRICTION_USD_PER_MMBTU,
    HORIZON_TRADING_DAYS,
    MIN_TRAIN_DAYS,
    REFERENCE_LOAD_MMBTU_PER_DAY,
    REPORTS_DIR,
)
from desk.data.eia import StoragePoint
from desk.data.fred import SpotPricePoint
from desk.data.weather import WeatherDay
from desk.features import FeatureRow, build_feature_table
from desk.models.baseline import ModelPrediction, predict_baseline_seasonal, predict_spot_benchmark
from desk.models.ensemble import predict_ensemble_vol_sized
from desk.models.fundamental import predict_storage_weather


@dataclass(frozen=True)
class ModelMetrics:
    model_name: str
    display_name: str
    days: int
    total_savings_usd: float
    avg_hedge_ratio: float
    sharpe: float
    max_drawdown_usd: float
    calmar: float
    win_rate: float
    biggest_month: str
    biggest_month_usd: float
    ex_outlier_savings_usd: float
    ex_outlier_sharpe: float
    cost_vol_reduction_pct: float
    brake_days: int
    friction_paid_usd: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class BacktestResult:
    start_date: str
    end_date: str
    friction_usd_mmbtu: float
    load_mmbtu_per_day: float
    horizon_days: int
    metrics: dict[str, ModelMetrics]
    equity_curve: list[dict[str, object]]  # Daily cumulative savings ($) per model
    monthly_pnl: dict[str, dict[str, float]]  # model -> YYYY-MM -> savings ($)

    def to_dict(self) -> dict[str, object]:
        return {
            "start_date": self.start_date,
            "end_date": self.end_date,
            "friction_usd_mmbtu": self.friction_usd_mmbtu,
            "load_mmbtu_per_day": self.load_mmbtu_per_day,
            "horizon_days": self.horizon_days,
            "metrics": {k: v.to_dict() for k, v in self.metrics.items()},
            "equity_curve": self.equity_curve,
            "monthly_pnl": self.monthly_pnl,
        }


def _compute_sharpe(daily_returns: list[float]) -> float:
    if len(daily_returns) < 2:
        return 0.0
    sd = statistics.pstdev(daily_returns)
    if sd <= 1e-9:
        return 0.0
    mean = sum(daily_returns) / len(daily_returns)
    # Annualized Sharpe (252 trading days)
    return (mean / sd) * math.sqrt(252.0)


def _compute_max_drawdown(daily_returns: list[float]) -> float:
    cum = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in daily_returns:
        cum += r
        if cum > peak:
            peak = cum
        dd = peak - cum
        if dd > max_dd:
            max_dd = dd
    return max_dd


def score_hedge_day(
    *,
    spot_t1: float,
    realized_fwd_avg: float,
    hedge_ratio: float,
    prev_hedge_ratio: float,
    load_mmbtu_per_day: float = REFERENCE_LOAD_MMBTU_PER_DAY,
    friction_usd_mmbtu: float = FRICTION_USD_PER_MMBTU,
) -> tuple[float, float, float]:
    """Compute daily paper savings vs. buying 100% spot, net of conservative friction.

    Returns: (net_savings_usd, friction_usd, hedged_unit_cost_usd_mmbtu)
    """
    # If we lock in hedge_ratio at spot_t1 (benchmark), savings per MMBtu vs. waiting for realized_fwd_avg:
    gross_savings_per_mmbtu = hedge_ratio * (realized_fwd_avg - spot_t1)
    # Pay friction on incremental hedge volume adjusted each day (realistic turnover cost)
    traded_ratio = abs(hedge_ratio - prev_hedge_ratio)
    friction_usd = traded_ratio * load_mmbtu_per_day * friction_usd_mmbtu
    net_savings_usd = gross_savings_per_mmbtu * load_mmbtu_per_day - friction_usd
    unit_cost = hedge_ratio * spot_t1 + (1.0 - hedge_ratio) * realized_fwd_avg + (traded_ratio * friction_usd_mmbtu)
    return net_savings_usd, friction_usd, unit_cost


def _summarize_model(
    model_name: str,
    display_name: str,
    dates: list[date],
    daily_pnl: list[float],
    hedges: list[float],
    unit_costs: list[float],
    spot_costs: list[float],
    friction_total: float,
    brake_days: int,
) -> tuple[ModelMetrics, dict[str, float]]:
    monthly: dict[str, float] = {}
    monthly_series: dict[str, list[float]] = {}
    for d, pnl in zip(dates, daily_pnl):
        ym = d.strftime("%Y-%m")
        monthly[ym] = round(monthly.get(ym, 0.0) + pnl, 2)
        monthly_series.setdefault(ym, []).append(pnl)

    if monthly:
        biggest_month, biggest_val = max(monthly.items(), key=lambda kv: kv[1])
    else:
        biggest_month, biggest_val = "n/a", 0.0

    ex_outlier_pnl = [p for d, p in zip(dates, daily_pnl) if d.strftime("%Y-%m") != biggest_month]
    ex_outlier_savings = sum(ex_outlier_pnl)
    ex_outlier_sharpe = _compute_sharpe(ex_outlier_pnl)

    total_savings = sum(daily_pnl)
    sharpe = _compute_sharpe(daily_pnl)
    max_dd = _compute_max_drawdown(daily_pnl)
    years = max(len(daily_pnl) / 252.0, 0.25)
    ann_savings = total_savings / years
    calmar = ann_savings / max_dd if max_dd > 1.0 else (0.0 if abs(ann_savings) < 1e-6 else 5.0)
    win_rate = sum(1 for p in daily_pnl if p > 0) / max(1, len(daily_pnl))

    spot_vol = statistics.pstdev(spot_costs) if len(spot_costs) >= 2 else 1.0
    model_vol = statistics.pstdev(unit_costs) if len(unit_costs) >= 2 else spot_vol
    vol_red = (1.0 - (model_vol / max(spot_vol, 1e-6))) * 100.0

    metrics = ModelMetrics(
        model_name=model_name,
        display_name=display_name,
        days=len(daily_pnl),
        total_savings_usd=round(total_savings, 2),
        avg_hedge_ratio=round(sum(hedges) / max(1, len(hedges)), 3),
        sharpe=round(sharpe, 2),
        max_drawdown_usd=round(max_dd, 2),
        calmar=round(calmar, 2),
        win_rate=round(win_rate, 3),
        biggest_month=biggest_month,
        biggest_month_usd=round(biggest_val, 2),
        ex_outlier_savings_usd=round(ex_outlier_savings, 2),
        ex_outlier_sharpe=round(ex_outlier_sharpe, 2),
        cost_vol_reduction_pct=round(vol_red, 1),
        brake_days=brake_days,
        friction_paid_usd=round(friction_total, 2),
    )
    return metrics, monthly


def run_walk_forward_backtest(
    spot_history: list[SpotPricePoint],
    storage_history: list[StoragePoint],
    weather_history: list[WeatherDay],
    *,
    friction_usd_mmbtu: float = FRICTION_USD_PER_MMBTU,
    load_mmbtu_per_day: float = REFERENCE_LOAD_MMBTU_PER_DAY,
    horizon_days: int = HORIZON_TRADING_DAYS,
    weather_revisions: dict[date, float] | None = None,
    yyc_min_temps: dict[date, float] | None = None,
    ext_hdd_6_7d: dict[date, float] | None = None,
    extra_models: dict[str, tuple[str, Callable[[FeatureRow, list[float]], ModelPrediction]]] | None = None,
) -> BacktestResult:
    """Execute a strictly forward-only walk-forward backtest across the model stack."""
    spot_by_date = {p.obs_date: p.price_usd_mmbtu for p in spot_history}
    spot_dates = [p.obs_date for p in spot_history]
    date_to_idx = {d: i for i, d in enumerate(spot_dates)}

    features = build_feature_table(spot_history, storage_history, weather_history)
    if weather_revisions or yyc_min_temps or ext_hdd_6_7d:
        features = [
            replace(
                row,
                weather_hdd_revision_1d=round((weather_revisions or {}).get(row.decision_date, 0.0), 2),
                yyc_min_temp_3d_f=round((yyc_min_temps or {}).get(row.decision_date, 40.0), 2),
                ext_hdd_anom_6_7d=round((ext_hdd_6_7d or {}).get(row.decision_date, 0.0), 2),
            )
            for row in features
        ]
    # Only start scoring after MIN_TRAIN_DAYS warmup and when full forward horizon exists
    eval_rows: list[tuple[FeatureRow, float]] = []
    for row in features:
        idx = date_to_idx.get(row.decision_date)
        if idx is None or idx < MIN_TRAIN_DAYS:
            continue
        if idx + horizon_days > len(spot_dates):
            continue
        fwd_prices = [spot_by_date[spot_dates[idx + k]] for k in range(horizon_days)]
        realized_fwd_avg = sum(fwd_prices) / len(fwd_prices)
        eval_rows.append((row, realized_fwd_avg))

    model_specs: dict[str, tuple[str, Callable[[FeatureRow, list[float]], ModelPrediction]]] = {
        "spot_benchmark": ("Buy Spot (0%)", lambda f, hist: predict_spot_benchmark(f)),
        "baseline_seasonal": ("Baseline: Seasonal + Trend", lambda f, hist: predict_baseline_seasonal(f)),
        "challenger_storage_weather": ("Challenger: Storage + Weather", lambda f, hist: predict_storage_weather(f)),
        "ensemble_vol_sized": ("Champion: Blended + Vol-Sized", lambda f, hist: predict_ensemble_vol_sized(f, hist)),
    }
    if extra_models:
        model_specs.update(extra_models)

    daily_pnl: dict[str, list[float]] = {k: [] for k in model_specs}
    hedges: dict[str, list[float]] = {k: [] for k in model_specs}
    unit_costs: dict[str, list[float]] = {k: [] for k in model_specs}
    prev_hedge: dict[str, float] = {k: 0.0 for k in model_specs}
    friction_totals: dict[str, float] = {k: 0.0 for k in model_specs}
    brake_counts: dict[str, int] = {k: 0 for k in model_specs}
    eval_dates: list[date] = []
    spot_costs: list[float] = []
    equity_curve: list[dict[str, object]] = []
    cum_pnl: dict[str, float] = {k: 0.0 for k in model_specs}

    for row, realized_fwd_avg in eval_rows:
        eval_dates.append(row.decision_date)
        spot_costs.append(realized_fwd_avg)
        point: dict[str, object] = {"date": row.decision_date.isoformat(), "spot": round(realized_fwd_avg, 3)}
        for key, (_label, fn) in model_specs.items():
            pred = fn(row, daily_pnl[key])
            net_usd, fric_usd, u_cost = score_hedge_day(
                spot_t1=row.spot_t1,
                realized_fwd_avg=realized_fwd_avg,
                hedge_ratio=pred.hedge_ratio,
                prev_hedge_ratio=prev_hedge[key],
                load_mmbtu_per_day=load_mmbtu_per_day,
                friction_usd_mmbtu=friction_usd_mmbtu,
            )
            daily_pnl[key].append(net_usd)
            hedges[key].append(pred.hedge_ratio)
            unit_costs[key].append(u_cost)
            prev_hedge[key] = pred.hedge_ratio
            friction_totals[key] += fric_usd
            if pred.brake_engaged:
                brake_counts[key] += 1
            cum_pnl[key] += net_usd
            point[key] = round(cum_pnl[key], 2)
        equity_curve.append(point)

    metrics: dict[str, ModelMetrics] = {}
    monthly_pnl: dict[str, dict[str, float]] = {}
    for key, (label, _fn) in model_specs.items():
        m, mo = _summarize_model(
            model_name=key,
            display_name=label,
            dates=eval_dates,
            daily_pnl=daily_pnl[key],
            hedges=hedges[key],
            unit_costs=unit_costs[key],
            spot_costs=spot_costs,
            friction_total=friction_totals[key],
            brake_days=brake_counts[key],
        )
        metrics[key] = m
        monthly_pnl[key] = mo

    start_s = eval_dates[0].isoformat() if eval_dates else ""
    end_s = eval_dates[-1].isoformat() if eval_dates else ""
    return BacktestResult(
        start_date=start_s,
        end_date=end_s,
        friction_usd_mmbtu=friction_usd_mmbtu,
        load_mmbtu_per_day=load_mmbtu_per_day,
        horizon_days=horizon_days,
        metrics=metrics,
        equity_curve=equity_curve,
        monthly_pnl=monthly_pnl,
    )


def save_backtest(result: BacktestResult, filename: str = "latest_backtest.json") -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / filename
    out_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")


def main() -> None:
    from desk.data.seed import generate_seed_dataset

    spot, storage, weather, _ = generate_seed_dataset()
    res = run_walk_forward_backtest(spot, storage, weather)
    save_backtest(res)
    print(f"Walk-forward backtest complete ({res.start_date} to {res.end_date})")
    for m in res.metrics.values():
        print(
            f"  {m.display_name:<32} | Savings: ${m.total_savings_usd:>10,.0f} | "
            f"Sharpe: {m.sharpe:>5.2f} | Ex-Outlier Sharpe: {m.ex_outlier_sharpe:>5.2f} | MaxDD: ${m.max_drawdown_usd:>8,.0f}"
        )


if __name__ == "__main__":
    main()
