"""Shared CSS and minimal JS assets for the dark-desk dashboard."""

DESK_CSS = """\
:root {
  --bg: #080c11;
  --panel: #0e141b;
  --panel-alt: #131b24;
  --border: #222f3e;
  --text: #e6edf5;
  --muted: #8295a8;
  --accent: #38bdf8;
  --accent-dim: rgba(56, 189, 248, 0.12);
  --green: #34d399;
  --green-bg: rgba(52, 211, 153, 0.12);
  --amber: #f59e0b;
  --amber-bg: rgba(245, 158, 11, 0.10);
  --red: #f87171;
  --red-bg: rgba(248, 113, 113, 0.12);
  --blue: #60a5fa;
  --purple: #a78bfa;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, Helvetica, Arial, sans-serif;
}

* { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--sans);
  line-height: 1.5;
  font-size: 14.5px;
}

a { color: var(--blue); text-decoration: none; }
a:hover { text-decoration: underline; }

.container {
  max-width: 1120px;
  margin: 0 auto;
  padding: 20px 20px 56px;
}

.desk-header {
  margin-bottom: 14px;
}

.desk-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.3px;
}

.desk-subtitle {
  margin: 3px 0 0;
  font-size: 13px;
  color: var(--muted);
}

.desk-meta {
  margin-top: 2px;
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--muted);
  letter-spacing: 0.3px;
}

.status-strip {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 10px 14px;
  margin-bottom: 12px;
  font-family: var(--mono);
  font-size: 12px;
  color: var(--text);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 14px;
}

.dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  margin-right: 4px;
  vertical-align: middle;
}
.dot.green { background: var(--green); }
.dot.amber { background: var(--amber); }
.dot.red { background: var(--red); }
.dot.muted { background: var(--muted); }

.nav-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
  padding: 6px 2px 12px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border);
  font-family: var(--mono);
  font-size: 12.5px;
}

.nav-row a {
  color: var(--muted);
  font-weight: 500;
}
.nav-row a:hover { color: var(--text); text-decoration: none; }
.nav-row a.nav-overview { color: var(--green); }
.nav-row a.nav-cockpit { color: var(--blue); }
.nav-row a.nav-champion { color: var(--amber); }
.nav-row a.active {
  text-decoration: underline;
  text-underline-offset: 4px;
  font-weight: 700;
}

.hero {
  margin-bottom: 18px;
}

.hero h1 {
  margin: 0 0 6px;
  font-size: 24px;
  letter-spacing: -0.3px;
}

.hero p {
  margin: 0;
  color: var(--muted);
  max-width: 780px;
}

.banner {
  border-radius: 6px;
  padding: 12px 16px;
  margin-bottom: 14px;
  border: 1px solid var(--border);
  border-left-width: 3px;
  background: var(--panel);
  font-size: 13.5px;
}

.banner.green { border-left-color: var(--green); background: var(--green-bg); }
.banner.amber { border-left-color: var(--amber); background: var(--amber-bg); }
.banner.red { border-left-color: var(--red); background: var(--red-bg); }
.banner.unknown { border-left-color: var(--muted); }

.banner-tag {
  font-family: var(--mono);
  font-weight: 700;
  font-size: 12px;
  margin-right: 8px;
}
.banner.green .banner-tag { color: var(--green); }
.banner.amber .banner-tag { color: var(--amber); }
.banner.red .banner-tag { color: var(--red); }
.banner.unknown .banner-tag { color: var(--muted); }

.seed-note {
  background: rgba(245, 158, 11, 0.08);
  border: 1px dashed rgba(245, 158, 11, 0.45);
  color: #fde68a;
  padding: 9px 13px;
  border-radius: 6px;
  font-size: 12.5px;
  margin-bottom: 12px;
}

.badge {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  font-family: var(--mono);
  letter-spacing: 0.3px;
}

.badge.green { background: var(--green-bg); color: var(--green); border: 1px solid rgba(52, 211, 153, 0.35); }
.badge.amber { background: var(--amber-bg); color: var(--amber); border: 1px solid rgba(245, 158, 11, 0.35); }
.badge.red { background: var(--red-bg); color: var(--red); border: 1px solid rgba(248, 113, 113, 0.35); }
.badge.blue { background: var(--accent-dim); color: var(--accent); border: 1px solid rgba(56, 189, 248, 0.35); }
.badge.muted { background: var(--panel-alt); color: var(--muted); border: 1px solid var(--border); }

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--panel);
  overflow: hidden;
  margin-bottom: 16px;
}

.kpi-cell {
  padding: 14px 16px;
  border-right: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}
.kpi-cell:nth-child(3n) { border-right: none; }
.kpi-cell:nth-last-child(-n+3) { border-bottom: none; }

.grid-4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

@media (max-width: 900px) {
  .kpi-grid { grid-template-columns: 1fr; }
  .kpi-cell { border-right: none; }
  .kpi-cell:nth-last-child(-n+3) { border-bottom: 1px solid var(--border); }
  .kpi-cell:last-child { border-bottom: none; }
  .grid-4, .grid-3, .grid-2 { grid-template-columns: 1fr; }
}

.card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 16px 18px;
  margin-bottom: 14px;
}

.kpi-label {
  color: var(--muted);
  font-family: var(--mono);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  margin-bottom: 5px;
}

.kpi-value {
  font-size: 26px;
  font-weight: 700;
  font-family: var(--mono);
  line-height: 1.15;
}

.kpi-sub {
  color: var(--muted);
  font-size: 12px;
  margin-top: 5px;
}

.detail-link {
  display: inline-block;
  margin-top: 4px;
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--blue);
}

h2 {
  margin: 0 0 10px;
  font-family: var(--mono);
  font-size: 13px;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  color: var(--text);
}

h3 {
  margin: 12px 0 6px;
  font-size: 15px;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

th, td {
  padding: 9px 10px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--muted);
  font-family: var(--mono);
  font-weight: 600;
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.45px;
  white-space: nowrap;
}

tr:last-child td { border-bottom: none; }
td.num, th.num { text-align: right; font-family: var(--mono); }
.pos { color: var(--green); }
.neg { color: var(--red); }
.m-spot { color: var(--muted); }
.m-base { color: var(--blue); }
.m-chal { color: var(--green); }
.m-champ { color: var(--amber); }

.band-bar {
  margin: 10px 0 6px;
  height: 12px;
  background: var(--panel-alt);
  border-radius: 999px;
  position: relative;
  border: 1px solid var(--border);
}

.band-fill {
  position: absolute;
  top: 2px;
  bottom: 2px;
  left: 12%;
  right: 12%;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(52, 211, 153, 0.55), rgba(56, 189, 248, 0.75), rgba(248, 113, 113, 0.55));
}

.band-labels {
  display: flex;
  justify-content: space-between;
  font-family: var(--mono);
  font-size: 12px;
  color: var(--muted);
}

.chart-box {
  width: 100%;
  overflow-x: auto;
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 10px;
  font-size: 12px;
  color: var(--muted);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.legend-swatch {
  width: 14px;
  height: 3px;
  border-radius: 2px;
}

.sim-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin: 14px 0;
}

@media (max-width: 780px) {
  .sim-grid { grid-template-columns: 1fr; }
}

.sim-field label {
  display: block;
  font-size: 12.5px;
  color: var(--muted);
  margin-bottom: 6px;
}

.sim-field input[type="range"] {
  width: 100%;
  accent-color: var(--accent);
}

.sim-out {
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 14px 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
}

details {
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 10px 14px;
  margin-top: 10px;
}

summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--text);
}

.footer {
  margin-top: 32px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-family: var(--mono);
  font-size: 11.5px;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 10px;
}

.brief-box {
  background: var(--panel);
  border: 1px solid var(--border);
  border-left: 3px solid var(--blue);
  border-radius: 6px;
  padding: 13px 16px;
  margin-bottom: 14px;
  font-size: 13.8px;
  line-height: 1.55;
  color: var(--text);
}

.brief-label {
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.6px;
  color: var(--blue);
  text-transform: uppercase;
  margin-bottom: 4px;
}

.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

@media (max-width: 900px) {
  .charts-grid { grid-template-columns: 1fr; }
}

.chart-card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 14px 16px;
}

.chart-card h3 {
  margin: 0 0 2px;
  font-family: var(--mono);
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: var(--text);
}

.chart-card .chart-sub {
  margin: 0 0 8px;
  font-size: 11.5px;
  color: var(--muted);
}

code {
  font-family: var(--mono);
  background: var(--panel-alt);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 12px;
  color: #cbd5e1;
}
"""

