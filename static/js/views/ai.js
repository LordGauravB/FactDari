// AI & app: what the AI cost and did, the questions it wrote, and the
// latest calls. Costs are what OpenRouter or the provider reported per call.
import { h } from '../dom.js';
import { section, needs, withTable, limited, statusText, fig, pageTitle } from '../ui/sections.js';
import { dataTable } from '../ui/table.js';
import { columnChart } from '../charts/columns.js';
import { barList } from '../charts/bars.js';
import { monthLabel, monthRange } from '../lib/dates.js';
import {
  formatDateTime, formatDuration, formatMs, formatNumber, formatPercent, formatUSD, plural,
} from '../lib/format.js';

const AI = '/api/ai?range=all';
const TODAY = '/api/today';

const OPERATION_LABELS = {
  QUESTION_GENERATION: 'Question generation',
  EXPLANATION: 'Explanations',
};

const FACT_CHARS = 100;

function clip(text) {
  const s = String(text || '');
  return s.length >= FACT_CHARS ? `${s.trimEnd()}…` : s;
}

function operationLabel(op) {
  return OPERATION_LABELS[op] || String(op || 'Other').toLowerCase().replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
}

export default {
  title: 'AI & app',
  endpoints: () => [AI, TODAY],
  render(results, ctx) {
    return h('div', { class: 'view-ai' },
      pageTitle('AI & app', { symbol: 'Si', number: 14, tone: 'ai' }),
      needs(results, [AI], ctx.retry, (ai) => {
        const k = ai.kpis || {};
        if (!k.calls) {
          return h('p', { class: 'state-message', text: 'No AI calls yet. Ask for an explanation in the widget, or let it write questions, and the cost and timings show up here.' });
        }
        return [
          headline(ai),
          operationsSection(ai),
          monthlySection(ai),
          modelsSection(ai),
          questionsSection(ai, results[TODAY]?.data),
          recentSection(ai),
        ];
      }));
  },
};

/** Calls that failed, counted, never rounded away: 1 of 758 is not "100%". */
export function failedCalls(ai) {
  const ops = ai.byOperation || [];
  const calls = ai.kpis?.calls || 0;
  if (ops.length && ops.every((o) => Number.isFinite(o.successes))) {
    return calls - ops.reduce((sum, o) => sum + o.successes, 0);
  }
  return Math.round(calls * (1 - (ai.kpis?.successRate ?? 100) / 100));
}

function headline(ai) {
  const k = ai.kpis;
  const lat = ai.latency || {};
  const failed = failedCalls(ai);
  return statusText(
    fig(`${formatUSD(k.totalCost)} spent on AI`), ' across ', fig(plural(k.calls, 'call')),
    `, about ${formatUSD(k.totalCost / k.calls)} a call, billed in US dollars as the providers charge. `,
    failed ? fig(`${formatNumber(failed)} failed`) : 'None failed', failed ? '; the rest succeeded. ' : '. ',
    'A typical response took ', fig(formatMs(lat.avgMs ?? k.avgLatencyMs)),
    lat.p95Ms ? `, and the slowest 5% took ${formatMs(lat.p95Ms)} or more. ` : '. ',
    fig(formatNumber(k.totalTokens)), ' tokens were sent and received.');
}

function operationsSection(ai) {
  const ops = ai.byOperation || [];
  if (!ops.length) return null;
  const table = dataTable({
    caption: 'What the AI did',
    columns: [
      { key: 'operation', label: 'Task', render: (o) => operationLabel(o.operation) },
      { key: 'calls', label: 'Calls', type: 'number', render: (o) => formatNumber(o.calls) },
      { key: 'successes', label: 'Succeeded', type: 'number', render: (o) => (o.successes === undefined ? '—' : formatNumber(o.successes)) },
      { key: 'cost', label: 'Cost', type: 'number', render: (o) => formatUSD(o.cost) },
      { key: 'perCall', label: 'Per call', type: 'number', render: (o) => formatUSD(o.calls ? o.cost / o.calls : null), value: (o) => (o.calls ? o.cost / o.calls : 0) },
      { key: 'avgLatencyMs', label: 'Typical response', type: 'number', render: (o) => formatMs(o.avgLatencyMs) },
      { key: 'tokens', label: 'Tokens', type: 'number', render: (o) => formatNumber(o.tokens) },
    ],
    rows: ops,
  });
  const total = ops.reduce((a, o) => a + o.cost, 0);
  return section({
    title: 'What the AI did',
    summary: ops.length > 1 ? `${operationLabel(ops[0].operation)} made ${formatPercent(ops[0].calls / ops.reduce((a, o) => a + o.calls, 0))} of calls.` : null,
  },
  barList(ops.map((o) => ({
    label: operationLabel(o.operation), value: o.cost, display: formatUSD(o.cost),
    note: `${formatPercent(total ? o.cost / total : 0)} of spend`,
  })), { label: 'Cost by task', tone: 'ai' }),
  table);
}

