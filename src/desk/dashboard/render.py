"""Render all 5 dark-desk HTML dashboard pages into docs/."""

from __future__ import annotations

import html
from pathlib import Path

from desk.config import ASSETS_DIR, DOCS_DIR
from desk.dashboard.assets import DESK_CSS, SIMULATOR_JS
from desk.features import FEATURE_CATALOG

NAV_ITEMS = [
    ("index.html", "Live Cockpit"),
    ("overview.html", "Overview"),
    ("champion.html", "Champion"),
    ("research.html", "Research Lab"),
    ("models.html", "Model Guide"),
]


def _page_shell(title: str, active: str, body: str, *, include_sim_js: bool = False) -> str:
    nav_html = "\n".join(
        f'<a href="{href}" class="{"active" if href == active else ""}">{label}</a>'
        for href, label in NAV_ITEMS
    )
    js_tag = '\n<script src="assets/simulator.js"></script>' if include_sim_js else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} — MN Energy Procurement Desk</title>
  <link rel="stylesheet" href="assets/desk.css" />
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand"><span class="brand-dot"></span> MN Energy Desk <span class="badge muted">PAPER</span></div>
      <nav class="nav">{nav_html}</nav>
    </div>
  </header>
  <main class="container">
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
    badge_cls = status if status in ("green", "amber", "red") else "muted"

    any_seeded = any("seeded" in v for v in sources.values())
    seed_banner = (
        '<div class="seed-note"><strong>Initial Seed Mode:</strong> '
        'No API keys are configured yet, so feeds marked <code>seeded</code> use deterministic placeholder history '
        'to demonstrate the full pipeline. Add <code>EIA_API_KEY</code> and run live to switch to real public data.</div>'
        if any_seeded
        else ""
    )

    model_rows = []
    for key in ("spot_benchmark", "baseline_seasonal", "challenger_storage_weather", "ensemble_vol_sized"):
        m = metrics[key]
        c = calls[key]
        sav = float(m["total_savings_usd"])  # type: ignore[arg-type]
        sav_cls = "pos" if sav > 0 else ("neg" if sav < 0 else "")
        model_rows.append(
            f"<tr>"
            f"<td><strong>{html.escape(str(m['display_name']))}</strong></td>"
            f"<td class='num'>{float(c['hedge_ratio']) * 100:.0f}%</td>"  # type: ignore[arg-type]
            f"<td class='num {sav_cls}'>{_fmt_usd(sav, signed=True)}</td>"
            f"<td class='num'>{float(m['sharpe']):.2f}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{float(m['ex_outlier_sharpe']):.2f}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{_fmt_usd(float(m['max_drawdown_usd']))}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{float(m['cost_vol_reduction_pct']):.1f}%</td>"  # type: ignore[arg-type]
            f"</tr>"
        )

    ledger_rows = []
    for row in reversed(ledger[-10:]):
        ledger_rows.append(
            f"<tr>"
            f"<td>{html.escape(str(row['decision_date']))}</td>"
            f"<td class='num'>${float(row['spot_t1']):.2f}</td>"  # type: ignore[arg-type]
            f"<td class='num'>{float(row['champion_hedge_ratio']) * 100:.0f}%</td>"  # type: ignore[arg-type]
            f"<td class='num'>${float(row['champion_p10']):.2f} / ${float(row['champion_p50']):.2f} / ${float(row['champion_p90']):.2f}</td>"  # type: ignore[arg-type]
            f"<td><span class='badge {str(row['risk_status']).lower() if str(row['risk_status']).lower() in ('green','amber','red') else 'muted'}'>{html.escape(str(row['risk_status']))}</span></td>"
            f"<td>{html.escape(str(row['data_mode']))}</td>"
            f"</tr>"
        )

    body = f"""
    <section class="hero">
      <h1>Live Procurement Cockpit</h1>
      <p>Decision date <code>{state['decision_date']}</code> · Cutoff <code>{state['cutoff_ct']} AM CT</code> ·
      Reference load <code>5,000 MMBtu/week</code> · Friction <code>${state['friction_usd_mmbtu']:.2f}/MMBtu</code></p>
    </section>

    {seed_banner}

    <div class="banner {status if status in ('green','amber','red','unknown') else 'unknown'}">
      <div>
        <span class="badge {badge_cls}">RISK BRIEF: {html.escape(str(brief['status']))}</span>
        <strong style="margin-left:10px;">{html.escape(str(brief['headline']))}</strong>
        <div class="kpi-sub" style="margin-top:4px;">{html.escape(str(brief['detail']))}</div>
      </div>
      <div class="kpi-sub">Updated {html.escape(str(brief['checked_at_utc']))}</div>
    </div>

    <div class="grid-4">
      <div class="card">
        <div class="kpi-label">Champion Hedge Call</div>
        <div class="kpi-value">{float(champ['hedge_ratio']) * 100:.0f}%</div>
        <div class="kpi-sub">{'Drawdown brake ON' if champ['brake_engaged'] else 'Normal risk sizing'}</div>
      </div>
      <div class="card">
        <div class="kpi-label">Prior Spot (T-1 Close)</div>
        <div class="kpi-value">${float(feats['spot_t1']):.2f}</div>
        <div class="kpi-sub">Henry Hub · as of {html.escape(str(feats['spot_as_of_date']))}</div>
      </div>
      <div class="card">
        <div class="kpi-label">Backtest Savings vs. Spot</div>
        <div class="kpi-value {'pos' if float(champ_m['total_savings_usd']) >= 0 else 'neg'}">{_fmt_usd(float(champ_m['total_savings_usd']), signed=True)}</div>
        <div class="kpi-sub">Net of ${float(champ_m['friction_paid_usd']):,.0f} friction</div>
      </div>
      <div class="card">
        <div class="kpi-label">Storage vs. 5-Yr Norm</div>
        <div class="kpi-value">{float(feats['storage_vs_5yr_pct']) * 100:+.1f}%</div>
        <div class="kpi-sub">5d HDD anom: {float(feats['fwd_hdd_anom_5d']):+.1f}</div>
      </div>
    </div>

    <section class="card">
      <h2>Next 5-Day Price-Risk Band (P10 / P50 / P90)</h2>
      <p class="kpi-sub" style="margin-top:0;">{html.escape(str(champ['rationale']))}</p>
      <div class="band-bar"><div class="band-fill"></div></div>
      <div class="band-labels">
        <span>P10 (low case): ${float(champ['p10_usd']):.2f}/MMBtu</span>
        <span style="color:var(--text);"><strong>P50 (expected): ${float(champ['p50_usd']):.2f}/MMBtu</strong></span>
        <span>P90 (high case): ${float(champ['p90_usd']):.2f}/MMBtu</span>
      </div>
    </section>

    <section class="card">
      <h2>Model Race Table (Walk-Forward, Net of Friction)</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th class="num">Today Call</th>
              <th class="num">Total Savings</th>
              <th class="num">Sharpe</th>
              <th class="num">Ex-Outlier Sharpe</th>
              <th class="num">Max DD</th>
              <th class="num">Cost Vol Reduction</th>
            </tr>
          </thead>
          <tbody>{''.join(model_rows)}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Recent Paper Ledger Entries</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Decision Date</th>
              <th class="num">Spot (T-1)</th>
              <th class="num">Champion Hedge</th>
              <th class="num">P10 / P50 / P90</th>
              <th>Risk</th>
              <th>Data Mode</th>
            </tr>
          </thead>
          <tbody>{''.join(ledger_rows)}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Feed Status</h2>
      <div class="grid-4" style="margin-bottom:0;">
        <div><div class="kpi-label">Spot Prices</div><code>{html.escape(sources['spot'])}</code></div>
        <div><div class="kpi-label">Gas Storage</div><code>{html.escape(sources['storage'])}</code></div>
        <div><div class="kpi-label">Midwest Weather</div><code>{html.escape(sources['weather'])}</code></div>
        <div><div class="kpi-label">Pipeline Notices</div><code>{html.escape(sources['risk_brief'])}</code></div>
      </div>
    </section>
    """
    return _page_shell("Live Cockpit", "index.html", body)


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
      <h2>Cumulative Savings vs. Buying Spot (Net of Friction)</h2>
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
              <th class="num">Savings</th>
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
            <tr><td><strong>Henry Hub</strong></td><td>The benchmark U.S. pricing hub in Louisiana used to price most gas contracts and hedges.</td></tr>
            <tr><td><strong>HDD / CDD</strong></td><td>Heating / Cooling Degree Days — how far daily average temperature sits below or above 65°F.</td></tr>
            <tr><td><strong>OFO</strong></td><td>Operational Flow Order — a pipeline alert telling shippers to balance gas in vs. gas out during tight conditions.</td></tr>
            <tr><td><strong>Sharpe / Calmar</strong></td><td>Scorecards asking: “How much steady benefit did we get relative to the bumps (volatility or worst drawdown)?”</td></tr>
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
