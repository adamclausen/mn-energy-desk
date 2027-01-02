"""Daily pipeline orchestrator: fetch/seed -> snapshot -> score -> ledger -> rebuild dashboard."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from desk.backtest import BacktestResult, run_walk_forward_backtest, save_backtest
from desk.config import (
    DATA_DIR,
    DECISION_CUTOFF_CT,
    FRICTION_USD_PER_MMBTU,
    LEDGER_DIR,
    REFERENCE_LOAD_MMBTU_PER_DAY,
    SNAPSHOTS_DIR,
)
from desk.data.eia import StoragePoint, fetch_eia_storage
from desk.data.fred import SpotPricePoint, fetch_henry_hub_spot
from desk.data.nng import RiskBrief, fetch_nng_risk_brief
from desk.data.seed import generate_seed_dataset
from desk.data.weather import WeatherDay, compute_hdd_cdd, fetch_midwest_forecast, fetch_yyc_recent_min_temp_3d, seasonal_normal_hdd
from desk.experiments import load_experiments, run_initial_experiments
from desk.features import FeatureRow, build_feature_row
from desk.models.baseline import predict_baseline_seasonal, predict_spot_benchmark
from desk.models.ensemble import predict_ensemble_vol_sized
from desk.models.fundamental import predict_storage_weather

logger = logging.getLogger(__name__)


def _load_or_fetch_feeds(
    *, offline_seed: bool
) -> tuple[list[SpotPricePoint], list[StoragePoint], list[WeatherDay], RiskBrief, dict[str, str]]:
    """Fetch live public feeds where possible; fall back cleanly when offline or missing keys."""
    seed_spot, seed_storage, seed_weather, seed_brief = generate_seed_dataset()
    sources = {
        "spot": "seeded",
        "storage": "seeded",
        "weather": "seeded",
        "risk_brief": "seeded",
    }
    if offline_seed:
        return seed_spot, seed_storage, seed_weather, seed_brief, sources

    spot = seed_spot
    try:
        spot = fetch_henry_hub_spot()
        sources["spot"] = "live (FRED DHHNGSP)"
        logger.info("FRED DHHNGSP loaded: %d rows (latest %s @ $%.2f)", len(spot), spot[-1].obs_date, spot[-1].price_usd_mmbtu)
    except Exception as exc:  # noqa: BLE001
        logger.warning("FRED unavailable, using seeded spot history: %s", exc)

    storage = seed_storage
    try:
        storage = fetch_eia_storage()
        sources["storage"] = "live (EIA API v2)"
        logger.info("EIA storage loaded: %d weeks (latest %s @ %.0f Bcf)", len(storage), storage[-1].week_ending, storage[-1].working_gas_bcf)
    except Exception as exc:  # noqa: BLE001
        logger.info("EIA storage unavailable (%s); using seeded/neutral fallback", exc)

    weather = seed_weather
    archive_path = DATA_DIR / "cache" / "weather_archive_2021_2026.json"
    archive_days: list[WeatherDay] = []
    if archive_path.exists():
        try:
            raw_arch = json.loads(archive_path.read_text(encoding="utf-8"))
            for r in raw_arch:
                d = date.fromisoformat(str(r["date"]))
                t_mean = float(r["temp_mean_f"])
                hdd, cdd = compute_hdd_cdd(t_mean)
                norm = seasonal_normal_hdd(d)
                archive_days.append(WeatherDay(d, t_mean, hdd, cdd, norm, round(hdd - norm, 2), False, "open-meteo-archive"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read weather archive cache: %s", exc)
    try:
        live_w = fetch_midwest_forecast()
        base_w = archive_days if archive_days else seed_weather
        live_dates = {w.obs_date for w in live_w}
        merged = [w for w in base_w if w.obs_date not in live_dates] + live_w
        merged.sort(key=lambda w: w.obs_date)
        weather = merged
        sources["weather"] = "live (Open-Meteo + archive)" if archive_days else "live (Open-Meteo)"
        logger.info("Open-Meteo weather loaded: %d live days (+ %d archive days)", len(live_w), len(archive_days))
    except Exception as exc:  # noqa: BLE001
        if archive_days:
            weather = archive_days
            sources["weather"] = "cached (Open-Meteo archive)"
        logger.warning("Open-Meteo unavailable, using %s weather: %s", "archive" if archive_days else "seeded", exc)

    brief = fetch_nng_risk_brief()
    sources["risk_brief"] = "live (NNG public notices)" if brief.feed_ok else "fallback (NNG unreachable)"
    logger.info("NNG risk brief: %s (%s)", brief.status, sources["risk_brief"])
    return spot, storage, weather, brief, sources


def _compute_weather_revision(decision_date: date, today_fwd_hdd_anom: float, out_dir: Path = SNAPSHOTS_DIR) -> float:
    """Compare today's 5d HDD forecast anomaly against the most recent prior archived snapshot."""
    if not out_dir.exists():
        return 0.0
    prior_snaps = sorted(
        p for p in out_dir.glob("*.json") if p.stem < decision_date.isoformat()
    )
    if not prior_snaps:
        return 0.0
    try:
        prev_payload = json.loads(prior_snaps[-1].read_text(encoding="utf-8"))
        prev_anom = float(prev_payload.get("features", {}).get("fwd_hdd_anom_5d", today_fwd_hdd_anom))
        return round(today_fwd_hdd_anom - prev_anom, 2)
    except (json.JSONDecodeError, TypeError, ValueError):
        return 0.0


