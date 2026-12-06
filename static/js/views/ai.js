// AI & app: what the AI cost and did, the questions it wrote, and the
// latest calls, in AI's violet throughout. Costs are what OpenRouter or the
// provider reported per call.
import { h } from '../dom.js';
import { section, needs, withTable, limited, pageTitle } from '../ui/sections.js';
import { dataTable } from '../ui/table.js';
import { figureTiles } from '../ui/figures.js';
import { beakerRow } from '../charts/beakers.js';
import { meter } from '../charts/meter.js';
import { categoryLookup } from '../lib/collection.js';
import { failedCalls, operationLabel, providerLabel } from '../lib/ai.js';
import { MONTH_SHORT, monthLabel, monthRange } from '../lib/dates.js';
import {
  formatDateTime, formatDuration, formatMs, formatNumber, formatPercent, formatUSD, plural,
} from '../lib/format.js';

const AI = '/api/ai?range=all';
const TODAY = '/api/today';
const PROGRESS = '/api/progress';

// A fact's questions are written afresh every this many reviews
// (Facts.QuestionsRefreshCountdown starts here).
const REFRESH_EVERY = 50;

const FACT_CHARS = 100;

function clip(text) {
  const s = String(text || '');
  return s.length >= FACT_CHARS ? `${s.trimEnd()}…` : s;
}

/**
 * A model id that breaks after its slash ('deepseek-ai/' 'DeepSeek-V3.1'),
 * not at a hyphen inside a name. A part too long to keep whole may still
 * wrap, so a long id never runs out of its tile.
 */
function modelName(id) {
  const parts = String(id || 'Unknown model').split('/');
  return parts.flatMap((part, i) => {
    const text = i < parts.length - 1 ? `${part}/` : part;
    const piece = text.length <= 20 ? h('span', { class: 'nowrap', text }) : text;
    return i < parts.length - 1 ? [piece, h('wbr')] : [piece];
  });
}

export default {
  title: 'AI & app',
  endpoints: () => [AI, TODAY, PROGRESS],
  render(results, ctx) {
    // Categories name and colour the facts waiting for new questions.
    const cats = categoryLookup(results[PROGRESS]?.data?.categories || []);
    return h('div', { class: 'view-ai' },
      pageTitle('AI & app', { symbol: 'Si', number: 14, tone: 'ai' }),
      needs(results, [AI], ctx.retry, (ai) => {
        const k = ai.kpis || {};
        if (!k.calls) {
          return h('p', { class: 'state-message', text: 'No AI calls yet. Ask for an explanation in the widget, or let it write questions, and the cost and timings show up here.' });
        }
        const ops = operationsSection(ai);
        const models = modelsSection(ai);
        return [
          headline(ai),
          ops && models ? h('div', { class: 'section-pair' }, ops, models) : (ops || models),
          monthlySection(ai),
          questionsSection(ai, results[TODAY]?.data, cats),
          recentSection(ai),
        ];
      }));
  },
};

function headline(ai) {
  const k = ai.kpis;
  const lat = ai.latency || {};
  const failed = failedCalls(ai);
  // The month of the first call: the monthly rows run oldest first.
  const first = ai.monthly?.[0]?.month;
  return figureTiles([
    {
      label: 'Spent on AI',
      figure: formatUSD(k.totalCost),
      unit: `across ${plural(k.calls, 'call')}`,
      note: `About ${formatUSD(k.totalCost / k.calls)} a call, in US dollars, as the providers bill`,
      tone: 'ai',
    },
    {
      label: 'Calls',
      figure: formatNumber(k.calls),
      unit: failed ? `${formatNumber(k.calls - failed)} succeeded, ${formatNumber(failed)} failed` : 'every one succeeded',
      note: first ? `Since ${monthLabel(first)}` : null,
      tone: 'ai',
      count: true,
    },
    {
      label: 'Typical response',
      figure: formatMs(lat.avgMs ?? k.avgLatencyMs),
      unit: 'for a call to answer',
      note: lat.p95Ms ? `The slowest 5% took ${formatMs(lat.p95Ms)} or more` : null,
      tone: 'ai',
    },
    {
      label: 'Tokens',
      figure: formatNumber(k.totalTokens),
      unit: 'sent and received',
      note: `About ${formatNumber(k.totalTokens / k.calls)} a call`,
      tone: 'ai',
      count: true,
    },
  ], { label: 'AI at a glance' });
}

