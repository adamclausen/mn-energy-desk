"""Tests for anti-leakage cutoffs, friction math, Promotion Gate, NNG classifier, and HTTP retries."""

from __future__ import annotations

import io
import unittest
from datetime import date, timedelta

from desk.backtest import ModelMetrics, score_hedge_day
from desk.data.eia import StoragePoint
from desk.data.fred import SpotPricePoint, parse_fred_csv
from desk.data.nng import classify_notice_text
from desk.data.seed import generate_seed_dataset
from desk.experiments import evaluate_promotion_gate
from desk.features import build_feature_row
from desk.http import fetch_text


class AntiLeakageTests(unittest.TestCase):
    def test_spot_and_storage_cutoffs_are_strict(self) -> None:
        spot, storage, weather, _ = generate_seed_dataset(
            start_date=date(2025, 1, 2), end_date=date(2025, 6, 30), seed=7
        )
        decision_date = spot[45].obs_date
        feat = build_feature_row(decision_date, spot, storage, weather)
        self.assertIsNotNone(feat)
        assert feat is not None
        # Spot feature must be strictly prior trading day
        self.assertLess(feat.spot_as_of_date, decision_date)
        # Storage report must have release_date <= decision_date (Thu 9:30 AM CT < 11:00 AM CT)
        if feat.storage_release_date is not None:
            self.assertLessEqual(feat.storage_release_date, decision_date)

        # Mutating future spot & future unreleased storage must NOT change today's feature row
        poisoned_spot = [
            SpotPricePoint(p.obs_date, 999.99 if p.obs_date >= decision_date else p.price_usd_mmbtu, p.source)
            for p in spot
        ]
        poisoned_storage = [
            StoragePoint(
                s.week_ending,
                s.release_date,
                9999.0 if s.release_date > decision_date else s.working_gas_bcf,
                s.net_change_bcf,
                s.five_yr_avg_bcf,
                s.source,
            )
            for s in storage
        ]
        feat_poisoned = build_feature_row(decision_date, poisoned_spot, poisoned_storage, weather)
        self.assertEqual(feat, feat_poisoned)

    def test_parse_fred_csv_skips_missing_dots(self) -> None:
        raw = "observation_date,DHHNGSP\n2026-01-02,3.15\n2026-01-03,.\n2026-01-05,3.40\n"
        pts = parse_fred_csv(raw)
        self.assertEqual(len(pts), 2)
        self.assertEqual(pts[0].obs_date, date(2026, 1, 2))
        self.assertEqual(pts[1].price_usd_mmbtu, 3.40)


class FrictionAndGateTests(unittest.TestCase):
    def test_friction_reduces_savings_on_turnover(self) -> None:
        net_usd, fric_usd, unit_cost = score_hedge_day(
            spot_t1=3.00,
            realized_fwd_avg=3.20,
            hedge_ratio=0.50,
            prev_hedge_ratio=0.0,
            load_mmbtu_per_day=1000.0,
            friction_usd_mmbtu=0.04,
        )
        # Gross savings: 0.50 * (3.20 - 3.00) * 1000 = $100
        # Friction: 0.50 * 1000 * $0.04 = $20
        self.assertAlmostEqual(fric_usd, 20.0)
        self.assertAlmostEqual(net_usd, 80.0)
        self.assertAlmostEqual(unit_cost, 3.12)

    def test_promotion_gate_blocks_outlier_only_winner(self) -> None:
        base = ModelMetrics(
            model_name="champ",
            display_name="Champ",
            days=250,
            total_savings_usd=5000.0,
            avg_hedge_ratio=0.45,
            sharpe=0.70,
            max_drawdown_usd=2000.0,
            calmar=2.5,
            win_rate=0.54,
            biggest_month="2025-01",
            biggest_month_usd=1200.0,
            ex_outlier_savings_usd=3800.0,
            ex_outlier_sharpe=0.55,
            cost_vol_reduction_pct=12.0,
            brake_days=2,
            friction_paid_usd=400.0,
        )
        lucky = ModelMetrics(
            model_name="lucky",
            display_name="Lucky",
            days=250,
            total_savings_usd=7000.0,
            avg_hedge_ratio=0.60,
            sharpe=0.90,
            max_drawdown_usd=2050.0,
            calmar=3.4,
            win_rate=0.52,
            biggest_month="2025-01",
            biggest_month_usd=4500.0,
            ex_outlier_savings_usd=2500.0,
            ex_outlier_sharpe=0.40,  # Worse without outlier month!
            cost_vol_reduction_pct=9.0,
            brake_days=0,
            friction_paid_usd=600.0,
        )
        status, reason = evaluate_promotion_gate(base, lucky)
        self.assertEqual(status, "REJECTED")
        self.assertIn("ex-outlier", reason.lower())


class RiskBriefAndHttpTests(unittest.TestCase):
    def test_nng_classifier(self) -> None:
        self.assertEqual(classify_notice_text("Critical OFO issued effective tomorrow")[0], "RED")
        self.assertEqual(classify_notice_text("Scheduled compressor maintenance")[0], "AMBER")
        self.assertEqual(classify_notice_text("Normal pipeline operations")[0], "GREEN")

    def test_http_retry_succeeds_after_transient_error(self) -> None:
        attempts = {"count": 0}
        sleeps: list[float] = []

        class FakeResp(io.BytesIO):
            def __enter__(self) -> "FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                self.close()

        def fake_open(_req: object, timeout: int = 0) -> FakeResp:
            assert timeout == 60
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise TimeoutError("transient blip")
            return FakeResp(b"ok")

        result = fetch_text("https://example.com", opener=fake_open, sleep_fn=sleeps.append)
        self.assertEqual(result, "ok")
        self.assertEqual(attempts["count"], 3)
        self.assertEqual(sleeps, [2.0, 4.0])


if __name__ == "__main__":
    unittest.main()
