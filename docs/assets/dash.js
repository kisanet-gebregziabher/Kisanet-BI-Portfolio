// Shared dashboard helpers (Chart.js 4). Data comes from data.js (window.DATA), built by common/build.py.
const C = { s1: '#2A6CB0', s2: '#C27A1E', s3: '#2E9474', ink: '#1C2333', ink2: '#5A6070', rule: '#E2DDD2', surface: '#FBF9F4' };
const SERIES = [C.s1, C.s2, C.s3];   // validated order; never more than 3 series per chart

Chart.defaults.font.family = '-apple-system, "Segoe UI", Helvetica, Arial, sans-serif';
Chart.defaults.font.size = 12;
Chart.defaults.color = C.ink2;
Chart.defaults.borderColor = C.rule;
Chart.defaults.plugins.legend.labels.boxWidth = 10;
Chart.defaults.plugins.legend.labels.boxHeight = 10;
Chart.defaults.plugins.legend.align = 'start';
Chart.defaults.plugins.tooltip.backgroundColor = C.ink;
Chart.defaults.plugins.tooltip.padding = 10;
Chart.defaults.animation = false;

const fmt = {
  usd: v => '$' + Math.round(v).toLocaleString('en-US'),
  usdK: v => Math.abs(v) >= 1e6 ? '$' + (v / 1e6).toFixed(1) + 'M' : '$' + Math.round(v / 1e3) + 'K',
  int: v => Math.round(v).toLocaleString('en-US'),
  pct: v => (v > 0 ? '' : '') + v.toFixed(1) + '%',
  num: v => v.toLocaleString('en-US'),
};

function kpis(el, items) {
  document.querySelector(el).innerHTML = items.map(k =>
    `<div class="kpi"><div class="label">${k.label}</div><div class="value">${k.value}</div>${k.sub ? `<div class="sub">${k.sub}</div>` : ''}</div>`
  ).join('');
}

// Adds a collapsible data table under a chart: identity is never color-only, and the numbers are reachable.
function tableView(canvasId, rows, cols) {
  const card = document.getElementById(canvasId).closest('.card');
  const head = cols.map(c => `<th class="${c.num ? 'num' : ''}">${c.label}</th>`).join('');
  const body = rows.map(r => '<tr>' + cols.map(c =>
    `<td class="${c.num ? 'num' : ''}">${c.f ? c.f(r[c.key]) : (r[c.key] ?? '—')}</td>`).join('') + '</tr>').join('');
  card.insertAdjacentHTML('beforeend', `<details><summary>View data</summary><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></details>`);
}

function lineChart(id, labels, series, yFmt, opts = {}) {
  return new Chart(document.getElementById(id), {
    type: 'line',
    data: { labels, datasets: series.map((s, i) => ({
      label: s.label, data: s.data, borderColor: s.color || SERIES[i], backgroundColor: s.color || SERIES[i],
      borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, pointHoverBorderColor: C.surface, pointHoverBorderWidth: 2,
      tension: 0, borderDash: s.dash || [], spanGaps: true,
    })) },
    options: {
      maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
      plugins: { legend: { display: series.length > 1 },
        tooltip: { callbacks: { label: c => ` ${c.dataset.label}: ${c.raw == null ? '—' : yFmt(c.raw)}` } },
        ...(opts.plugins || {}) },
      scales: {
        x: { grid: { display: false }, ticks: { maxTicksLimit: opts.xTicks || 10, maxRotation: 0 } },
        y: { beginAtZero: opts.zero ?? false, grid: { color: C.rule }, border: { display: false },
             ticks: { callback: yFmt, maxTicksLimit: 6 } },
      },
    },
  });
}

function barChart(id, labels, series, yFmt, opts = {}) {
  const horizontal = !!opts.horizontal;
  const valueAxis = { beginAtZero: true, grid: { color: C.rule }, border: { display: false },
                      ticks: { callback: yFmt, maxTicksLimit: 6 } };
  const catAxis = { grid: { display: false }, ticks: { autoSkip: false } };
  return new Chart(document.getElementById(id), {
    type: 'bar',
    data: { labels, datasets: series.map((s, i) => ({
      label: s.label, data: s.data, backgroundColor: s.colors || s.color || SERIES[i],
      borderRadius: 4, borderSkipped: 'start', borderColor: C.surface, borderWidth: 1,
      maxBarThickness: 34, categoryPercentage: 0.75, barPercentage: 0.9,
    })) },
    options: {
      indexAxis: horizontal ? 'y' : 'x', maintainAspectRatio: false,
      plugins: { legend: { display: series.length > 1 },
        tooltip: { callbacks: { label: c => ` ${c.dataset.label}: ${yFmt(c.raw)}` } } },
      scales: horizontal ? { x: valueAxis, y: catAxis } : { x: catAxis, y: valueAxis },
    },
  });
}
