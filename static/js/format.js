// UK format everywhere user-facing: DD-MM-YYYY and DD-MM-YYYY HH:MM:SS.
// Never use toLocaleDateString / toLocaleString / toLocaleTimeString - they
// leak en-US month-first format, and Flask already serialises naive ISO
// datetimes for us.
function pad(n) {
  return String(n).padStart(2, '0');
}

export function formatDate(value) {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  return pad(d.getDate()) + '-' + pad(d.getMonth() + 1) + '-' + d.getFullYear();
}

export function formatDateTime(value) {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  return formatDate(value) + ' ' +
    pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
}

export function convertCurrency(amountUSD, toCurrency, rate) {
  return toCurrency === 'GBP' ? amountUSD * rate : amountUSD;
}

export function formatCurrency(amount, currency) {
  const symbol = currency === 'GBP' ? '£' : '$';
  return symbol + Number(amount).toFixed(4);
}