def _compute_midwest_storage_pct(decision_date: date) -> float:
    """Fetch EIA Midwest regional (R32) working gas % vs trailing 5-yr norm, if EIA_API_KEY is set."""
    try:
        mw_storage = fetch_eia_storage(duoarea="R32")
        avail = [s for s in mw_storage if s.release_date <= decision_date]
        if not avail:
            return 0.0
        latest = max(avail, key=lambda s: s.release_date)
        return round((latest.working_gas_bcf - latest.five_yr_avg_bcf) / max(latest.five_yr_avg_bcf, 1.0), 5)
    except Exception as exc:  # noqa: BLE001
        logger.info("EIA Midwest (R32) storage unavailable (%s); leaving at 0.0", exc)
        return 0.0


def _write_snapshot(
    decision_date: date,
    feat: FeatureRow,
    brief: RiskBrief,
    sources: dict[str, str],
    out_dir: Path = SNAPSHOTS_DIR,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    snap_path = out_dir / f"{decision_date.isoformat()}.json"
    payload = {
        "decision_date": decision_date.isoformat(),
        "cutoff_ct": DECISION_CUTOFF_CT,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": sources,
        "features": feat.to_dict(),
        "risk_brief": brief.to_dict(),
    }
    snap_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return snap_path


def _build_cockpit_charts(
    spot: list[SpotPricePoint],
    storage: list[StoragePoint],
    weather: list[WeatherDay],
    decision_date: date,
) -> dict[str, list[dict[str, object]]]:
    """Build lightweight chart series for the 4 Cockpit input panels."""
    import statistics

    # 1. Henry Hub last 90 trading days + 60d mean & +/- 1 sigma value band
    prices = [p.price_usd_mmbtu for p in spot]
    spot_band: list[dict[str, object]] = []
    start_i = max(0, len(spot) - 90)
    for i in range(start_i, len(spot)):
        w60 = prices[max(0, i - 59) : i + 1]
        m60 = sum(w60) / len(w60)
        sd60 = statistics.pstdev(w60) if len(w60) >= 2 else 0.0
        spot_band.append(
            {
                "date": spot[i].obs_date.isoformat(),
                "price": round(prices[i], 3),
                "mean60": round(m60, 3),
                "upper": round(m60 + sd60, 3),
                "lower": round(max(0.5, m60 - sd60), 3),
            }
        )

    # 2. EIA storage last 52 weeks vs 5-yr norm
    stor_band = [
        {"date": s.week_ending.isoformat(), "level": s.working_gas_bcf, "avg5": s.five_yr_avg_bcf}
        for s in storage[-52:]
    ]

    # 3. Next 14-day Midwest HDD outlook vs seasonal normal
    hdd_14d = [
        {"date": w.obs_date.isoformat(), "hdd": w.hdd, "normal": w.hdd_normal}
        for w in weather
        if decision_date <= w.obs_date <= decision_date + timedelta(days=14)
    ]

    # 4. Calgary (YYC) trailing 21 days from upstream cache
    yyc_series: list[dict[str, object]] = []
    up_path = DATA_DIR / "cache" / "upstream_weather_2024_2026.json"
    if up_path.exists():
        try:
            raw_up = json.loads(up_path.read_text(encoding="utf-8"))
            for ds in sorted(raw_up)[-21:]:
                if isinstance(raw_up.get(ds), dict) and "YYC" in raw_up[ds]:
                    yyc_series.append({"date": ds, "temp_f": round(float(raw_up[ds]["YYC"]), 1)})
        except Exception:  # noqa: BLE001
            pass

    return {"spot_band": spot_band, "storage": stor_band, "hdd_14d": hdd_14d, "yyc": yyc_series}


def _update_ledger(
    decision_date: date,
    feat: FeatureRow,
    calls: dict[str, dict[str, object]],
    brief: RiskBrief,
    sources: dict[str, str],
    out_dir: Path = LEDGER_DIR,
) -> list[dict[str, object]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / "paper_ledger.json"
    rows: list[dict[str, object]] = []
    if ledger_path.exists():
        try:
            rows = json.loads(ledger_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            rows = []

    champ = calls["ensemble_vol_sized"]
    entry = {
        "decision_date": decision_date.isoformat(),
        "spot_t1": feat.spot_t1,
        "champion_hedge_ratio": champ["hedge_ratio"],
        "champion_p10": champ["p10_usd"],
        "champion_p50": champ["p50_usd"],
        "champion_p90": champ["p90_usd"],
        "brake_engaged": champ["brake_engaged"],
        "risk_status": brief.status,
        "fwd_hdd_anom_5d": feat.fwd_hdd_anom_5d,
        "storage_vs_5yr_pct": feat.storage_vs_5yr_pct,
        "data_mode": "seeded" if all("seeded" in v for v in sources.values()) else "mixed/live",
    }

    rows = [r for r in rows if r.get("decision_date") != entry["decision_date"]]
    rows.append(entry)
    rows.sort(key=lambda r: str(r.get("decision_date", "")))
    ledger_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def run_pipeline(*, offline_seed: bool = False, write_overview: bool = False) -> dict[str, object]:
    """Run the full daily desk pipeline and rebuild live dashboard HTML pages."""
    from desk.dashboard.render import build_all_pages

    spot, storage, weather, brief, sources = _load_or_fetch_feeds(offline_seed=offline_seed)
    decision_date = spot[-1].obs_date

    # Walk-forward backtest aligned across ALL models to 2024-03-01+ (real FRED + archive + vintage forecasts)
    prev_runs_path = DATA_DIR / "cache" / "msp_previous_runs_2024_2026.json"
    weather_revs: dict[date, float] = {}
    if prev_runs_path.exists():
        try:
            raw_prev = json.loads(prev_runs_path.read_text(encoding="utf-8"))
            for d_str, rec in raw_prev.items():
                if isinstance(rec, dict) and "p3" in rec and "p1" in rec:
                    weather_revs[date.fromisoformat(d_str)] = round(float(rec["p3"]) - float(rec["p1"]), 2)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read vintage forecast cache: %s", exc)

    # Load Calgary (YYC) upstream supply-freeze history for aligned 2024-2026 backtest
    upstream_path = DATA_DIR / "cache" / "upstream_weather_2024_2026.json"
    yyc_min_temps: dict[date, float] = {}
    if upstream_path.exists():
        try:
            raw_up = json.loads(upstream_path.read_text(encoding="utf-8"))
            sorted_ds = sorted(d for d in raw_up if isinstance(raw_up.get(d), dict) and "YYC" in raw_up[d])
            yyc_by_d = {date.fromisoformat(d): float(raw_up[d]["YYC"]) for d in sorted_ds}
            for d in yyc_by_d:
                past_3 = [yyc_by_d[d - timedelta(days=k)] for k in range(1, 4) if (d - timedelta(days=k)) in yyc_by_d]
                if past_3:
                    yyc_min_temps[d] = round(min(past_3), 2)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read upstream YYC cache: %s", exc)

    # Load real vintage day 6-7 ahead HDD forecast anomalies for aligned 2024-2026 backtest
    d67_path = DATA_DIR / "cache" / "msp_previous_runs_d6_d7_2024_2026.json"
    ext_hdd_6_7d: dict[date, float] = {}
    if d67_path.exists():
        try:
            raw_d67 = json.loads(d67_path.read_text(encoding="utf-8"))
            p6_map = {d: float(r["p6"]) for d, r in raw_d67.items() if isinstance(r, dict) and "p6" in r}
            p7_map = {d: float(r["p7"]) for d, r in raw_d67.items() if isinstance(r, dict) and "p7" in r}
            for pt in spot:
                d = pt.obs_date
                vals: list[float] = []
                for k, mp in ((6, p6_map), (7, p7_map)):
                    td = d + timedelta(days=k)
                    t_fcst = mp.get(td.isoformat())
                    if t_fcst is not None:
                        hdd_v, _ = compute_hdd_cdd(t_fcst)
                        vals.append(hdd_v - seasonal_normal_hdd(td))
                if vals:
                    ext_hdd_6_7d[d] = round(sum(vals) / len(vals), 2)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read vintage day 6-7 forecast cache: %s", exc)

    bt_spot = [p for p in spot if p.obs_date >= date(2024, 1, 1)]
    if len(bt_spot) < 120:
        bt_spot = spot
    bt: BacktestResult = run_walk_forward_backtest(
        bt_spot,
        storage,
        weather,
        weather_revisions=weather_revs or None,
        yyc_min_temps=yyc_min_temps or None,
        ext_hdd_6_7d=ext_hdd_6_7d or None,
    )
    save_backtest(bt)

    # Ensure isolated Promotion Gate experiment log exists
    experiments = load_experiments()
    if not experiments:
        run_initial_experiments(spot, storage, weather, bt)
        experiments = load_experiments()

    # Build strict point-in-time feature row for latest decision date
    # (for latest row, allow using the most recent settled spot as spot_t1 by shifting +1 day if needed)
    feat = build_feature_row(decision_date, spot, storage, weather)
    if feat is None:
        raise RuntimeError("Insufficient spot history to build latest decision features")

    # Populate nuanced live trader features
    mw_pct = 0.0 if offline_seed else _compute_midwest_storage_pct(decision_date)
    w_rev = _compute_weather_revision(decision_date, feat.fwd_hdd_anom_5d)
    yyc_min = 40.0
    if not offline_seed:
        try:
            yyc_min = fetch_yyc_recent_min_temp_3d()
            logger.info("Calgary (YYC) 3d min temp: %.1f F", yyc_min)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Calgary (YYC) fetch unavailable (%s); defaulting to 40.0 F", exc)
    # Compute live 6-7d ahead HDD anomaly directly from our 14-day blended forecast
    w_by_date = {w.obs_date: w for w in weather}
    live_67 = [w_by_date[decision_date + timedelta(days=k)].hdd_anomaly for k in (6, 7) if (decision_date + timedelta(days=k)) in w_by_date]
    live_ext_67 = round(sum(live_67) / len(live_67), 2) if live_67 else 0.0
    feat = replace(
        feat,
        midwest_storage_vs_5yr_pct=mw_pct,
        weather_hdd_revision_1d=w_rev,
        yyc_min_temp_3d_f=yyc_min,
        ext_hdd_anom_6_7d=live_ext_67,
    )

    # Compute live calls across the model stack
    recent_pnl = [0.0]
    preds = {
        "spot_benchmark": predict_spot_benchmark(feat),
        "baseline_seasonal": predict_baseline_seasonal(feat),
        "challenger_storage_weather": predict_storage_weather(feat),
        "ensemble_vol_sized": predict_ensemble_vol_sized(feat, recent_pnl),
    }
    calls = {k: asdict(v) for k, v in preds.items()}

    _write_snapshot(decision_date, feat, brief, sources)
    ledger_rows = _update_ledger(decision_date, feat, calls, brief, sources)

    # Auto-settle any live ledger rows whose 5-trading-day forward window has now printed on FRED
    spot_dates = [p.obs_date for p in spot]
    spot_by_date = {p.obs_date: p.price_usd_mmbtu for p in spot}
    date_to_idx = {d: i for i, d in enumerate(spot_dates)}
    prev_h = 0.0
    for r in ledger_rows:
        dd_str = str(r.get("decision_date", ""))
        try:
            dd = date.fromisoformat(dd_str)
        except ValueError:
            continue
        cur_h = float(r.get("champion_hedge_ratio", 0.0))  # type: ignore[arg-type]
        idx = date_to_idx.get(dd)
        if idx is not None and idx + 5 <= len(spot_dates):
            fwd_avg = sum(spot_by_date[spot_dates[idx + k]] for k in range(5)) / 5.0
            from desk.backtest import score_hedge_day

            net_usd, fric_usd, _ = score_hedge_day(
                spot_t1=float(r.get("spot_t1", spot_by_date[dd])),  # type: ignore[arg-type]
                realized_fwd_avg=fwd_avg,
                hedge_ratio=cur_h,
                prev_hedge_ratio=prev_h,
                load_mmbtu_per_day=REFERENCE_LOAD_MMBTU_PER_DAY,
                friction_usd_mmbtu=FRICTION_USD_PER_MMBTU,
            )
            r["settled"] = True
            r["realized_5d_avg"] = round(fwd_avg, 3)
            r["live_pnl_usd"] = round(net_usd, 2)
            r["live_friction_usd"] = round(fric_usd, 2)
        else:
            r["settled"] = False
            r["realized_5d_avg"] = None
            r["live_pnl_usd"] = None
        prev_h = cur_h
    (LEDGER_DIR / "paper_ledger.json").write_text(json.dumps(ledger_rows, indent=2), encoding="utf-8")

    charts = _build_cockpit_charts(spot, storage, weather, decision_date)
    charts_path = DATA_DIR / "cache" / "cockpit_charts.json"
    charts_path.parent.mkdir(parents=True, exist_ok=True)
    charts_path.write_text(json.dumps(charts, indent=2), encoding="utf-8")

    state = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "decision_date": decision_date.isoformat(),
        "cutoff_ct": DECISION_CUTOFF_CT,
        "load_mmbtu_per_day": REFERENCE_LOAD_MMBTU_PER_DAY,
        "friction_usd_mmbtu": FRICTION_USD_PER_MMBTU,
        "sources": sources,
        "features": feat.to_dict(),
        "calls": calls,
        "risk_brief": brief.to_dict(),
        "backtest": bt.to_dict(),
        "experiments": experiments,
        "ledger": ledger_rows,
        "charts": charts,
    }

    build_all_pages(state, write_overview=write_overview)
    return state


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Run the mn-energy-desk daily pipeline.")
    parser.add_argument(
        "--offline-seed",
        action="store_true",
        help="Use deterministic offline seed data (no network or API keys required).",
    )
    parser.add_argument(
        "--write-overview",
        action="store_true",
        help="Also write static docs/overview.html (kept off during daily cron runs).",
    )
    args = parser.parse_args()
    state = run_pipeline(offline_seed=args.offline_seed, write_overview=args.write_overview)
    champ = state["calls"]["ensemble_vol_sized"]  # type: ignore[index]
    print(
        f"Desk updated for {state['decision_date']} | Champion Hedge: {champ['hedge_ratio']*100:.0f}% | "
        f"P10/P50/P90: ${champ['p10_usd']:.2f} / ${champ['p50_usd']:.2f} / ${champ['p90_usd']:.2f} | "
        f"Risk: {state['risk_brief']['status']}"  # type: ignore[index]
    )


if __name__ == "__main__":
    main()