function monthlySection(ai) {
  const rows = ai.monthly || [];
  if (!rows.length) return null;
  const byMonth = new Map(rows.map((r) => [r.month, r]));
  const months = monthRange(rows[0].month, (ai.asOf || rows[rows.length - 1].month).slice(0, 7))
    .map((m) => byMonth.get(m) || { month: m, calls: 0, cost: 0 });
  const items = months.map((m) => ({
    value: m.cost,
    label: monthLabel(m.month),
    readout: m.calls ? [formatUSD(m.cost), monthLabel(m.month), plural(m.calls, 'call')] : ['No calls', monthLabel(m.month)],
  }));
  const chart = columnChart(items, {
    label: 'AI spend each month, US dollars', height: 140, tone: 'ai', labels: true,
    formatValue: (v) => formatUSD(v, 2), formatLabel: (v) => formatUSD(v, 4),
    ticks: months.map((m, i) => {
      const n = Number(m.month.slice(5, 7));
      return { index: i, label: i === 0 || n === 1 ? monthLabel(m.month) : monthLabel(m.month).slice(0, 3), align: 'center' };
    }),
  });
  const peak = months.reduce((a, b) => (b.cost > a.cost ? b : a), months[0]);
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'AI spend each month',
    columns: [
      { key: 'month', label: 'Month', render: (m) => monthLabel(m.month) },
      { key: 'calls', label: 'Calls', type: 'number', render: (m) => formatNumber(m.calls) },
      { key: 'cost', label: 'Cost', type: 'number', render: (m) => formatUSD(m.cost) },
    ],
    rows: months,
  }));
  return section({
    title: 'Cost by month',
    summary: `The most was ${formatUSD(peak.cost)}, in ${monthLabel(peak.month)}.`,
    actions: button,
  }, chart, table);
}

function modelsSection(ai) {
  const models = ai.byModel || [];
  if (!models.length) return null;
  const top = models[0];
  const total = models.reduce((a, m) => a + m.calls, 0);
  return section({
    title: 'Models and providers',
    summary: `${formatPercent(top.calls / total)} of calls went to ${top.model} through ${top.provider}.`,
  }, dataTable({
    caption: 'Calls by model and provider',
    columns: [
      { key: 'model', label: 'Model' },
      { key: 'provider', label: 'Provider' },
      { key: 'calls', label: 'Calls', type: 'number', render: (m) => formatNumber(m.calls) },
      { key: 'cost', label: 'Cost', type: 'number', render: (m) => formatUSD(m.cost) },
      { key: 'avgLatencyMs', label: 'Typical response', type: 'number', render: (m) => formatMs(m.avgLatencyMs) },
    ],
    rows: models,
  }));
}

function questionsSection(ai, today) {
  const q = ai.questions;
  if (!q) return null;
  const due = (today?.dueForRefresh || []).slice(0, 8);
  return section({
    title: 'Questions',
    summary: 'Each fact gets a fresh set of questions every 50 reviews.',
  },
  statusText(
    fig(formatNumber(q.generated)), ' questions written for ', fig(plural(q.factsCovered, 'fact')),
    ', shown ', fig(plural(q.shown, 'time')), '. ',
    q.neverShown ? `${plural(q.neverShown, 'question')} have not come up yet. ` : 'Every question has come up. ',
    q.avgReadSeconds ? ['A question takes ', fig(formatDuration(q.avgReadSeconds)), ' to read, on average.'] : ''),
  due.length ? h('h3', { class: 'sub-title', text: 'Closest to new questions' }) : null,
  due.length ? barList(due.map((d) => ({
    label: d.content,
    value: 50 - d.countdown,
    display: plural(d.countdown, 'review'),
    note: d.category ? `· ${d.category}` : null,
  })), { label: 'Reviews left before each fact gets new questions', max: 50 }) : null);
}

function recentSection(ai) {
  const rows = ai.recent || [];
  if (!rows.length) return null;
  return section({
    title: 'Recent AI calls',
    summary: `Newest first, from the latest ${plural(rows.length, 'call')}.`,
  }, limited(rows, 10, (shown) => dataTable({
    caption: 'Recent AI calls',
    columns: [
      { key: 'at', label: 'Time', render: (r) => formatDateTime(r.at), value: (r) => r.at },
      { key: 'operation', label: 'Task', render: (r) => operationLabel(r.operation) },
      // The API sends the first 100 characters; say so when it cut one short.
      { key: 'fact', label: 'Fact', render: (r) => h('span', { class: 'fact-text', text: clip(r.fact) }) },
      { key: 'tokens', label: 'Tokens', type: 'number', render: (r) => formatNumber(r.tokens) },
      { key: 'cost', label: 'Cost', type: 'number', render: (r) => formatUSD(r.cost) },
      { key: 'latencyMs', label: 'Response', type: 'number', render: (r) => formatMs(r.latencyMs) },
      {
        key: 'status', label: 'Result',
        render: (r) => (r.status === 'SUCCESS' ? 'OK' : h('span', { class: 'status-failed', text: 'Failed' })),
      },
    ],
    rows: shown,
    rowHeader: -1,
    className: 'recent-ai',
  }), 'calls'));
}
