"""Shared CSS and minimal JS assets for the dark-desk dashboard."""

DESK_CSS = """\
:root {
  --bg: #0b1118;
  --panel: #121b26;
  --panel-alt: #172230;
  --border: #253447;
  --text: #e6edf5;
  --muted: #8fa3b8;
  --accent: #38bdf8;
  --accent-dim: rgba(56, 189, 248, 0.14);
  --green: #34d399;
  --green-bg: rgba(52, 211, 153, 0.14);
  --amber: #fbbf24;
  --amber-bg: rgba(251, 191, 36, 0.14);
  --red: #f87171;
  --red-bg: rgba(248, 113, 113, 0.14);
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
  line-height: 1.55;
  font-size: 15px;
}

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  background: rgba(11, 17, 24, 0.92);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border);
}

.topbar-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 12px 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  letter-spacing: 0.2px;
  color: var(--text);
}

.brand-dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: var(--green);
  box-shadow: 0 0 10px rgba(52, 211, 153, 0.7);
}

.nav {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.nav a {
  color: var(--muted);
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 13.5px;
  font-weight: 500;
  border: 1px solid transparent;
}

.nav a:hover {
  color: var(--text);
  background: var(--panel);
  text-decoration: none;
}

.nav a.active {
  color: var(--accent);
  background: var(--accent-dim);
  border-color: rgba(56, 189, 248, 0.35);
}

.container {
  max-width: 1180px;
  margin: 0 auto;
  padding: 24px 20px 64px;
}

.hero {
  margin-bottom: 22px;
}

.hero h1 {
  margin: 0 0 6px;
  font-size: 28px;
  letter-spacing: -0.3px;
}

.hero p {
  margin: 0;
  color: var(--muted);
  max-width: 780px;
}

.banner {
  border-radius: 12px;
  padding: 14px 18px;
  margin-bottom: 20px;
  border: 1px solid var(--border);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.banner.green { background: var(--green-bg); border-color: rgba(52, 211, 153, 0.4); }
.banner.amber { background: var(--amber-bg); border-color: rgba(251, 191, 36, 0.4); }
.banner.red { background: var(--red-bg); border-color: rgba(248, 113, 113, 0.4); }
.banner.unknown { background: var(--panel-alt); border-color: var(--border); }

.seed-note {
  background: rgba(251, 191, 36, 0.08);
  border: 1px dashed rgba(251, 191, 36, 0.45);
  color: #fde68a;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 13px;
  margin-bottom: 18px;
}

.badge {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  font-family: var(--mono);
  letter-spacing: 0.3px;
}

.badge.green { background: var(--green-bg); color: var(--green); border: 1px solid rgba(52, 211, 153, 0.4); }
.badge.amber { background: var(--amber-bg); color: var(--amber); border: 1px solid rgba(251, 191, 36, 0.4); }
.badge.red { background: var(--red-bg); color: var(--red); border: 1px solid rgba(248, 113, 113, 0.4); }
.badge.blue { background: var(--accent-dim); color: var(--accent); border: 1px solid rgba(56, 189, 248, 0.35); }
.badge.muted { background: var(--panel-alt); color: var(--muted); border: 1px solid var(--border); }

.grid-4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

@media (max-width: 900px) {
  .grid-4, .grid-3, .grid-2 { grid-template-columns: 1fr; }
}

.card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 18px 20px;
  margin-bottom: 18px;
}

.kpi-label {
  color: var(--muted);
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  margin-bottom: 6px;
}

.kpi-value {
  font-size: 28px;
  font-weight: 700;
  font-family: var(--mono);
  line-height: 1.15;
}

.kpi-sub {
  color: var(--muted);
  font-size: 12.5px;
  margin-top: 6px;
}

h2 {
  margin: 0 0 12px;
  font-size: 18px;
  letter-spacing: -0.2px;
}

h3 {
  margin: 14px 0 6px;
  font-size: 15px;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

th, td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--muted);
  font-weight: 600;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.4px;
  white-space: nowrap;
}

tr:last-child td { border-bottom: none; }
td.num, th.num { text-align: right; font-family: var(--mono); }
.pos { color: var(--green); }
.neg { color: var(--red); }

.band-bar {
  margin: 12px 0 6px;
  height: 14px;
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
  font-size: 12.5px;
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
  font-size: 12.5px;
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
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
}

details {
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 14px;
  margin-top: 10px;
}

summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--text);
}

.footer {
  margin-top: 40px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 12.5px;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 10px;
}

code {
  font-family: var(--mono);
  background: var(--panel-alt);
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 12.5px;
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
