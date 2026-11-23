'use strict';

const STAT_CODES = ['DIV', 'RET', 'FEE', 'CON', 'DSC', 'RSK'];
const $ = (id) => document.getElementById(id);

const pct = (v, digits = 2) =>
  v === null || v === undefined ? '—' : `${(v * 100).toFixed(digits)}%`;
const inr = (v) =>
  v === null || v === undefined ? '—' : `₹${Number(v).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const num = (v, digits = 2) =>
  v === null || v === undefined ? '—' : Number(v).toFixed(digits);

function piiHits(text) {
  const patterns = [
    ['email', /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/],
    ['pan', /\b[A-Z]{5}\d{4}[A-Z]\b/],
    ['mobile', /(?<!\d)[6-9]\d{9}(?!\d)/],
  ];
  return patterns.filter(([, re]) => re.test(text)).map(([name]) => name);
}

function setStatus(message, isError = false) {
  const el = $('status');
  el.textContent = message;
  el.className = isError ? 'error' : '';
}

function metric(label, value) {
  const div = document.createElement('div');
  div.className = 'metric';
  const dt = document.createElement('dt');
  dt.textContent = label;
  const dd = document.createElement('dd');
  dd.textContent = value ?? '—';
  div.append(dt, dd);
  return div;
}

function renderStats(result) {
  const grid = $('stats-grid');
  grid.replaceChildren();
  const labels = result.stat_labels || {};
  for (const code of STAT_CODES) {
    const value = result.stats?.[code] ?? null;
    const tile = document.createElement('div');
    tile.className = 'stat' + (value === null ? '' : value < 40 ? ' low' : value < 60 ? ' mid' : '');

    const top = document.createElement('div');
    top.className = 'stat-top';
    const codeEl = document.createElement('span');
    codeEl.className = 'stat-code';
    codeEl.textContent = code;
    const scoreEl = document.createElement('span');
    scoreEl.className = 'stat-score';
    scoreEl.textContent = value === null ? '—' : String(value);
    top.append(codeEl, scoreEl);

    const label = document.createElement('p');
    label.className = 'stat-label';
    label.textContent = labels[code] || code;

    const bar = document.createElement('div');
    bar.className = 'bar';
    const fill = document.createElement('i');
    fill.style.width = `${value ?? 0}%`;
    bar.append(fill);

    tile.append(top, label, bar);
    grid.append(tile);
  }
}

function renderAnalytics(result) {
  const a = result.analytics || {};
  const grid = $('analytics-grid');
  grid.replaceChildren();
  const items = [
    ['Portfolio XIRR', pct(a.xirr?.rate)],
    ['Benchmark XIRR', pct(a.benchmark?.benchmark_xirr?.rate)],
    ['Excess return', pct(a.excess_return)],
    ['Weighted TER', pct(a.fees?.weighted_ter)],
    ['Annual cost', inr(a.fees?.annual_cost_inr)],
    ['Top-10 stock share', pct(a.concentration?.top10_share)],
    ['SIPs tagged', a.discipline?.sip_count ?? '—'],
    ['Annualised vol', pct(a.volatility?.annualized_vol)],
    ['Daily observations', a.volatility?.daily_obs ?? '—'],
  ];
  for (const [label, value] of items) grid.append(metric(label, value));
}

function renderNotes(result) {
  const body = $('notes-body');
  body.replaceChildren();
  const sections = [
    ['Warnings', result.warnings || []],
    ['Data needs', result.data_needs || []],
    ['Unmapped schemes', (result.unmapped_schemes || []).map((u) => `${u.scheme_name}: ${u.reason}`)],
  ];
  for (const [title, rows] of sections) {
    if (!rows.length) continue;
    const h = document.createElement('h4');
    h.textContent = title;
    const ul = document.createElement('ul');
    for (const row of rows) {
      const li = document.createElement('li');
      li.textContent = row;
      ul.append(li);
    }
    body.append(h, ul);
  }
  if (!body.childElementCount) body.textContent = 'No warnings or data needs.';
}

function render(result) {
  $('overall').textContent = result.overall ?? '—';
  document.querySelector('.rating-ring').style.setProperty('--pct', result.overall ?? 0);
  $('tier').textContent = result.tier || '—';
  $('archetype').textContent = result.archetype || '—';
  $('composition').textContent = result.composition || 'mixed';
  $('schema-version').textContent = `schema ${result.schema_version || '—'}`;
  $('as-of').textContent = result.as_of || '—';
  $('source').textContent = result.source || '—';
  $('n-schemes').textContent = result.n_schemes ?? '—';
  renderStats(result);
  renderAnalytics(result);
  renderNotes(result);
  $('card').hidden = false;
}

function accept(text) {
  const hits = piiHits(text);
  if (hits.length) {
    setStatus(`Refusing to render: PII-like patterns ${hits.join(', ')}.`, true);
    return;
  }
  let result;
  try {
    result = JSON.parse(text);
  } catch (_) {
    setStatus('That file is not valid JSON.', true);
    return;
  }
  if (!result || result.stats === undefined || result.overall === undefined) {
    setStatus('That JSON is not an engine Result.', true);
    return;
  }
  render(result);
  setStatus('Loaded locally.');
}

$('file-input').addEventListener('change', async (event) => {
  const file = event.target.files?.[0];
  if (file) accept(await file.text());
});

const zone = $('drop-zone');
zone.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('drag'); });
zone.addEventListener('dragleave', () => zone.classList.remove('drag'));
zone.addEventListener('drop', async (e) => {
  e.preventDefault();
  zone.classList.remove('drag');
  const file = e.dataTransfer?.files?.[0];
  if (file) accept(await file.text());
});

$('sample-button').addEventListener('click', async () => {
  try {
    const response = await fetch('sample-result.json');
    if (!response.ok) throw new Error(String(response.status));
    accept(await response.text());
  } catch (_) {
    setStatus('Serve this folder over HTTP (python -m http.server) to load the sample, or choose the JSON file directly.', true);
  }
});
