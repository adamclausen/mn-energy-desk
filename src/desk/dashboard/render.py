"""Render all 5 dark-desk HTML dashboard pages into docs/."""

from __future__ import annotations

import html
from pathlib import Path

from desk.config import ASSETS_DIR, DOCS_DIR
from desk.dashboard.assets import DESK_CSS, SIMULATOR_JS
from desk.features import FEATURE_CATALOG

NAV_ITEMS = [
    ("overview.html", "Overview", "nav-overview"),
    ("index.html", "Cockpit", "nav-cockpit"),
    ("champion.html", "Champion (18)", "nav-champion"),
    ("research.html", "Research Lab", ""),
    ("models.html", "Model Guide", ""),
]


def _page_shell(
    title: str,
    active: str,
    body: str,
    *,
    status_strip_html: str = "",
    updated_meta: str = "",
    include_sim_js: bool = False,
) -> str:
    nav_html = "\n".join(
        f'<a href="{href}" class="{cls}{" active" if href == active else ""}">{label} ▸</a>'
        for href, label, cls in NAV_ITEMS
    )
    meta_line = f'<div class="desk-meta">{html.escape(updated_meta)}</div>' if updated_meta else ""
    strip = f'<div class="status-strip">{status_strip_html}</div>' if status_strip_html else ""
    js_tag = '\n<script src="assets/simulator.js"></script>' if include_sim_js else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} — Minnesota Natural Gas Desk</title>
  <link rel="stylesheet" href="assets/desk.css" />
</head>
<body>
  <main class="container">
    <header class="desk-header">
      <h1 class="desk-title">Minnesota Natural Gas — Procurement &amp; Hedging Desk</h1>
      <p class="desk-subtitle">Henry Hub · Twin Cities &amp; Upper Midwest (NNG) · Paper Hedging Desk</p>
      {meta_line}
    </header>
    {strip}
    <nav class="nav-row">{nav_html}</nav>
    {body}
    <footer class="footer">
      <span>Midwest Natural Gas &amp; Energy Procurement Paper Desk — zero paid data, strict anti-leakage.</span>
      <span>Educational paper-trading &amp; risk-management simulation. Not financial advice.</span>
    </footer>
  </main>{js_tag}
