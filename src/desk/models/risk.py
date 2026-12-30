"""Risk controls: volatility sizing and rolling drawdown brake."""

from __future__ import annotations

from desk.config import (
    DRAWDOWN_BRAKE_FLOOR_HEDGE,
    DRAWDOWN_BRAKE_LOOKBACK_DAYS,
    DRAWDOWN_BRAKE_TRIGGER_USD,
    TARGET_DAILY_VOL_USD,
)


def apply_vol_sizing(target_hedge: float, vol_20d_usd: float, *, neutral_anchor: float = 0.35) -> float:
    """Scale active hedge tilt away from neutral_anchor based on realized volatility.

    When volatility spikes above TARGET_DAILY_VOL_USD, pull extreme bets gently
    toward neutral_anchor so the desk doesn't over-commit during whipsaw regimes.
    """
    vol = max(vol_20d_usd, 0.02)
    scale = min(1.15, max(0.45, TARGET_DAILY_VOL_USD / vol))
    return neutral_anchor + (target_hedge - neutral_anchor) * scale


def should_engage_drawdown_brake(
    recent_daily_pnl_usd: list[float],
    *,
    lookback: int = DRAWDOWN_BRAKE_LOOKBACK_DAYS,
    trigger_loss_usd: float = DRAWDOWN_BRAKE_TRIGGER_USD,
) -> bool:
    """Return True if rolling paper P&L vs. buying spot has breached the brake limit."""
    if not recent_daily_pnl_usd:
        return False
    window = recent_daily_pnl_usd[-lookback:]
    return sum(window) < -abs(trigger_loss_usd)


def apply_drawdown_brake(hedge_ratio: float, *, brake_engaged: bool) -> float:
    """Pull hedge aggressiveness toward a conservative floor when brake is engaged."""
    if not brake_engaged:
        return hedge_ratio
    return min(hedge_ratio, DRAWDOWN_BRAKE_FLOOR_HEDGE)
