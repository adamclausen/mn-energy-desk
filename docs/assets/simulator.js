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