</body>
</html>
"""


def _fmt_usd(val: float, *, signed: bool = False) -> str:
    if signed:
        prefix = "+$" if val >= 0 else "-$"
        return f"{prefix}{abs(val):,.0f}"
    prefix = "$" if val >= 0 else "-$"
    return f"{prefix}{abs(val):,.0f}"


def _build_equity_svg(equity_curve: list[dict[str, object]]) -> str:
    if not equity_curve:
        return "<p class='kpi-sub'>No backtest curve available yet.</p>"
    width, height = 980, 300
    pad_l, pad_r, pad_t, pad_b = 64, 20, 20, 34
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    series_defs = [
        ("ensemble_vol_sized", "#38bdf8", "Champion: Blended + Vol-Sized", "2.6"),
        ("challenger_storage_weather", "#34d399", "Challenger: Storage + Weather", "1.9"),
        ("baseline_seasonal", "#a78bfa", "Baseline: Seasonal + Trend", "1.7"),
        ("spot_benchmark", "#64748b", "Buy Spot (0% Hedge)", "1.4"),
    ]
    all_vals = [0.0]
    for pt in equity_curve:
        for key, *_ in series_defs:
            v = pt.get(key)
            if isinstance(v, (int, float)):
                all_vals.append(float(v))
    y_min = min(all_vals)
    y_max = max(all_vals)
    span = max(y_max - y_min, 100.0)
    y_min -= span * 0.08
    y_max += span * 0.08

    n = max(1, len(equity_curve) - 1)

    def _x(i: int) -> float:
        return pad_l + (i / n) * plot_w

    def _y(val: float) -> float:
        return pad_t + plot_h - ((val - y_min) / (y_max - y_min)) * plot_h

    grid_lines = []
    for k in range(5):
        v = y_min + (y_max - y_min) * (k / 4.0)
        yy = _y(v)
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" stroke="#253447" stroke-width="1" />'
            f'<text x="{pad_l - 8}" y="{yy + 4:.1f}" fill="#8fa3b8" font-size="11" font-family="monospace" text-anchor="end">{_fmt_usd(v)}</text>'
        )

    zero_line = ""
    if y_min < 0 < y_max:
        zy = _y(0.0)
        zero_line = f'<line x1="{pad_l}" y1="{zy:.1f}" x2="{width - pad_r}" y2="{zy:.1f}" stroke="#475569" stroke-dasharray="4 4" stroke-width="1" />'

    paths = []
    for key, color, _label, sw in series_defs:
        coords = []
        for i, pt in enumerate(equity_curve):
            v = float(pt.get(key, 0.0))  # type: ignore[arg-type]
            coords.append(f"{_x(i):.1f},{_y(v):.1f}")
        paths.append(f'<polyline fill="none" stroke="{color}" stroke-width="{sw}" points="{" ".join(coords)}" />')

    start_lbl = str(equity_curve[0].get("date", ""))
    mid_lbl = str(equity_curve[len(equity_curve) // 2].get("date", ""))
    end_lbl = str(equity_curve[-1].get("date", ""))
    legend_html = "".join(
        f'<span class="legend-item"><span class="legend-swatch" style="background:{color}"></span>{label}</span>'
        for _, color, label, _ in series_defs
    )

    return f"""
    <div class="chart-box">
      <svg viewBox="0 0 {width} {height}" width="100%" height="auto" role="img" aria-label="Cumulative hedge savings vs buying spot">
        {"".join(grid_lines)}
        {zero_line}
        {"".join(paths)}
        <text x="{pad_l}" y="{height - 10}" fill="#8fa3b8" font-size="11" font-family="monospace">{start_lbl}</text>
        <text x="{pad_l + plot_w / 2:.0f}" y="{height - 10}" fill="#8fa3b8" font-size="11" font-family="monospace" text-anchor="middle">{mid_lbl}</text>
        <text x="{width - pad_r}" y="{height - 10}" fill="#8fa3b8" font-size="11" font-family="monospace" text-anchor="end">{end_lbl}</text>
      </svg>
    </div>
    <div class="legend">{legend_html}</div>
    """


def _build_spot_band_svg(spot_series: list[dict[str, object]]) -> str:
    if len(spot_series) < 5:
        return "<p class='kpi-sub'>Not enough spot history for chart.</p>"
    w, h, pl, pr, pt, pb = 480, 185, 44, 14, 14, 24
    pw, ph = w - pl - pr, h - pt - pb
    vals = []
    for r in spot_series:
        vals.append(float(r["price"]))  # type: ignore[arg-type]
        if r.get("upper") is not None:
            vals.append(float(r["upper"]))  # type: ignore[arg-type]
        if r.get("lower") is not None:
            vals.append(float(r["lower"]))  # type: ignore[arg-type]
    ymin, ymax = min(vals), max(vals)
    span = max(ymax - ymin, 0.25)
    ymin -= span * 0.1
    ymax += span * 0.1
    n = max(1, len(spot_series) - 1)
    sx = lambda i: pl + (i / n) * pw
    sy = lambda v: pt + ph - ((v - ymin) / (ymax - ymin)) * ph

    band_pts = []
    for i, r in enumerate(spot_series):
        if r.get("upper") is not None:
            band_pts.append(f"{sx(i):.1f},{sy(float(r['upper'])):.1f}")  # type: ignore[arg-type]
    for i in range(len(spot_series) - 1, -1, -1):
        r = spot_series[i]
        if r.get("lower") is not None:
            band_pts.append(f"{sx(i):.1f},{sy(float(r['lower'])):.1f}")  # type: ignore[arg-type]
    band_poly = f'<polygon points="{" ".join(band_pts)}" fill="rgba(56,189,248,0.12)" />' if band_pts else ""
    mean_pts = " ".join(f"{sx(i):.1f},{sy(float(r['mean60'])):.1f}" for i, r in enumerate(spot_series) if r.get("mean60") is not None)
    spot_pts = " ".join(f"{sx(i):.1f},{sy(float(r['price'])):.1f}" for i, r in enumerate(spot_series))
    last_x, last_y = sx(n), sy(float(spot_series[-1]["price"]))  # type: ignore[arg-type]
    grid = "".join(
        f'<line x1="{pl}" y1="{sy(v):.1f}" x2="{w-pr}" y2="{sy(v):.1f}" stroke="#1c2734" />'
        f'<text x="{pl-6}" y="{sy(v)+3:.1f}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">${v:.2f}</text>'
        for v in [ymin + (ymax - ymin) * (k / 3.0) for k in range(4)]
    )
    return f"""<svg viewBox="0 0 {w} {h}" width="100%" height="auto">
      {grid}{band_poly}
      <polyline fill="none" stroke="#8295a8" stroke-dasharray="3 3" stroke-width="1.2" points="{mean_pts}" />
      <polyline fill="none" stroke="#38bdf8" stroke-width="2" points="{spot_pts}" />
      <circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3.5" fill="#f59e0b" />
      <text x="{pl}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace">{spot_series[0]['date']}</text>
      <text x="{w-pr}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{spot_series[-1]['date']}</text>
    </svg>"""


def _build_storage_svg(stor_series: list[dict[str, object]]) -> str:
    if len(stor_series) < 4:
        return "<p class='kpi-sub'>Storage chart populates after EIA weekly history is cached.</p>"
    w, h, pl, pr, pt, pb = 480, 185, 46, 14, 14, 24
    pw, ph = w - pl - pr, h - pt - pb
    vals = []
    for r in stor_series:
        vals.extend([float(r["level"]), float(r["avg5"])])  # type: ignore[arg-type]
    ymin, ymax = min(vals), max(vals)
    span = max(ymax - ymin, 200.0)
    ymin -= span * 0.12
    ymax += span * 0.12
    n = max(1, len(stor_series) - 1)
    sx = lambda i: pl + (i / n) * pw
    sy = lambda v: pt + ph - ((v - ymin) / (ymax - ymin)) * ph
    avg_pts = " ".join(f"{sx(i):.1f},{sy(float(r['avg5'])):.1f}" for i, r in enumerate(stor_series))
    lvl_pts = " ".join(f"{sx(i):.1f},{sy(float(r['level'])):.1f}" for i, r in enumerate(stor_series))
    band_pts = (
        [f"{sx(i):.1f},{sy(float(r['avg5'])*1.08):.1f}" for i, r in enumerate(stor_series)]
        + [f"{sx(i):.1f},{sy(float(r['avg5'])*0.92):.1f}" for i in range(len(stor_series) - 1, -1, -1)]
    )
    band_pts_list = " ".join(
        [f"{sx(i):.1f},{sy(min(ymax, float(stor_series[i]['avg5'])*1.08)):.1f}" for i in range(len(stor_series))]
        + [f"{sx(i):.1f},{sy(max(ymin, float(stor_series[i]['avg5'])*0.92)):.1f}" for i in range(len(stor_series) - 1, -1, -1)]
    )
    _ = band_pts
    grid = "".join(
        f'<line x1="{pl}" y1="{sy(v):.1f}" x2="{w-pr}" y2="{sy(v):.1f}" stroke="#1c2734" />'
        f'<text x="{pl-6}" y="{sy(v)+3:.1f}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{v:,.0f}</text>'
        for v in [ymin + (ymax - ymin) * (k / 3.0) for k in range(4)]
    )
    lx, ly = sx(n), sy(float(stor_series[-1]["level"]))  # type: ignore[arg-type]
    return f"""<svg viewBox="0 0 {w} {h}" width="100%" height="auto">
      {grid}
      <polygon points="{band_pts_list}" fill="rgba(52,211,153,0.10)" />
      <polyline fill="none" stroke="#8295a8" stroke-dasharray="3 3" stroke-width="1.3" points="{avg_pts}" />
      <polyline fill="none" stroke="#34d399" stroke-width="2" points="{lvl_pts}" />
      <circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.5" fill="#f59e0b" />
      <text x="{pl}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace">{stor_series[0]['date']}</text>
      <text x="{w-pr}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{stor_series[-1]['date']}</text>
    </svg>"""


def _build_hdd_bars_svg(hdd_series: list[dict[str, object]]) -> str:
    if not hdd_series:
        return "<p class='kpi-sub'>14-day HDD forecast unavailable.</p>"
    w, h, pl, pr, pt, pb = 480, 185, 36, 12, 14, 24
    pw, ph = w - pl - pr, h - pt - pb
    max_v = max(max(float(r["hdd"]), float(r["normal"])) for r in hdd_series)  # type: ignore[arg-type]
    max_v = max(max_v * 1.15, 10.0)
    n = len(hdd_series)
    bw = max(8.0, (pw / n) * 0.68)
    sy = lambda v: pt + ph - (v / max_v) * ph
    bars = []
    norm_pts = []
    for i, r in enumerate(hdd_series):
        cx = pl + (i + 0.5) * (pw / n)
        hdd = float(r["hdd"])  # type: ignore[arg-type]
        norm = float(r["normal"])  # type: ignore[arg-type]
        color = "#38bdf8" if hdd > norm + 1.0 else ("#f59e0b" if hdd < norm - 1.0 else "#64748b")
        y_top = sy(hdd)
        bars.append(f'<rect x="{cx - bw/2:.1f}" y="{y_top:.1f}" width="{bw:.1f}" height="{max(1.0, pt+ph-y_top):.1f}" rx="2" fill="{color}" opacity="0.85" />')
        norm_pts.append(f"{cx:.1f},{sy(norm):.1f}")
    grid = "".join(
        f'<line x1="{pl}" y1="{sy(v):.1f}" x2="{w-pr}" y2="{sy(v):.1f}" stroke="#1c2734" />'
        f'<text x="{pl-5}" y="{sy(v)+3:.1f}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{v:.0f}</text>'
        for v in [0, max_v / 3, 2 * max_v / 3, max_v]
    )
    return f"""<svg viewBox="0 0 {w} {h}" width="100%" height="auto">
      {grid}{''.join(bars)}
      <polyline fill="none" stroke="#e2e8f0" stroke-dasharray="3 3" stroke-width="1.3" points="{' '.join(norm_pts)}" />
      <text x="{pl}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace">{str(hdd_series[0]['date'])[5:]}</text>
      <text x="{w-pr}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{str(hdd_series[-1]['date'])[5:]}</text>
    </svg>"""


def _build_yyc_svg(yyc_series: list[dict[str, object]]) -> str:
    if len(yyc_series) < 3:
        return "<p class='kpi-sub'>Calgary (YYC) history unavailable.</p>"
    w, h, pl, pr, pt, pb = 480, 185, 40, 14, 14, 24
    pw, ph = w - pl - pr, h - pt - pb
    vals = [float(r["temp_f"]) for r in yyc_series] + [0.0, 10.0]  # type: ignore[arg-type]
    ymin, ymax = min(vals) - 5.0, max(vals) + 5.0
    n = max(1, len(yyc_series) - 1)
    sx = lambda i: pl + (i / n) * pw
    sy = lambda v: pt + ph - ((v - ymin) / (ymax - ymin)) * ph
    pts = " ".join(f"{sx(i):.1f},{sy(float(r['temp_f'])):.1f}" for i, r in enumerate(yyc_series))
    grid = "".join(
        f'<line x1="{pl}" y1="{sy(v):.1f}" x2="{w-pr}" y2="{sy(v):.1f}" stroke="#1c2734" />'
        f'<text x="{pl-6}" y="{sy(v)+3:.1f}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{v:.0f}°F</text>'
        for v in [ymin + (ymax - ymin) * (k / 3.0) for k in range(4)]
    )
    line10 = f'<line x1="{pl}" y1="{sy(10.0):.1f}" x2="{w-pr}" y2="{sy(10.0):.1f}" stroke="#f59e0b" stroke-dasharray="4 3" stroke-width="1.2" />'
    line0 = f'<line x1="{pl}" y1="{sy(0.0):.1f}" x2="{w-pr}" y2="{sy(0.0):.1f}" stroke="#f87171" stroke-dasharray="4 3" stroke-width="1.2" />'
    lx, ly = sx(n), sy(float(yyc_series[-1]["temp_f"]))  # type: ignore[arg-type]
    return f"""<svg viewBox="0 0 {w} {h}" width="100%" height="auto">
      {grid}{line10}{line0}
      <polyline fill="none" stroke="#a78bfa" stroke-width="2" points="{pts}" />
      <circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.5" fill="#f59e0b" />
      <text x="{w-pr-2}" y="{sy(10.0)-3:.1f}" fill="#f59e0b" font-size="9.5" font-family="monospace" text-anchor="end">10°F freeze (+6%)</text>
      <text x="{w-pr-2}" y="{sy(0.0)-3:.1f}" fill="#f87171" font-size="9.5" font-family="monospace" text-anchor="end">0°F deep freeze (+12%)</text>
      <text x="{pl}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace">{str(yyc_series[0]['date'])[5:]}</text>
      <text x="{w-pr}" y="{h-6}" fill="#8295a8" font-size="10" font-family="monospace" text-anchor="end">{str(yyc_series[-1]['date'])[5:]}</text>
    </svg>"""


def _render_index(state: dict[str, object]) -> str:
    sources: dict[str, str] = state["sources"]  # type: ignore[assignment]
    feats: dict[str, object] = state["features"]  # type: ignore[assignment]
    calls: dict[str, dict[str, object]] = state["calls"]  # type: ignore[assignment]
    brief: dict[str, object] = state["risk_brief"]  # type: ignore[assignment]
    bt: dict[str, object] = state["backtest"]  # type: ignore[assignment]
    metrics: dict[str, dict[str, object]] = bt["metrics"]  # type: ignore[assignment]
    ledger: list[dict[str, object]] = state["ledger"]  # type: ignore[assignment]

    champ = calls["ensemble_vol_sized"]
    champ_m = metrics["ensemble_vol_sized"]
    status = str(brief["status"]).lower()
    dot_cls = status if status in ("green", "amber", "red") else "muted"

    # Only show a notice if a feed is actually seeded or fell back (no noisy Feed Status card).
    degraded = [k for k, v in sources.items() if "seeded" in v or "fallback" in v]
    warn_banner = (
        f'<div class="seed-note"><strong>Feed fallback active:</strong> '
        f'{html.escape(", ".join(degraded))} used a fallback on this run.</div>'
        if degraded
        else ""
    )

    color_cls = {
        "spot_benchmark": "m-spot",
        "baseline_seasonal": "m-base",
        "challenger_storage_weather": "m-chal",
        "ensemble_vol_sized": "m-champ",
    }

    model_rows = []
    for key in ("spot_benchmark", "baseline_seasonal", "challenger_storage_weather", "ensemble_vol_sized"):
        m = metrics[key]
        c = calls[key]
        sav = float(m["total_savings_usd"])  # type: ignore[arg-type]
        sav_cls = "pos" if sav > 0 else ("neg" if sav < 0 else "")
        model_rows.append(
            f"<tr>"
            f"<td><strong class='{color_cls.get(key, '')}'>{html.escape(str(m['display_name']))}</strong></td>"
            f"<td class='num'>{float(c['hedge_ratio']) * 100:.0f}%</td>"  # type: ignore[arg-type]
            f"<td class='num {sav_cls}'>{_fmt_usd(sav, signed=True)}</td>"
            f"<td class='num'>{float(m['sharpe']):.2f}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{float(m['ex_outlier_sharpe']):.2f}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{_fmt_usd(float(m['max_drawdown_usd']))}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{float(m['cost_vol_reduction_pct']):.1f}%</td>"  # type: ignore[arg-type]
            f"</tr>"
        )

    weekly_load = float(state.get("load_mmbtu_per_day", 1000.0)) * 5.0
    friction_rate = float(state.get("friction_usd_mmbtu", 0.04))
    champ_ratio = float(champ["hedge_ratio"])  # type: ignore[arg-type]
    locked_mmbtu = int(round(champ_ratio * weekly_load))
    float_mmbtu = int(round(weekly_load - locked_mmbtu))

    # Build explicit daily Trade Log rows with action deltas vs. prior ledger entry
    trade_entries: list[dict[str, object]] = []
    prev_ratio: float | None = None
    for row in ledger:
        cur_ratio = float(row["champion_hedge_ratio"])  # type: ignore[arg-type]
        cur_mmbtu = int(round(cur_ratio * weekly_load))
        if prev_ratio is None:
            delta_ratio = cur_ratio
            action = f"OPEN +{cur_mmbtu:,} MMBtu" if cur_mmbtu > 0 else "HOLD 0%"
            action_cls = "blue" if cur_mmbtu > 0 else "muted"
        else:
            delta_ratio = cur_ratio - prev_ratio
            delta_mmbtu = int(round(abs(delta_ratio) * weekly_load))
            if delta_ratio > 1e-6:
                action = f"BUY +{delta_mmbtu:,} MMBtu"
                action_cls = "green"
            elif delta_ratio < -1e-6:
                action = f"TRIM -{delta_mmbtu:,} MMBtu"
                action_cls = "amber"
            else:
                action = "HOLD (no trade)"
                action_cls = "muted"
        est_fric = abs(delta_ratio) * (weekly_load / 5.0) * friction_rate
        trade_entries.append(
            {
                "decision_date": row["decision_date"],
                "action": action,
                "action_cls": action_cls,
                "ratio_pct": cur_ratio * 100.0,
                "locked_mmbtu": cur_mmbtu,
                "spot_t1": float(row["spot_t1"]),  # type: ignore[arg-type]
                "est_fric": est_fric,
                "p10": float(row["champion_p10"]),  # type: ignore[arg-type]
                "p50": float(row["champion_p50"]),  # type: ignore[arg-type]
                "p90": float(row["champion_p90"]),  # type: ignore[arg-type]
                "risk_status": str(row["risk_status"]),
            }
        )
        prev_ratio = cur_ratio

    latest_action = str(trade_entries[-1]["action"]) if trade_entries else f"TARGET {champ_ratio * 100:.0f}%"

    # Summarize live incubation P/L (strictly post-launch ledger rows)
    settled_rows = [r for r in ledger if r.get("settled") and isinstance(r.get("live_pnl_usd"), (int, float))]
    live_settled_count = len(settled_rows)
    live_total_pnl = sum(float(r["live_pnl_usd"]) for r in settled_rows)  # type: ignore[arg-type]
    live_wins = sum(1 for r in settled_rows if float(r["live_pnl_usd"]) > 0)  # type: ignore[arg-type]
    live_win_rate = (live_wins / live_settled_count * 100.0) if live_settled_count else 0.0
    if live_settled_count == 0:
        live_pnl_val = "Pending"
        live_pnl_cls = ""
        live_pnl_sub = (
            f"0 settled · {len(ledger)} live call(s) logged · awaiting 5d FRED print "
            f"(backtest: {_fmt_usd(float(champ_m['total_savings_usd']), signed=True)})"
        )
    else:
        live_pnl_val = _fmt_usd(live_total_pnl, signed=True)
        live_pnl_cls = "pos" if live_total_pnl > 0 else ("neg" if live_total_pnl < 0 else "")
        live_pnl_sub = (
            f"{live_settled_count} settled · {live_win_rate:.0f}% win rate · "
            f"backtest: {_fmt_usd(float(champ_m['total_savings_usd']), signed=True)}"
        )

    ledger_rows = []
    for te, raw_r in zip(reversed(trade_entries[-15:]), reversed(ledger[-15:])):
        rs = str(te["risk_status"]).lower()
        r_cls = rs if rs in ("green", "amber", "red") else "muted"
        if raw_r.get("settled") and isinstance(raw_r.get("live_pnl_usd"), (int, float)):
            lp = float(raw_r["live_pnl_usd"])  # type: ignore[arg-type]
            pnl_cell = f"<span class='{'pos' if lp > 0 else ('neg' if lp < 0 else '')}'>{_fmt_usd(lp, signed=True)}</span>"
        else:
            pnl_cell = "<span style='color:var(--muted);'>Pending</span>"
        ledger_rows.append(
            f"<tr>"
            f"<td>{html.escape(str(te['decision_date']))}</td>"
            f"<td><span class='badge {te['action_cls']}'>{html.escape(str(te['action']))}</span></td>"
            f"<td class='num'>{float(te['ratio_pct']):.0f}%</td>"  # type: ignore[arg-type]
            f"<td class='num'>{int(te['locked_mmbtu']):,}</td>"  # type: ignore[arg-type]
            f"<td class='num'>${float(te['spot_t1']):.2f}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{pnl_cell}</td>"
            f"<td class='num'>${float(te['p10']):.2f} / ${float(te['p50']):.2f} / ${float(te['p90']):.2f}</td>"  # type: ignore[arg-type]
            f"<td><span class='badge {r_cls}'>{html.escape(str(te['risk_status']))}</span></td>"
            f"</tr>"
        )

    updated_utc = str(state.get("generated_at_utc", ""))[:16].replace("T", " ")
    updated_meta = f"UPD {updated_utc} UTC · DECISION {state['decision_date']}"
    status_strip = (
        f'<span><span class="dot {dot_cls}"></span>'
        f'{"All feeds live." if not degraded else f"Fallback: {len(degraded)} feed(s)"}</span>'
        f'<span>·</span>'
        f'<span><span class="dot {dot_cls}"></span>RISK: <strong class="{"pos" if dot_cls == "green" else ("neg" if dot_cls == "red" else "")}">{html.escape(str(brief["status"]))}</strong></span>'
        f'<span>·</span>'
        f'<span>HUB: HENRY HUB</span>'
        f'<span>·</span>'
        f'<span>HH GAS: <strong>${float(feats["spot_t1"]):.2f}/MMBtu</strong></span>'  # type: ignore[arg-type]
        f'<span>·</span>'
        f'<span>CUTOFF: {html.escape(str(state["cutoff_ct"]))} CT</span>'
    )

    stor_pct = float(feats["storage_vs_5yr_pct"]) * 100.0  # type: ignore[arg-type]
    stor_note = (
        f"{abs(stor_pct):.1f}% more gas than usual (extra cushion)"
        if stor_pct >= 0
        else f"{abs(stor_pct):.1f}% less gas than usual (tighter supply)"
    )
    hdd_anom = float(feats["fwd_hdd_anom_5d"])  # type: ignore[arg-type]
    if hdd_anom <= -2.0:
        wx_headline = "Warmer"
        wx_note = f"~{abs(hdd_anom):.0f}°F milder than normal (less heating needed)"
    elif hdd_anom >= 2.0:
        wx_headline = "Colder"
        wx_note = f"~{abs(hdd_anom):.0f}°F colder than normal (more heating needed)"
    else:
        wx_headline = "Normal"
        wx_note = f"Right near typical temps ({hdd_anom:+.1f} HDD)"

    # Build crisp, human-readable 3-4 sentence morning Desk Brief directly from live numbers
    z60 = float(feats.get("zscore_60d", 0.0))  # type: ignore[arg-type]
    if z60 <= -0.5:
        price_read = f"sitting well below its 60-day average (z={z60:+.2f}), so gas looks relatively cheap"
    elif z60 >= 0.5:
        price_read = f"trading above its 60-day average (z={z60:+.2f}), so gas looks relatively elevated"
    else:
        price_read = f"right near its 60-day average (z={z60:+.2f})"

    yyc_t = float(feats.get("yyc_min_temp_3d_f", 40.0))  # type: ignore[arg-type]
    if yyc_t < 0.0:
        yyc_read = f"Calgary hit {yyc_t:.0f}°F (deep-freeze alert — +12% supply-freeze hedge tilt active)."
    elif yyc_t < 10.0:
        yyc_read = f"Calgary dipped to {yyc_t:.0f}°F (freeze watch — +6% supply-freeze hedge tilt active)."
    else:
        yyc_read = f"Upstream Canada (Calgary {yyc_t:.0f}°F) is well above the 10°F freeze-off line."

    stor_read = (
        f"U.S. storage is {abs(stor_pct):.1f}% fuller than normal ({float(feats['storage_working_gas_bcf']):,.0f} Bcf), giving a solid cushion."
        if stor_pct >= 0
        else f"U.S. storage is {abs(stor_pct):.1f}% tighter than normal ({float(feats['storage_working_gas_bcf']):,.0f} Bcf), leaving less room for cold snaps."
    )
    wx_read = (
        f"The next 5 days in the Midwest are tracking ~{abs(hdd_anom):.0f}°F warmer than normal ({hdd_anom:+.1f} HDD), keeping heating demand light."
        if hdd_anom <= -2.0
        else (
            f"The next 5 days in the Midwest are tracking ~{abs(hdd_anom):.0f}°F colder than normal ({hdd_anom:+.1f} HDD), boosting heating burn."
            if hdd_anom >= 2.0
            else f"Midwest weather is tracking near normal ({hdd_anom:+.1f} HDD) over the next 5 days."
        )
    )
    desk_brief_html = (
        f"Henry Hub closed at <strong>${float(feats['spot_t1']):.2f}/MMBtu</strong>, {price_read}. "  # type: ignore[arg-type]
        f"{stor_read} {wx_read} {yyc_read} "
        f"Bottom line: locking <strong>{champ_ratio * 100:.0f}% ({locked_mmbtu:,} MMBtu)</strong> of next week's gas budget and leaving {float_mmbtu:,} MMBtu floating on spot."
    )

    charts: dict[str, list[dict[str, object]]] = state.get("charts", {})  # type: ignore[assignment]
    spot_svg = _build_spot_band_svg(charts.get("spot_band", []))
    stor_svg = _build_storage_svg(charts.get("storage", []))
    hdd_svg = _build_hdd_bars_svg(charts.get("hdd_14d", []))
    yyc_svg = _build_yyc_svg(charts.get("yyc", []))
    pnl_svg = _build_equity_svg(bt.get("equity_curve", []))  # type: ignore[arg-type]

    body = f"""
    {warn_banner}

    <div class="brief-box">
      <div class="brief-label">Today's Desk Brief · {html.escape(str(state['decision_date']))}</div>
      <div>{desk_brief_html}</div>
    </div>

    <div class="banner {status if status in ('green','amber','red','unknown') else 'unknown'}">
      <span class="banner-tag">RISK {html.escape(str(brief['status']))}</span>
      <span>{html.escape(str(brief['headline']))} — {html.escape(str(brief['detail']))}</span>
    </div>

    <section class="kpi-grid">
      <div class="kpi-cell">
        <div class="kpi-label">Target Weekly Hedge (Next 5d)</div>
        <div class="kpi-value">{champ_ratio * 100:.0f}% <span style="font-size:14px;color:var(--muted);font-weight:500;">({locked_mmbtu:,} MMBtu)</span></div>
        <div class="kpi-sub">Lock {locked_mmbtu:,} · Float {float_mmbtu:,} spot · Today: <strong>{html.escape(latest_action)}</strong></div>
      </div>
      <div class="kpi-cell">
        <div class="kpi-label">Live Paper P/L (Incubation)</div>
        <div class="kpi-value {live_pnl_cls}">{live_pnl_val}</div>
        <div class="kpi-sub">{live_pnl_sub}</div>
      </div>
      <div class="kpi-cell">
        <div class="kpi-label">5-Day Expected Gas (P50)</div>
        <div class="kpi-value">${float(champ['p50_usd']):.2f}/MMBtu</div>
        <div class="kpi-sub">P10–P90 range: ${float(champ['p10_usd']):.2f}–${float(champ['p90_usd']):.2f} (low–high case)</div>
        <a class="detail-link" href="models.html">Glossary &amp; Guide ▸</a>
      </div>
      <div class="kpi-cell">
        <div class="kpi-label">Henry Hub Spot (Latest)</div>
        <div class="kpi-value">${float(feats['spot_t1']):.2f}/MMBtu</div>
        <div class="kpi-sub">U.S. benchmark · prior close ({html.escape(str(feats['spot_as_of_date']))})</div>
        <a class="detail-link" href="champion.html">All inputs ▸</a>
      </div>
      <div class="kpi-cell">
        <div class="kpi-label">U.S. Storage vs. 5-Yr Norm</div>
        <div class="kpi-value">{stor_pct:+.1f}%</div>
        <div class="kpi-sub">{float(feats['storage_working_gas_bcf']):,.0f} Bcf · {stor_note}</div>
        <a class="detail-link" href="champion.html">All inputs ▸</a>
      </div>
      <div class="kpi-cell">
        <div class="kpi-label">Midwest 5d Weather ({wx_headline})</div>
        <div class="kpi-value">{hdd_anom:+.1f} HDD</div>
        <div class="kpi-sub">{wx_note}</div>
        <a class="detail-link" href="models.html">What's an HDD? ▸</a>
      </div>
    </section>

    <section class="charts-grid">
      <div class="chart-card">
        <h3>Henry Hub Spot vs. 60d Value Band</h3>
        <p class="chart-sub">Daily spot (blue) · 60d avg (dashed) · ±1σ value band (shaded). Below band = hedge more.</p>
        {spot_svg}
      </div>
      <div class="chart-card">
        <h3>U.S. EIA Storage vs. 5-Year Norm (Bcf)</h3>
        <p class="chart-sub">Working gas (green) · 5-yr norm (dashed) · ±8% normal cushion (shaded).</p>
        {stor_svg}
      </div>
      <div class="chart-card">
        <h3>14-Day Midwest HDD Outlook vs. Normal</h3>
        <p class="chart-sub">Colder than normal (blue) · warmer (amber) · seasonal normal (dashed line). Open-Meteo + weather.gov.</p>
        {hdd_svg}
      </div>
      <div class="chart-card">
        <h3>Calgary (YYC) Upstream Freeze-Off Watch</h3>
        <p class="chart-sub">Alberta/AECO cold hits 24–48h before MN. Below 10°F triggers +6% tilt; below 0°F triggers +12%.</p>
        {yyc_svg}
      </div>
    </section>

    <section class="card">
      <h2>Historical Backtest Race (2024–2026, Pre-Launch Reference · Net of Friction)</h2>
      <p class="kpi-sub" style="margin-top:0;">{html.escape(str(champ['rationale']))}</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th class="num" title="Target % of next 5 days' gas locked in">Target %</th>
              <th class="num" title="Cumulative profit/loss vs. waiting to buy spot, net of $0.04/MMBtu friction">P/L</th>
              <th class="num" title="Reward per unit of volatility — higher is smoother (>1.0 is strong)">Sharpe</th>
              <th class="num" title="Sharpe after removing the single best profit month">Ex-Outlier</th>
              <th class="num" title="Worst peak-to-trough dollar drop during the backtest">Max DD</th>
              <th class="num" title="How much steadier the weekly gas bill was vs. buying spot">Vol Red.</th>
            </tr>
          </thead>
          <tbody>{''.join(model_rows)}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Historical Backtest P/L Curve (2024–2026, Pre-Launch Reference)</h2>
      {pnl_svg}
    </section>

    <section class="card">
      <h2>Live Paper Trade Log &amp; P/L (Rolling 5d Window · 5,000 MMBtu/wk)</h2>
      <p class="kpi-sub" style="margin-top:0;">Re-evaluated every weekday at 11:00 AM CT. Only the <em>delta</em> vs. prior day is traded (<code>$0.04/MMBtu</code> friction). Each row auto-settles once 5 real trading days print on FRED.</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Action (vs. Prior Day)</th>
              <th class="num">Target %</th>
              <th class="num">Locked (MMBtu)</th>
              <th class="num">Spot (T-1)</th>
              <th class="num">Live P/L</th>
              <th class="num">P10 / P50 / P90</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>{''.join(ledger_rows)}</tbody>
        </table>
      </div>
    </section>
    """
    return _page_shell("Live Cockpit", "index.html", body, status_strip_html=status_strip, updated_meta=updated_meta)


def _render_overview() -> str:
    body = """
    <section class="hero">
      <h1>Overview — How This Energy Procurement Desk Works</h1>
      <p>A plain-English walkthrough of what this project does, why it’s built like a real Midwest municipal energy desk, and the rules that keep it honest.</p>
    </section>

    <div class="grid-2">
      <div class="card">
        <h2>The Goal</h2>
        <p>Municipal utilities and large energy users (like clients served by <strong>Avant Energy</strong> in Minneapolis) don’t buy natural gas to speculate — they buy it to keep lights on, heat buildings, and keep fuel budgets predictable.</p>
        <p>This paper desk answers one everyday question every weekday at <strong>11:00 AM CT</strong>:</p>
        <p><strong>“Should we lock in next week’s gas burn now, or wait and buy spot?”</strong></p>
      </div>
      <div class="card">
        <h2>Why Zero Paid Data?</h2>
        <p>Commercial gas terminals cost thousands per month. This desk proves how much disciplined risk management you can build with <strong>free public feeds only</strong>:</p>
        <ul>
          <li><strong>FRED <code>DHHNGSP</code>:</strong> Daily Henry Hub spot price.</li>
          <li><strong>EIA Weekly Storage:</strong> Lower 48 working gas vs. trailing 5-year norm.</li>
          <li><strong>Open-Meteo:</strong> Minneapolis, Chicago, and Des Moines HDD/CDD forecasts.</li>
          <li><strong>Northern Natural Gas (NNG):</strong> Public notices &amp; OFOs for the daily Risk Brief.</li>
        </ul>
      </div>
    </div>

    <section class="card">
      <h2>Rough Input Weights (Champion Model)</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Driver</th><th>Rough Weight</th><th>Plain-English Intuition</th></tr>
          </thead>
          <tbody>
            <tr><td><strong>Midwest Weather Forecast (HDD/CDD)</strong></td><td class="num">~40%</td><td>Cold snaps drive heating burn fast; warm forecasts ease pressure.</td></tr>
            <tr><td><strong>EIA Gas Storage vs. 5-Yr Norm</strong></td><td class="num">~32%</td><td>Low storage acts like a thin cushion — prices jump more easily.</td></tr>
            <tr><td><strong>Seasonality &amp; Recent Price Trend</strong></td><td class="num">~28%</td><td>Winter deserves higher baseline protection; momentum keeps us from fighting big moves.</td></tr>
            <tr><td><strong>Volatility &amp; Drawdown Brake</strong></td><td><em>Overlay</em></td><td>Scales bets down when daily swings spike or recent paper savings sag.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <div class="grid-3">
      <div class="card">
        <h3>1. Anti-Leakage First</h3>
        <p class="kpi-sub">Every feature must be published strictly before the 11:00 AM CT decision cutoff. Backtests only move forward in time — never random shuffles.</p>
      </div>
      <div class="card">
        <h3>2. Promotion Gate</h3>
        <p class="kpi-sub">No live model changes on a hunch. New ideas live in <code>reports/experiments/*.json</code> and must beat the champion <em>even after removing the biggest outlier month</em>.</p>
      </div>
      <div class="card">
        <h3>3. Freeze &amp; Incubate</h3>
        <p class="kpi-sub">Once live data feeds are wired up, freeze the models and collect 30–60 real daily runs before tuning. Paper discipline beats hindsight tweaking.</p>
      </div>
    </div>

    <section class="card">
      <h2>Lessons Baked Into This Design</h2>
      <ul>
        <li><strong>Friction matters:</strong> Even a conservative <code>$0.04/MMBtu</code> hedge cost wipes out chatty, over-active rules.</li>
        <li><strong>Outlier months lie:</strong> One wild January cold snap can make a lucky model look genius. Checking ex-outlier Sharpe keeps us grounded.</li>
        <li><strong>Reliability beats cleverness:</strong> Off-peak <code>:17</code> GitHub Actions crons, 60-second HTTP timeouts, and graceful fallbacks keep daily logs unbroken.</li>
      </ul>
    </section>
    """
    return _page_shell("Overview", "overview.html", body)


def _render_champion(state: dict[str, object]) -> str:
    feats: dict[str, object] = state["features"]  # type: ignore[assignment]
    champ: dict[str, object] = state["calls"]["ensemble_vol_sized"]  # type: ignore[index]

    rows = []
    for item in FEATURE_CATALOG:
        name = item["name"]
        raw_val = feats.get(name, "—")
        if isinstance(raw_val, float):
            if "pct" in name:
                val_str = f"{raw_val * 100:+.2f}%"
            elif "spot" in name or "vol" in name:
                val_str = f"${raw_val:.3f}"
            else:
                val_str = f"{raw_val:+.2f}"
        else:
            val_str = str(raw_val)
        rows.append(
            f"<tr>"
            f"<td><code>{html.escape(name)}</code></td>"
            f"<td><span class='badge blue'>{html.escape(item['group'])}</span></td>"
            f"<td class='num'>{html.escape(val_str)}</td>"
            f"<td>{html.escape(item['meaning'])}</td>"
            f"<td><code>{html.escape(item['cutoff'])}</code></td>"
            f"</tr>"
        )

    body = f"""
    <section class="hero">
      <h1>Champion One-Pager</h1>
      <p>Every live input feeding <strong>Blended Ensemble + Vol-Sized</strong>, its latest reading, plain-English meaning, and strict anti-leakage cutoff.</p>
    </section>

    <div class="grid-3">
      <div class="card">
        <div class="kpi-label">Current Hedge Target</div>
        <div class="kpi-value">{float(champ['hedge_ratio']) * 100:.0f}%</div>
        <div class="kpi-sub">Rounded to nearest 5% increment</div>
      </div>
      <div class="card">
        <div class="kpi-label">Ensemble Weights</div>
        <div class="kpi-value">72 / 28</div>
        <div class="kpi-sub">Storage+Weather / Seasonal+Trend</div>
      </div>
      <div class="card">
        <div class="kpi-label">Decision Cutoff</div>
        <div class="kpi-value">{state['cutoff_ct']} CT</div>
        <div class="kpi-sub">After Thu 9:30 AM CT EIA release</div>
      </div>
    </div>

    <section class="card">
      <h2>Live Feature Sheet &amp; Anti-Leakage Cutoffs</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Input</th>
              <th>Group</th>
              <th class="num">Current Value</th>
              <th>Plain-English Meaning</th>
              <th>Anti-Leakage Cutoff</th>
            </tr>
          </thead>
          <tbody>{''.join(rows)}</tbody>
        </table>
      </div>
    </section>
    """
    return _page_shell("Champion One-Pager", "champion.html", body)


def _render_research(state: dict[str, object]) -> str:
    bt: dict[str, object] = state["backtest"]  # type: ignore[assignment]
    eq: list[dict[str, object]] = bt["equity_curve"]  # type: ignore[assignment]
    experiments: list[dict[str, object]] = state["experiments"]  # type: ignore[assignment]

    chart_svg = _build_equity_svg(eq)

    exp_rows = []
    for exp in experiments:
        st = str(exp.get("status", "REJECTED")).upper()
        cls = "green" if st == "PROMOTED" else ("amber" if st == "INCUBATING" else "red")
        exp_rows.append(
            f"<tr>"
            f"<td><strong>{html.escape(str(exp.get('title', exp.get('experiment_id'))))}</strong>"
            f"<div class='kpi-sub'>{html.escape(str(exp.get('hypothesis', '')))}</div></td>"
            f"<td><span class='badge {cls}'>{html.escape(st)}</span></td>"
            f"<td class='num'>{float(exp.get('candidate_sharpe', 0.0)):.2f}</td>"
            f"<td class='num'>{float(exp.get('candidate_ex_outlier_sharpe', 0.0)):.2f}</td>"
            f"<td class='num'>{_fmt_usd(float(exp.get('candidate_max_dd_usd', 0.0)))}</td>"
            f"<td class='num'>{_fmt_usd(float(exp.get('candidate_savings_usd', 0.0)), signed=True)}</td>"
            f"<td class='kpi-sub'>{html.escape(str(exp.get('verdict_reason', '')))}</td>"
            f"</tr>"
        )

    body = f"""
    <section class="hero">
      <h1>Research Lab</h1>
      <p>Forward-only walk-forward backtest (<code>{bt['start_date']}</code> to <code>{bt['end_date']}</code>), Promotion Gate rules, and isolated experiment log.</p>
    </section>

    <section class="card">
      <h2>Cumulative P/L vs. Buying Spot (Net of Friction)</h2>
      {chart_svg}
    </section>

    <section class="card">
      <h2>Promotion Gate Rules</h2>
      <p class="kpi-sub" style="margin-top:0;">A challenger stays offline in <code>reports/experiments/*.json</code> unless it clears <strong>all three</strong> checks against the live champion:</p>
      <ul>
        <li><strong>Better risk-adjusted return:</strong> Annualized Sharpe must improve by at least <code>+0.05</code>.</li>
        <li><strong>Drawdown guard:</strong> Max drawdown cannot worsen by more than <code>5%</code>.</li>
        <li><strong>Ex-outlier honesty check:</strong> Must still beat the champion's Sharpe <em>after removing the single biggest profit month</em>.</li>
      </ul>
    </section>

    <section class="card">
      <h2>Experiment Log (<code>reports/experiments/*.json</code>)</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Experiment &amp; Hypothesis</th>
              <th>Gate Status</th>
              <th class="num">Sharpe</th>
              <th class="num">Ex-Outlier</th>
              <th class="num">Max DD</th>
              <th class="num">P/L</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>{''.join(exp_rows)}</tbody>
        </table>
      </div>
    </section>
    """
    return _page_shell("Research Lab", "research.html", body)


def _render_models() -> str:
    body = """
    <section class="hero">
      <h1>Model Guide &amp; Hedge Simulator</h1>
      <p>Plain-English explanation of price-risk bands, risk controls, an interactive weekly bill simulator, and a quick glossary.</p>
    </section>

    <div class="grid-2">
      <div class="card">
        <h2>What Do P10 / P50 / P90 Mean?</h2>
        <p>Think of them like a weekly weather-plus-price forecast instead of a single guess:</p>
        <ul>
          <li><strong>P10 (Low Case):</strong> Only about a 10% chance next week averages cheaper than this.</li>
          <li><strong>P50 (Expected):</strong> The middle-of-the-road expected 5-day average price.</li>
          <li><strong>P90 (High Case):</strong> Roughly a 10% chance a cold snap or supply squeeze pushes prices above this.</li>
        </ul>
      </div>
      <div class="card">
        <h2>Vol-Sizing &amp; the Drawdown Brake</h2>
        <ul>
          <li><strong>Volatility Sizing:</strong> When daily gas swings get wild, the model trims aggressive bets back toward a calmer 35% center so one headline doesn't whip us around.</li>
          <li><strong>Drawdown Brake:</strong> If rolling 20-day paper performance falls more than <code>$1,200</code> behind buying spot, the brake caps the hedge ratio at <code>20%</code> until conditions stabilize.</li>
        </ul>
      </div>
    </div>

    <section class="card">
      <h2>Interactive Weekly Gas Cost Simulator (5,000 MMBtu/week)</h2>
      <p class="kpi-sub" style="margin-top:0;">Drag the sliders to see how locking in a hedge changes a utility's weekly gas bill (includes <code>$0.04/MMBtu</code> friction on hedged volume).</p>
      <div class="sim-grid">
        <div class="sim-field">
          <label for="sim-hedge">Hedge Ratio: <strong id="sim-hedge-val">50%</strong></label>
          <input id="sim-hedge" type="range" min="0" max="100" step="5" value="50" />
        </div>
        <div class="sim-field">
          <label for="sim-lock">Locked Hedge Price: <strong id="sim-lock-val">$3.20</strong>/MMBtu</label>
          <input id="sim-lock" type="range" min="1.50" max="8.00" step="0.05" value="3.20" />
        </div>
        <div class="sim-field">
          <label for="sim-spot">Realized Spot Average: <strong id="sim-spot-val">$3.60</strong>/MMBtu</label>
          <input id="sim-spot" type="range" min="1.50" max="8.00" step="0.05" value="3.60" />
        </div>
      </div>
      <div class="sim-out">
        <div><div class="kpi-label">Unhedged Spot Bill</div><div class="kpi-value" id="out-spot-bill">$18,000</div></div>
        <div><div class="kpi-label">Hedged Bill (incl. friction)</div><div class="kpi-value" id="out-hedged-bill">$17,100</div></div>
        <div><div class="kpi-label">Net Weekly Savings</div><div class="kpi-value pos" id="out-savings">+$900</div></div>
      </div>
    </section>

    <section class="card">
      <h2>Plain-English Glossary</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Term</th><th>Everyday Meaning</th></tr></thead>
          <tbody>
            <tr><td><strong>MMBtu</strong></td><td>One million British thermal units — the standard wholesale unit for natural gas (~1,000 cubic feet).</td></tr>
            <tr><td><strong>Bcf</strong></td><td>Billion cubic feet — how U.S. underground gas storage is measured. More Bcf = bigger supply cushion.</td></tr>
            <tr><td><strong>Henry Hub</strong></td><td>The benchmark U.S. pricing hub in Louisiana used to price most gas contracts and hedges.</td></tr>
            <tr><td><strong>HDD / CDD</strong></td><td>Heating / Cooling Degree Days — how far daily average temperature sits below or above 65°F. Negative HDD anomaly = warmer than normal (less heating demand).</td></tr>
            <tr><td><strong>OFO</strong></td><td>Operational Flow Order — a pipeline alert telling shippers to balance gas in vs. gas out during tight conditions.</td></tr>
            <tr><td><strong>Friction</strong></td><td>Estimated trading/execution cost ($0.04/MMBtu) paid only on volume changed each day.</td></tr>
            <tr><td><strong>Sharpe / Calmar</strong></td><td>Scorecards asking: “How much steady benefit did we get relative to the bumps (volatility or worst drawdown)?” Above 1.0 Sharpe is strong.</td></tr>
            <tr><td><strong>Ex-Outlier</strong></td><td>Sharpe recalculated <em>after removing the single best profit month</em> — proves results aren't just one lucky cold snap.</td></tr>
            <tr><td><strong>Max DD</strong></td><td>Maximum Drawdown — the worst peak-to-trough dollar drop during the backtest.</td></tr>
            <tr><td><strong>Walk-Forward Split</strong></td><td>Testing strictly forward in time using only data that actually existed on that date (zero hindsight peeking).</td></tr>
          </tbody>
        </table>
      </div>
      <details>
        <summary>Optional: Exact P10 / P50 / P90 formula</summary>
        <p class="kpi-sub"><code>weekly_sigma = max(0.06, vol_20d_usd * sqrt(5))</code><br/>
        <code>P50 = spot_t1 + expected_shift_usd</code><br/>
        <code>P10 = P50 - 1.2816 * weekly_sigma</code>, <code>P90 = P50 + 1.2816 * weekly_sigma</code></p>
      </details>
    </section>
    """
    return _page_shell("Model Guide", "models.html", body, include_sim_js=True)


def build_all_pages(state: dict[str, object], *, write_overview: bool = False) -> None:
    """Write CSS/JS assets and live HTML pages; keep overview.html static unless requested."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    (ASSETS_DIR / "desk.css").write_text(DESK_CSS, encoding="utf-8")
    (ASSETS_DIR / "simulator.js").write_text(SIMULATOR_JS, encoding="utf-8")

    (DOCS_DIR / "index.html").write_text(_render_index(state), encoding="utf-8")
    (DOCS_DIR / "champion.html").write_text(_render_champion(state), encoding="utf-8")
    (DOCS_DIR / "research.html").write_text(_render_research(state), encoding="utf-8")
    (DOCS_DIR / "models.html").write_text(_render_models(), encoding="utf-8")

    overview_path = DOCS_DIR / "overview.html"
    if write_overview or not overview_path.exists():
        overview_path.write_text(_render_overview(), encoding="utf-8")
