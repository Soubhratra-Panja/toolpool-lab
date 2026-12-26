'use strict';
const $ = (id) => document.getElementById(id);
const val = (id) => $(id).valueAsNumber;
const text = (id, value) => {
  $(id).textContent = value;
};
const fmt = (n) => n.toLocaleString('en-US');
const percent = (x) => (x === null ? '—' : x.toFixed(1) + '%');
const output = (parent, tag, txt) => {
  const node = document.createElement(tag);
  node.textContent = txt;
  parent.append(node);
  return node;
};
const policy = (prefix, label) => ({
  label,
  copies: val(prefix + '-copies'),
  loan_days: val(prefix + '-loan'),
  repair_days: val(prefix + '-repair'),
  repair_probability: val(prefix + '-risk') / 100,
});
function scenario() {
  return {
    days: val('days'),
    daily_rate: val('demand'),
    patience_days: val('patience'),
    trials: val('trials'),
    seed: val('seed'),
    baseline: policy('a', 'Current'),
    candidate: policy('b', 'Proposed'),
    capacity: {
      target_fill: val('target'),
      trial_percent: val('reliability'),
      max_copies: val('max'),
    },
  };
}
let result, config;
function inspect(i) {
  const rate = result.rates[i];
  text(
    'result',
    i +
      1 +
      (i ? ' copies' : ' copy') +
      '   ·   ' +
      percent(rate) +
      ' of trials meet the fill target   ·   ' +
      (rate >= config.capacity.trial_percent ? 'Pass' : 'Below target'),
  );
  Array.from($('bars').children).forEach((btn, j) =>
    btn.setAttribute('aria-pressed', String(i === j)),
  );
}
function render() {
  const { pairs, minimum, rates, totals, delta } = result;
  const [a, b] = totals;
  const target = config.capacity;
  text('volume', fmt(a.requests) + ' requests  /  ' + config.trials + ' trials');
  text('base', percent(a.fill));
  text('next', percent(b.fill));
  $('left').style.width = (a.fill || 0) + '%';
  $('right').style.width = (b.fill || 0) + '%';
  text('delta', delta === null ? '—' : (delta > 0 ? '+' : '') + delta.toFixed(1));
  text(
    'minimum',
    !pairs.length
      ? 'No demand'
      : !minimum
        ? 'Target unmet'
        : minimum + (minimum === 1 ? ' copy' : ' copies') + ' needed',
  );
  text(
    'goal',
    'Fill at least ' +
      target.target_fill +
      '% of requests in ' +
      target.trial_percent +
      '% of trials with demand.',
  );
  $('limit').style.bottom = target.trial_percent + '%';
  const bars = $('bars');
  bars.replaceChildren();
  for (const [i, rate] of rates.entries()) {
    const button = output(bars, 'button', '');
    button.title = i + 1 + ' tools · ' + percent(rate) + ' of trials';
    button.setAttribute('aria-label', button.title);
    const bar = output(button, 'i', '');
    bar.className = rate >= target.trial_percent ? 'pass' : '';
    bar.style.height = rate + '%';
    if (rates.length < 17 || !i || i + 1 === rates.length || (i + 1) % 3 === 0)
      output(button, 'small', i + 1);
    button.onclick = () => inspect(i);
  }
  if (rates.length) inspect((minimum || rates.length) - 1);
  else text('result', 'No trial had requests. Increase demand or days.');
  const table = $('rows');
  table.replaceChildren();
  for (const [title, show] of [
    ['Loans made', (r) => fmt(r.served)],
    ['Unfilled requests', (r) => fmt(r.requests - r.served)],
    ['Immediate loans', (r) => fmt(r.immediate)],
    ['Mean wait per loan', (r) => (r.wait === null ? '—' : r.wait.toFixed(2) + ' days')],
    ['Repairs', (r) => fmt(r.repairs)],
  ]) {
    const tr = output(table, 'tr', '');
    output(tr, 'th', title);
    output(tr, 'td', show(a));
    output(tr, 'td', show(b));
  }
  text('status', pairs.length + ' trials with demand · Seed ' + config.seed);
}
function refresh() {
  text('daily', val('demand').toFixed(1));
  $('csv').disabled = $('save').disabled = true;
  document.querySelector('article').inert = true;
  text('status', 'Run the simulation to update results.');
}
function run() {
  refresh();
  if (!$('controls').reportValidity()) return;
  const cfg = scenario();
  if (cfg.days * cfg.daily_rate * cfg.trials * cfg.capacity.max_copies > 10000000) {
    text(
      'status',
      'Reduce trials, daily demand or the inventory search range to keep the simulation under 10 million expected allocations.',
    );
    return;
  }
  $('controls').inert = true;
  $('reset').disabled = true;
  text('status', 'Running paired trials…');
  requestAnimationFrame(() =>
    setTimeout(() => {
      try {
        config = cfg;
        result = Toolpool.run(cfg);
        render();
        $('save').disabled = false;
        $('csv').disabled = !result.pairs.length;
        document.querySelector('article').inert = false;
      } catch (err) {
        text('status', err.message);
      } finally {
        $('controls').inert = false;
        $('reset').disabled = false;
      }
    }, 0),
  );
}
function download(name, content, type) {
  const a = document.createElement('a');
  a.download = name;
  a.href = URL.createObjectURL(new Blob([content], { type }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
$('save').onclick = () =>
  download('scenario.json', JSON.stringify(config, null, 2) + '\n', 'application/json');
$('csv').onclick = () =>
  download(
    'trial-fill-rates.csv',
    [
      'Trial_with_demand,Current_percent,Proposed_percent,Change_points',
      ...result.pairs.map(([a, b], i) => [i + 1, a, b, b - a].join(',')),
    ].join('\r\n'),
    'text/csv',
  );
$('controls').oninput = refresh;
$('controls').onsubmit = (e) => {
  e.preventDefault();
  run();
};
$('reset').onclick = () => {
  $('controls').reset();
  run();
};
run();