// What the AI did: one tile per task, filled to its share of the spend.
function operationsSection(ai) {
  const ops = ai.byOperation || [];
  if (!ops.length) return null;
  const total = ops.reduce((a, o) => a + o.cost, 0);
  const calls = ops.reduce((a, o) => a + o.calls, 0);
  const tiles = figureTiles(ops.map((o) => {
    const failed = Number.isFinite(o.successes) ? o.calls - o.successes : 0;
    return {
      label: operationLabel(o.operation),
      figure: formatUSD(o.cost),
      unit: `${formatPercent(total ? o.cost / total : 0)} of spend`,
      note: `${plural(o.calls, 'call')} (${formatPercent(calls ? o.calls / calls : 0)})${failed ? `, ${formatNumber(failed)} failed` : ''}. Typical response ${formatMs(o.avgLatencyMs)}`,
      share: total ? o.cost / total : 0,
      tone: 'ai',
    };
  }), { label: 'Spend by task', size: 's' });
  const { button, table } = withTable(tiles, () => dataTable({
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
  }));
  // Shares are in the tiles, so the pair's two headings stay one line each
  // and their tiles line up.
  return section({ title: 'What the AI did', actions: button }, tiles, table);
}

// Cost by month: a beaker for every month since the first call, filled to
// its share of the dearest; a month with no calls is an empty glass. Each
// figure reads as it does everywhere else on the page (formatUSD).
function monthlySection(ai) {
  const rows = ai.monthly || [];
  if (!rows.length) return null;
  const byMonth = new Map(rows.map((r) => [r.month, r]));
  const months = monthRange(rows[0].month, (ai.asOf || rows[rows.length - 1].month).slice(0, 7))
    .map((m) => byMonth.get(m) || { month: m, calls: 0, cost: 0 });
  const chart = beakerRow(months.map((m, i) => {
    const n = Number(m.month.slice(5, 7));
    return {
      value: m.cost,
      label: i === 0 || n === 1 ? monthLabel(m.month) : MONTH_SHORT[n - 1],
      display: m.calls ? formatUSD(m.cost) : 'None',
      readout: m.calls ? [formatUSD(m.cost), monthLabel(m.month), plural(m.calls, 'call')] : ['No calls', monthLabel(m.month)],
    };
  }), { label: 'AI spend each month, US dollars', tone: 'ai' });
  const peak = months.reduce((a, b) => (b.cost > a.cost ? b : a), months[0]);
  const quiet = months.filter((m) => !m.calls).length;
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'AI spend each month',
    columns: [
      { key: 'month', label: 'Month', render: (m) => monthLabel(m.month), value: (m) => m.month },
      { key: 'calls', label: 'Calls', type: 'number', render: (m) => formatNumber(m.calls) },
      { key: 'cost', label: 'Cost', type: 'number', render: (m) => formatUSD(m.cost) },
    ],
    rows: months,
  }));
  return section({
    title: 'Cost by month',
    summary: `The most was ${formatUSD(peak.cost)}, in ${monthLabel(peak.month)}.${quiet ? ` ${plural(quiet, 'month')} with no calls.` : ''}`,
    actions: button,
  }, chart, table);
}

