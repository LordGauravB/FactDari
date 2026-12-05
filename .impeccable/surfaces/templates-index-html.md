---
version: 1
slug: "templates-index-html"
primary_target: "templates/index.html"
related_targets: ["static/css","static/js"]
---

# FactDari analytics page

**Mode:** Operate. Read-only dashboard served by `analytics_factdari.py` at `/`, opened from the widget's analytics button on the same Windows PC. Secondary audience: README screenshot viewers, read cold.

**Job:** one look answers "how am I doing, and what's next?" across four jobs: keeping up, what I've learned, level and achievements, app health. Five tabs: Overview, Activity, Collection, Achievements, AI & app. Full plan: `docs/analytics-page-plan.md`.

**Proof:** the owner's real data only (795 facts, 16 categories, 1,511 views on 30 days, 104 quiet days as of 05-12-2026). No accuracy metrics exist; never imply them.

**Constraints:** plain HTML/CSS/JS, no build step, no chart library, no CDN, everything vendored; page tokens live in `tokens.json` under `web` and generate `static/css/tokens.css`; light only for v1; UK dates in London time; WCAG 2.2 AA.

**Memorable moment:** the category tiles with their dashed gaps, and the key tile that explains them.

## Direction contract

THESIS: The collection drawn as a classroom periodic-table wall chart. Categories are element tiles ordered by fact count; never-seen facts are Mendeleev's gaps. It refuses the category default: a sidebar, a row of KPI cards and a line chart.

OWN-WORLD: A classroom wall chart in poster colours on cool paper. Ink-navy top bar; each category an element tile in its own poster colour (a pale ground, filled from the bottom with a deeper shade to the share known, a strong 2px border), tiles separated by small gaps; no rounded cards; the only shadows are a hovered tile lifted off the table and a sticker's small contact shadow. Page titles carry element badges (Ra Activity, Co Collection, Au Achievements, Si AI). Achievements are a sticker chart: gold-star stickers at a slight hand-placed tilt. Yellow for what's next, dashed empty slots for not-yet, violet only for AI. Libre Franklin: heavy symbols and headings, plain text, tabular figures. Copy is warm, with light chemistry wordplay (half-life, most stable element, Mendeleev's gaps); money and AI copy stays factual. Owner's call 05-12-2026: "more fun", at playful but grown-up intensity.

STORY: The owner returns after a gap, reads when they last reviewed and their best run, sees which categories have gaps and how much is known, sees the nearest goals, then opens a category or a tab for detail.

FIRST VIEWPORT: Navy bar with wordmark, five tabs, data-as-of stamp and refresh. Status sentence and context line. An 8×2 tile grid at about 60% width with the key tile beneath; right column: level, XP meter and four nearest goals with yellow "to go" chips. A full-width history strip below with the best run bracketed and the quiet stretch labelled. Primary action: a tile opens its category in Collection.

FORM: Classroom Periodic Table, the roll's assigned direction (Impeccable's pick was Isotype Count). seed:1737b13bc0814d3e. Signature interaction: hovering or focusing a tile opens its detail card; clicking filters Collection. Motion: one idea, things fill up: on opening a page the tiles fill to their share known in fact-count order, Overview's meters grow with them, and Collection's known count counts up; the newest sticker sticks on once per browser; a hovered tile lifts and tilts. All of it is opt-in under prefers-reduced-motion: no-preference and ends in the final state.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
