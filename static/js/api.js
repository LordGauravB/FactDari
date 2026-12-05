// Reading the Flask JSON API. Flask answers errors with an HTML page, so a
// response is only read as data when it says it is JSON; anything else
// becomes a plain-language error the section can show with a retry.

export class ApiError extends Error {}

export async function getJSON(path) {
  let response;
  try {
    response = await fetch(path, { headers: { Accept: 'application/json' }, cache: 'no-store' });
  } catch {
    throw new ApiError("Can't reach the analytics server. Check that analytics_factdari.py is still running.");
  }
  if (response.status === 429) {
    throw new ApiError('The server asked for a pause after too many requests. Try again in a moment.');
  }
  if (!response.ok) {
    throw new ApiError(`The server couldn't load this data (error ${response.status}).`);
  }
  const type = response.headers.get('content-type') || '';
  if (!type.includes('application/json')) {
    throw new ApiError('The server sent a page instead of data.');
  }
  return response.json();
}

/**
 * Load several endpoints at once. Each settles on its own, so one failure
 * costs only the sections that need it: {path: {data} | {error}}.
 */
export async function loadAll(paths) {
  const settled = await Promise.allSettled(paths.map((p) => getJSON(p)));
  const out = {};
  paths.forEach((p, i) => {
    const r = settled[i];
    out[p] = r.status === 'fulfilled' ? { data: r.value } : { error: r.reason?.message || 'Something went wrong.' };
  });
  return out;
}