// Models and providers: one tile per model, filled to its share of calls.
function modelsSection(ai) {
  const models = ai.byModel || [];
  if (!models.length) return null;
  const total = models.reduce((a, m) => a + m.calls, 0);
  const tiles = figureTiles(models.map((m) => ({
    label: modelName(m.model),
    figure: formatNumber(m.calls),
    unit: `${m.calls === 1 ? 'call' : 'calls'} via ${providerLabel(m.provider)}`,
    note: `${formatPercent(total ? m.calls / total : 0)} of calls, ${formatUSD(m.cost)}. Typical response ${formatMs(m.avgLatencyMs)}`,
    share: total ? m.calls / total : 0,
    tone: 'ai',
  })), { label: 'Calls by model', size: 's' });
  const { button, table } = withTable(tiles, () => dataTable({
    caption: 'Calls by model and provider',
    columns: [
      { key: 'model', label: 'Model' },
      { key: 'provider', label: 'Provider', render: (m) => providerLabel(m.provider) },
      { key: 'calls', label: 'Calls', type: 'number', render: (m) => formatNumber(m.calls) },
      { key: 'cost', label: 'Cost', type: 'number', render: (m) => formatUSD(m.cost) },
      { key: 'avgLatencyMs', label: 'Typical response', type: 'number', render: (m) => formatMs(m.avgLatencyMs) },
    ],
    rows: models,
  }));
  return section({ title: 'Models and providers', actions: button }, tiles, table);
}

// The facts closest to a fresh set of questions: each with its category's
// symbol, the reviews still to go in yellow, and a violet meter of the
// reviews done since its last set.
function dueList(due, cats) {
  return h('ol', { class: 'due-list', 'aria-label': 'Facts closest to new questions' }, due.map((d) => {
    const cat = d.categoryId !== null && d.categoryId !== undefined ? cats.get(d.categoryId) : null;
    const done = Math.max(0, Math.min(REFRESH_EVERY, REFRESH_EVERY - d.countdown));
    return h('li', { class: 'due-row' },
      cat ? h('span', { class: 'card-symbol', 'data-hue': cat.hue, title: cat.category, 'aria-hidden': 'true', text: cat.symbol }) : h('span', { class: 'due-no-symbol', 'aria-hidden': 'true' }),
      h('span', { class: 'due-fact', text: d.content }),
      h('span', { class: 'chip-next', text: `${formatNumber(d.countdown)} to go` }),
      meter(done, REFRESH_EVERY, {
        label: `${plural(d.countdown, 'review')} to go: ${formatNumber(done)} of ${formatNumber(REFRESH_EVERY)} done${cat ? `, in ${cat.category}` : ''}`,
        tone: 'ai',
        size: 's',
      }));
  }));
}

function questionsSection(ai, today, cats) {
  const q = ai.questions;
  if (!q) return null;
  const due = (today?.dueForRefresh || []).slice(0, 10);
  const cameUp = Math.max(0, q.generated - (q.neverShown || 0));
  const tiles = [
    { label: 'Questions written', figure: formatNumber(q.generated), unit: `for ${plural(q.factsCovered, 'fact')}`, tone: 'ai', count: true },
    { label: 'Times shown', figure: formatNumber(q.shown), unit: 'in your reviews', tone: 'ai', count: true },
    {
      label: 'Come up so far',
      figure: formatPercent(q.generated ? cameUp / q.generated : 0),
      unit: `${formatNumber(cameUp)} of ${formatNumber(q.generated)} questions`,
      note: q.neverShown ? `${plural(q.neverShown, 'question')} not shown yet` : 'Every question has come up',
      share: q.generated ? cameUp / q.generated : 0,
      tone: 'ai',
    },
  ];
  if (q.avgReadSeconds) {
    tiles.push({ label: 'Time to read one', figure: formatDuration(q.avgReadSeconds), unit: 'on average', tone: 'ai' });
  }
  return section({
    title: 'Questions',
    summary: `Each fact gets a fresh set of questions every ${formatNumber(REFRESH_EVERY)} reviews.`,
  },
  figureTiles(tiles, { label: 'Questions at a glance', size: 's' }),
  due.length ? h('h3', { class: 'sub-title', text: 'Closest to new questions' }) : null,
  due.length ? dueList(due, cats) : null);
}

function recentSection(ai) {
  const rows = ai.recent || [];
  if (!rows.length) return null;
  return section({
    title: 'Recent AI calls',
    summary: `Newest first, from the latest ${plural(rows.length, 'call')}.`,
  }, limited(rows, 5, (shown) => dataTable({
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
