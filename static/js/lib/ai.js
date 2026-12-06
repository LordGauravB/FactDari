// The AI page's pure logic: task names and failed-call counting. No DOM, so
// node's test runner can import it.

const OPERATION_LABELS = {
  QUESTION_GENERATION: 'Question generation',
  EXPLANATION: 'Explanations',
};

/** A task's name for people: 'Question generation', or the code tidied up. */
export function operationLabel(op) {
  return OPERATION_LABELS[op] || String(op || 'Other').toLowerCase().replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
}

// The API logs a provider by its lowercase id; people know it by its name.
const PROVIDER_NAMES = {
  together: 'Together AI',
  openrouter: 'OpenRouter',
};

/** A provider's name for people: 'OpenRouter', or the id with a capital. */
export function providerLabel(id) {
  const key = String(id || '').trim().toLowerCase();
  if (!key) return 'An unknown provider';
  return PROVIDER_NAMES[key] || key.replace(/^./, (c) => c.toUpperCase());
}

/** Calls that failed, counted, never rounded away: 1 of 758 is not "100%". */
export function failedCalls(ai) {
  const ops = ai.byOperation || [];
  const calls = ai.kpis?.calls || 0;
  if (ops.length && ops.every((o) => Number.isFinite(o.successes))) {
    return calls - ops.reduce((sum, o) => sum + o.successes, 0);
  }
  return Math.round(calls * (1 - (ai.kpis?.successRate ?? 100) / 100));
}
