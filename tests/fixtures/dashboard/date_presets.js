// Writes tests/fixtures/dashboard/date_presets.json: what datePreset() in the JS client returns for each preset on fixed dates.
// tests/test_dashboard_date_preset.py checks the Python port against it. Run: node tests/fixtures/dashboard/date_presets.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const src = fs.readFileSync(path.join(__dirname, '..', '..', '..', 'skills', 'strategy-dashboard', 'scripts', 'strategy-dashboard-client.js'), 'utf8');
const ctx = vm.createContext({ window: {}, console, btoa, URLSearchParams, crypto: {}, XMLHttpRequest: function () {}, Headers: function () {} });
vm.runInContext(src + ';globalThis.__datePreset = datePreset;', ctx);

// Month ends, a leap day, a Sunday and New Year's Eve (months 1-based here).
const dates = [[2026, 12, 1], [2026, 3, 31], [2024, 2, 29], [2026, 1, 4], [2025, 12, 31]];
const specs = ['today', 'yesterday', 'mtd', 'qtd', 'ytd', 'last 7 days', 'next 3 days', 'last 2 weeks', 'next 1 week',
  'last 3 months', 'next 2 months', 'last 1 quarter', 'next 2 quarters', 'last 1 year', 'next 2 years'];
const out = [];
for (const [y, m, d] of dates) for (const spec of specs) out.push({ today: [y, m, d], spec, want: ctx.__datePreset(spec, new Date(y, m - 1, d)) });
fs.writeFileSync(path.join(__dirname, 'date_presets.json'), JSON.stringify(out, null, 1) + '\n');
console.log(`wrote ${out.length} cases to tests/fixtures/dashboard/date_presets.json`);