SIMULATOR_JS = """\
function updateSim() {
  const hedge = parseFloat(document.getElementById('sim-hedge').value);
  const lockPrice = parseFloat(document.getElementById('sim-lock').value);
  const spotPrice = parseFloat(document.getElementById('sim-spot').value);
  const load = 5000; // 5,000 MMBtu / week
  const friction = 0.04;

  document.getElementById('sim-hedge-val').textContent = hedge.toFixed(0) + '%';
  document.getElementById('sim-lock-val').textContent = '$' + lockPrice.toFixed(2);
  document.getElementById('sim-spot-val').textContent = '$' + spotPrice.toFixed(2);

  const ratio = hedge / 100.0;
  const spotBill = spotPrice * load;
  const hedgedUnit = ratio * lockPrice + (1 - ratio) * spotPrice + ratio * friction;
  const hedgedBill = hedgedUnit * load;
  const savings = spotBill - hedgedBill;

  document.getElementById('out-spot-bill').textContent = '$' + spotBill.toLocaleString(undefined, {maximumFractionDigits: 0});
  document.getElementById('out-hedged-bill').textContent = '$' + hedgedBill.toLocaleString(undefined, {maximumFractionDigits: 0});
  const savEl = document.getElementById('out-savings');
  savEl.textContent = (savings >= 0 ? '+$' : '-$') + Math.abs(savings).toLocaleString(undefined, {maximumFractionDigits: 0});
  savEl.className = 'kpi-value ' + (savings >= 0 ? 'pos' : 'neg');
}
window.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('sim-hedge')) {
    ['sim-hedge', 'sim-lock', 'sim-spot'].forEach(id => {
      document.getElementById(id).addEventListener('input', updateSim);
    });
    updateSim();
  }
});
"""
