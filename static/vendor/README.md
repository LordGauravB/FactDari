# Vendored third-party assets

## chart.umd.js

Chart.js, UMD build, MIT licence. Vendored rather than loaded from a CDN so
the dashboard renders with no network access — the same reason the fonts in
`static/fonts/` are self-hosted.

Upstream: https://github.com/chartjs/Chart.js
Refresh with:
    curl -fsSL https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.js -o static/vendor/chart.umd.js
