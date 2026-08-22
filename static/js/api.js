// One place for fetch, HTTP-status handling and JSON parsing, so no view has
// to remember that fetch() resolves happily on a 500.
export async function fetchJson(url) {
  const response = await fetch(url, { headers: { Accept: 'application/json' } });
  if (!response.ok) {
    const error = new Error('Request failed: ' + response.status + ' ' + url);
    error.status = response.status;
    throw error;
  }
  return response.json();
}
