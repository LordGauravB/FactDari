---
name: FactDari analytics
description: A read-only analytics page for a personal fact-learning widget, drawn as a classroom periodic-table wall chart in poster colours.
colors:
  bg: "#F3F5F8"
  surface: "#FFFFFF"
  surface-sunken: "#E8ECF2"
  text: "#1D2B4F"
  text-muted: "#4C5878"
  text-on-fill: "#FFFFFF"
  bar: "#1D2B4F"
  bar-text: "#FFFFFF"
  bar-text-muted: "#AEB9D6"
  border: "#D3D9E3"
  rule: "#1D2B4F"
  axis: "#A3ADC0"
  mark: "#2C3E6E"
  known: "#2E9C80"
  known-1: "#DDF1E8"
  gap: "#6B7794"
  next: "#F2C94C"
  next-soft: "#FBEFC4"
  sticker: "#F7C243"
  sticker-edge: "#A06604"
  ai: "#6A57D2"
  ai-soft: "#ECE9FB"
  danger: "#B3261E"
  danger-soft: "#FDECEA"
  focus: "#1D2B4F"
  focus-on-bar: "#F2C94C"
  heat-1: "#E6EBF4"
  heat-2: "#C3CDE3"
  heat-3: "#91A2C9"
  heat-4: "#5D73A8"
  heat-5: "#364C85"
  heat-6: "#1D2B4F"
  cat-1-soft: "#B5F0CF"
  cat-1-mid: "#6DD6A2"
  cat-1: "#03A26B"
  cat-2-soft: "#C9E3FE"
  cat-2-mid: "#8AC3FE"
  cat-2: "#338DDF"
  cat-3-soft: "#FFD8AD"
  cat-3-mid: "#F1AF5D"
  cat-3: "#BC7802"
  cat-4-soft: "#B7E8FF"
  cat-4-mid: "#55CDFC"
  cat-4: "#037DA2"
  cat-5-soft: "#FED6C2"
  cat-5-mid: "#FEA476"
  cat-5: "#9F4503"
  cat-6-soft: "#C8ECBB"
  cat-6-mid: "#96D180"
  cat-6: "#327506"
  cat-7-soft: "#FECFED"
  cat-7-mid: "#F39DD7"
  cat-7: "#C361A5"
  cat-8-soft: "#F3D2FE"
  cat-8-mid: "#DFA4F2"
  cat-8: "#85429A"
  cat-9-soft: "#FFD4CF"
  cat-9-mid: "#FEA199"
  cat-9: "#D55F59"
  cat-10-soft: "#A3EFF7"
  cat-10-mid: "#39D4E4"
  cat-10: "#0195A1"
  cat-11-soft: "#D5DEFE"
  cat-11-mid: "#A8BAFE"
  cat-11: "#4858B7"
  cat-12-soft: "#FED2DD"
  cat-12-mid: "#FE9CB7"
  cat-12: "#A4345C"
  cat-13-soft: "#A7F1E4"
  cat-13-mid: "#46D8C4"
  cat-13: "#098E7F"
  cat-14-soft: "#F1DFA7"
  cat-14-mid: "#DABB56"
  cat-14: "#786101"
  cat-15-soft: "#E1DAFF"
  cat-15-mid: "#C3AFFE"
  cat-15: "#9174D9"
  cat-16-soft: "#DDE6AD"
  cat-16-mid: "#BBC764"
  cat-16: "#879203"
typography:
  display:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "3rem"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.03em"
  symbol:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "clamp(1.6rem, 2.6cqi, 2.35rem)"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.035em"
  symbol-key:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "2.1rem"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.035em"
  wordmark:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "1.3125rem"
    fontWeight: 800
    lineHeight: 1.5
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "clamp(1.5rem, 2.4vw + 0.6rem, 1.875rem)"
    fontWeight: 400
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  section:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 600
    lineHeight: 1.5
  small:
    fontFamily: "Libre Franklin, Segoe UI, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.15
rounded:
  none: "0px"
  control: "2px"
spacing:
  space-1: "0.25rem"
  space-2: "0.5rem"
  space-3: "0.75rem"
  space-4: "1rem"
  space-5: "1.5rem"
  space-6: "2rem"
  space-7: "3rem"
  space-8: "4rem"
  tile-gap: "0.375rem"
components:
  element-tile:
    backgroundColor: "{colors.cat-1-soft}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.45rem 0.4rem"
    height: "7.25rem"
  element-tile-fill:
    backgroundColor: "{colors.cat-1-mid}"
  element-tile-border:
    backgroundColor: "{colors.cat-1}"
  title-badge-activity:
    backgroundColor: "{colors.surface-sunken}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    size: "3rem"
  title-badge-collection:
    backgroundColor: "{colors.known-1}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    size: "3rem"
  title-badge-achievements:
    backgroundColor: "{colors.sticker}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    size: "3rem"
  title-badge-ai:
    backgroundColor: "{colors.ai-soft}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    size: "3rem"
  chip-next:
    backgroundColor: "{colors.next}"
    textColor: "{colors.text}"
    typography: "{typography.small}"
    rounded: "{rounded.none}"
    padding: "0.05rem 0.45rem"
  symbol-chip:
    backgroundColor: "{colors.cat-1-soft}"
    textColor: "{colors.text}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0.1rem 0.3rem"
  button-bar:
    backgroundColor: "{colors.bar}"
    textColor: "{colors.bar-text}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    padding: "0.25rem 0.75rem"
    height: "2rem"
  button-bar-hover:
    backgroundColor: "{colors.bar-text}"
    textColor: "{colors.bar}"
  button-text:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    padding: "0.25rem 0.75rem"
    height: "2rem"
  button-text-hover:
    backgroundColor: "{colors.text}"
    textColor: "{colors.surface}"
  input-field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.6rem"
    height: "2.25rem"
  nav-link:
    backgroundColor: "{colors.bar}"
    textColor: "{colors.bar-text-muted}"
    typography: "{typography.body}"
    padding: "0 0.75rem"
    height: "3.5rem"
  nav-link-current:
    backgroundColor: "{colors.bar}"
    textColor: "{colors.bar-text}"
  meter:
    backgroundColor: "{colors.surface-sunken}"
    rounded: "{rounded.none}"
    height: "0.5rem"
  wall-cell-known:
    backgroundColor: "{colors.cat-1}"
    rounded: "{rounded.none}"
    size: "11px"
  wall-cell-seen:
    backgroundColor: "{colors.cat-1-soft}"
    rounded: "{rounded.none}"
    size: "11px"
  sticker-earned:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    width: "3.6rem"
    height: "3.75rem"
  sticker-next:
    backgroundColor: "{colors.next-soft}"
    textColor: "{colors.text}"
    rounded: "{rounded.none}"
    width: "3.6rem"
    height: "3.75rem"
  hovercard:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0.75rem 1rem"
---

# Design System: FactDari analytics

> **Where the values live.** The colours and the font family above are a read-out of `tokens.json` → `web`, the single source of truth: `web.palette`, `web.ramps` and the sixteen poster colours in `web.categories`. `python scripts/build_tokens.py` generates `static/css/tokens.css` from it, including the `--cat-N-soft` / `--cat-N-mid` / `--cat-N` variables and the `[data-hue="N"]` rules that map them onto `--hue-soft`, `--hue-mid` and `--hue`. `tests/test_build_tokens.py` and `tests/test_design_tokens.py` guard the pair against drift and check contrast. To change a colour, edit `tokens.json` and regenerate; never hand-edit `tokens.css`, and never edit a colour here first. The type steps, spacing steps, sheet width, gutter and easing are hand-written at the top of `static/css/base.css` (`:root`) and are recorded here from that file. The `tokens.json` dark palette, fonts and sizes belong to the tkinter widget and are outside this document.

## Overview

**Creative North Star: "The Classroom Periodic Table"**

The page is a classroom wall chart in poster colours, pinned to a light grey wall. One white sheet sits under an ink-navy top bar. Inside it, each category is an element tile in its own poster colour: a pale ground inside a strong 2px border, filled from the bottom with a deeper shade to the share of its facts known, like a beaker. Tiles stand apart with small gaps, as if laid on a table. Every fact in the collection appears as one square on the Collection wall chart, in its category's colour. Never-seen facts are Mendeleev's gaps: dashed empty outlines that show what is missing. Each inner page wears its own element badge beside its title, and achievements are a sticker chart of gold stars pressed on at a slight hand-placed tilt.

The intensity is playful but grown-up. The fun lives in colour and in a few well-placed moments, and the charts stay readable. Density is that of a reference chart rather than a dashboard. Each page opens with a sentence that has its figures written into it, then sections divided by thin rules, each headed by a heavy title and a muted one-line summary. The copy is warm, with light chemistry wordplay ("Each element fills up as you learn it", a reading "half-life", the "most stable element", "Mendeleev left gaps in his table too"); copy about money and AI stays factual.

Motion has one idea: things fill up. When a page first opens in a tab, the tiles fill to their share known, Overview's meters grow, Collection's known count counts up, and a newly earned sticker sticks on when it first comes into view. A hovered tile is picked up off the table. Every moment is opt-in under `prefers-reduced-motion: no-preference` and ends in the final state. The system rejects the default analytics dashboard and anything that looks like a game: no sidebar, no row of KPI cards, no pies, no dual axes, no rounded cards, no confetti.

**Key Characteristics:**
- One white sheet under a navy bar, sections divided by 1px rules.
- Element tiles in poster colours, each filled from the bottom to its share known, with small gaps between them.
- A category's colour follows its id everywhere it appears: tile, wall block, hover card chip, table row.
- Dashed outlines for anything never seen or still locked.
- Element badges on page titles; a gold-star sticker chart for achievements.
- Status sentences with inline figures in place of metric cards.
- Libre Franklin throughout: heavy symbols and headings, plain text, tabular numerals.
- Every chart has a table twin and a keyboard readout.
- Motion fills things up, once per tab, and only when the visitor allows motion.

## Colors

Poster colours on cool paper and ink: navy does the structural work, sixteen poster colours name the categories, and a few signal hues each keep one meaning.

### Primary
- **Ink Navy** (`text`, `bar`, `rule`, `focus`): the colour of the chart itself. Body text, the top bar, table header rules, focus rings, the hover card's border, a hovered tile's border, an earned sticker slot's border and the active bar or cell in any chart.
- **Chart Navy** (`mark`): one step lighter than the ink. Columns, bars and meters that count things that happened, and the border of the Activity badge.

### Secondary
- **The Poster Colours** (`cat-1` to `cat-16`, each with `-soft` and `-mid`): category identity. Each category id owns one family, chosen by `hueOf(id)` and applied through `data-hue`; ids past sixteen wrap round. *Soft* is the tile ground, the seen-cell ground and the ground of symbol chips and inline bar tracks. *Mid* is the tile's fill to the share known and the key's fill swatches. *Strong* (`cat-N`) is the tile border, the known wall cell, the seen cell's outline, the wall block's 3px head rule, the symbol chip's border and the category table's known bar. Navy text reads at 7:1 or more on soft and mid. Neighbouring strong shades differ by OKLab ΔE of at least 16 (at least 7.7 under protan and deutan simulation) and alternate light and dark.
- **Known Green** (`known`, `known-1`): the share known when it is not tied to one category. The step line of facts known over time (with a `known-1` area), the "known" tag on fact rows, and the Collection badge (Co). The meter, column and bar components also accept a known tone.

### Tertiary
- **Next Yellow** (`next`, `next-soft`): what comes next. The "to go" chips beside the nearest goals, the next sticker slot (a `next-soft` ground with a 2px `next` rim), and the highlighter behind the targeted category's name on the wall chart. Also the current-page rule in the nav, the focus ring on the navy bar (`focus-on-bar`), the skip link and text selection.
- **Sticker Gold** (`sticker`, `sticker-edge`): an earned achievement, and only ever in the shape of a star. A gold star with a darker amber rim on the sticker chart, in its legend, and beside every unlock in a feed. The Achievements badge (Au) is the one gold block.
- **AI Violet** (`ai`, `ai-soft`): AI activity only. AI spend columns, cost bars, AI meters and the AI & app badge (Si).
- **Alert Red** (`danger`, `danger-soft`): failures only. The error banner, failed AI calls and deletions in the feed.

### Neutral
- **Cool Paper** (`bg`): the wall behind the sheet, and the hover tint on table rows.
- **Sheet White** (`surface`): the sheet, hover cards, buttons, inputs and sticker slots.
- **Sunken Paper** (`surface-sunken`): empty tracks of meters and bars, the "favourite" tag and the Activity badge's ground.
- **Slate** (`text-muted`): summaries, captions, axis labels, legends, key callouts and secondary figures.
- **Gap Slate** (`gap`): dashed outlines for never seen and locked, input borders, the quiet-stretch bracket.
- **Hairline** (`border`): the sheet's edge, section dividers, table row rules and gridlines.
- **Axis Grey** (`axis`): the baseline of column charts.
- **Bar Text** (`bar-text`, `bar-text-muted`): text on the navy bar. Inactive nav links and the "Data as of" stamp are muted.
- **The Heat Steps** (`heat-1` to `heat-6`): the day-by-hour heatmap, from pale to Ink Navy.

### Named Rules
**The Identity By Id Rule.** A category's poster colour is picked by its id through `data-hue` and `hueOf()`, never by its rank, size or position on screen, so a colour stays with its category as counts change. Poster colours appear only on marks that are labelled with the category's name or symbol; identity never rests on colour alone.

**The One Meaning Rule.** Outside the poster colours, each hue means one thing everywhere: navy is structure and what happened, green is the share known across categories, a dashed outline is never seen or locked, yellow is what's next, a gold star is a sticker earned, violet is AI, red is a failure. A new chart takes a meaning from this list; it never picks a hue for variety.

**The One Series, One Colour Rule.** A chart draws one series in one colour, chosen by meaning (`tone-mark`, `tone-known` or `tone-ai`). The active bar or cell turns Ink Navy; nothing else changes hue. Poster colours are for category-labelled marks, never for a series.

**The Mendeleev Gap Rule.** "Not yet" is drawn as a 1px dashed Gap Slate outline with no fill: never-seen wall cells, locked sticker slots, the gap glyph on tiles and the quiet stretch in the history strip. It is never drawn as a pale or grey fill.

**The Star Not Yellow Rule.** Sticker Gold and Next Yellow sit close in hue, so form keeps them apart: gold only ever appears as a star with its amber rim, and Next Yellow is only ever a flat chip, rim, rule or highlight. Never draw a flat gold block for an earned item or a star in Next Yellow.

## Typography

**Display Font:** Libre Franklin (with Segoe UI, system-ui, sans-serif)
**Body Font:** Libre Franklin
**Label/Mono Font:** Libre Franklin with tabular numerals; no monospace face

**Character:** One variable grotesque does everything, as on a printed chart. Element symbols, headings and headline figures are set heavy (800) and tight; running text stays at 400. The font is vendored as two subset WOFF2 files (`latin`, `latin-ext`, weights 100–900) with its `OFL.txt`; nothing is fetched from the internet.

### Hierarchy
- **Display** (800, 3rem, 1): the one large figure per view, such as the level number. On Achievements it is scaled to 3.75rem.
- **Symbol** (800, clamp(1.6rem, 2.6cqi, 2.35rem), 1, -0.035em): the element symbol on a tile, sized to the tile grid's container.
- **Key Symbol** (800, 2.1rem, 1, -0.035em): the enlarged symbol on the key's sample tile only, the wall chart's enlarged-element convention. A deliberate one-off.
- **Wordmark** (800, 1.3125rem, -0.02em): "FactDari" in the navy bar only. A deliberate one-off.
- **Headline** (400 with 750 for inline figures, clamp(1.5rem, 2.4vw + 0.6rem, 1.875rem), 1.25): the Overview status sentence, capped at 42ch.
- **Title** (800, 1.5rem, 1.2): page titles on the inner pages, set beside their element badge. The badge repeats the scale: the symbol at 1.5rem (800) and the atomic number at 0.75rem (700, tabular).
- **Section** (800, 1.125rem, 1.2, -0.01em): section headings. The same size at 400 in Slate carries ledes and page status sentences; Overview's "Next stickers" heading uses it at 700.
- **Body** (400, 0.9375rem, 1.5): running text, inputs, sub-titles at 700.
- **Label** (600, 0.8125rem): table text, captions, feed rows, buttons, axis and legend labels, tile fact counts at 700.
- **Small** (600, 0.75rem, 1.15): tile small print, chips, tick labels, tags, key callouts.

### Named Rules
**The Tabular Figures Rule.** Every figure that sits in a column or beside another figure (tables, tile counts, badge numbers, meter figures, axis labels, sticker targets, the "Data as of" stamp, a counting figure) uses `font-variant-numeric: tabular-nums`.

**The Figures In The Sentence Rule.** Each page opens with a sentence whose figures are set bold in Ink Navy inside Slate or navy prose. The page never opens with a row of large isolated numbers.

## Layout

The page is a column: navy bar, one sheet, a small footer. The bar's content and the sheet share a maximum width of 86rem and a fluid gutter of clamp(1rem, 3vw, 2.5rem). The sheet sits 2rem below the bar with a 1px Hairline border and generous inner padding (2rem top, 3rem bottom). It is at least one viewport tall (`min-block-size: 100dvh`), so the footer always starts below the fold and the first render cannot shift it.

Spacing follows an eight-step scale (0.25rem to 4rem). Sections are separated by 2rem, a 1px Hairline rule and 2rem of padding. A section head is a wrapping row: heavy title, muted summary capped at 70ch, and actions pushed to the end ("Show as table", "More in …"). Inner pages open with a title row: the 3rem element badge, then the title text, 0.75rem apart.

Overview is a two-column grid, a fluid main column beside a 16–20rem right column for level and goals, with a 2rem by 3rem gap. It collapses to one column below 68rem. The tile grid is 8 across with a 0.375rem gap and responds to its own container: 4 across below 44rem, 3 across below 30rem (with shorter 6.5rem tiles) and 2 below 15rem. The key sits beneath the grid and stacks below 40rem. The wall chart flows as CSS columns, up to four of at least 15rem each. The sticker chart keeps its slot size and scrolls sideways inside its own region on narrow screens. Below 52rem the nav wraps under the wordmark onto its own row, never scrolling out of view, and the "Data as of" stamp hides. Line lengths are capped throughout: 42ch for the status line, 62–72ch for ledes and summaries, 65ch for state messages.

### Named Rules
**The Table Top Rule.** Tiles are separate objects on a table: a 0.375rem gap between them, each with its own 2px border in its strong poster colour. They do not share rules.

**The Ordered By Size Rule.** Element tiles are ordered by fact count, largest first, ties broken by name (en-GB collation). They never follow periodic-table position, and their colour never follows their order.

## Elevation & Depth

The system is flat at rest. Depth is a white sheet on Cool Paper, separated by a 1px Hairline border. Overlays lift by contrast rather than shadow: the hover card is white with a 1px Ink Navy border, a 3px navy top edge and a 4px white outline that clears it from the chart beneath, and the chart tooltip is a solid Ink Navy block with white text.

Shadow appears only as a response to touch. A hovered element tile is picked up off the table: its face rises 0.25rem, tilts -1.5deg, grows to 1.05 and gains a soft navy shadow beneath it. The shadow's shape is present, invisible, at rest, so it grows rather than appearing. Each gold star also carries a 1px contact shadow that seats it on the sticker slot. The yellow behind a targeted category's name uses a spread `box-shadow` as highlighter padding, not as elevation.

### Shadow Vocabulary
- **Tile lift** (`box-shadow: 0 0.6rem 1rem -0.4rem color-mix(in srgb, var(--text) 45%, transparent)`): a hovered element tile only, and only when motion is allowed. At rest the same shadow sits at 0% so it can grow.
- **Sticker contact** (`filter: drop-shadow(0 1px 1px color-mix(in srgb, var(--text) 35%, transparent))`): under each gold star on the sticker chart.

### Named Rules
**The Lifted Tile Rule.** The only elevation shadow is a hovered tile lifted off the table. Cards, sections, the sheet, buttons and overlays never cast one; to stand forward they take a border, a heavier top edge or an inverted fill.

## Shapes

Corners are square. Tiles, the sheet, cards, badges, meters, bars, columns, chips, tags, inputs, heatmap cells, wall cells and sticker slots all have a 0 radius. The two outlined buttons (the bar's Refresh and the in-sheet text buttons) take a barely softened 2px radius. The one circle is the 0.6rem marker that tracks the active point on the step line.

The recurring silhouettes are the element tile (a bordered cell with its fact count top-left, gaps top-right, a heavy symbol, then name and known count, filled from the bottom), the 3rem element badge (atomic number top-left, symbol bottom-centre, 2px border), the 11px wall square, the five-point gold star, the 3.6 × 3.75rem sticker slot with its target along the bottom, and the history strip's open brackets: a 1px Ink Navy bracket over the best run, and a dashed Gap Slate bracket over the quiet stretch. Two things sit off the square: a hovered tile tilts -1.5deg, and each sticker sits at its own fixed tilt between -9 and 9 degrees, derived from its name (`stickerTilt()`), so it looks hand-placed but is the same on every visit.

### Named Rules
**The Square Corner Rule.** Bars, meters and every data mark have square ends and corners. Only the two outlined button styles round, and only by 2px.

**The Hand-Placed Tilt Rule.** Tilt belongs to things that are picked up or pressed on: a hovered tile and an earned sticker. A sticker's angle comes from its name, never from chance, so it never changes between visits. Data marks never tilt.

## Components

### Buttons
Outlined and quiet; they invert on hover.
- **Shape:** barely softened corners (2px), 2rem minimum height, 1px border.
- **Bar button (Refresh):** transparent on the navy bar, white text, border in muted bar text. Hover inverts to a white fill with navy text. While a refresh runs it shows `aria-busy` with a progress cursor at 0.7 opacity.
- **Text button ("Show as table", retry, pager, "Show all"):** white fill, border in `currentColor`. Hover inverts to an Ink Navy fill with white text.
- **Focus:** a 2px Ink Navy outline offset 2px; on the bar, the ring is Next Yellow.

### Chips
- **"To go" chip:** a flat Next Yellow block with Ink Navy text in Small (700), placed between a goal's name and its figure. On Achievements it also carries the reward ("12 to go, +50 XP"). It means only "what's next".
- **Symbol chip:** a category's symbol in 800 on its soft poster ground with a 1.5px strong border. It heads the hover card, each wall block and each row of the category table. Without a category it is an Ink Navy block with white text.
- **Tags (known, favourite):** Small (600) labels on fact rows. "Known" is `known-1` with a 1px Known Green border; "favourite" is Sunken Paper.

### Cards / Containers
- **Corner Style:** square (0).
- **Background:** the sheet is Sheet White on Cool Paper; sections are not boxed, only divided by rules.
- **Shadow Strategy:** none; see Elevation & Depth.
- **Border:** the sheet and hover card carry borders; sections use a top rule only.
- **Internal Padding:** the hover card is 0.75rem by 1rem and at most 19rem wide.

### Inputs / Fields
- **Style:** square, 1px Gap Slate border, white fill, body-size text, 2.25rem minimum height. Labels sit above in Label weight in Slate.
- **Focus:** the global 2px Ink Navy ring, flush (offset 0).

### Navigation
- **Style:** five text links on the Ink Navy bar beside the "FactDari" wordmark (800, 1.3125rem). Inactive links are muted bar text at 500. The current page is white, 700, with a 3px Next Yellow rule along the bottom, so it is marked by weight and rule, not colour alone. In forced-colours mode the rule becomes `Highlight`. Links are written `/#/name`.
- **Mobile:** below 52rem the links wrap onto their own row at a 2.75rem touch height.

### Element Tile (signature)
A category drawn as an element in its own poster colour. The face has the soft ground, a 2px strong border, and a fill in the mid shade rising from the bottom to the share known (`--share`, set with `el.style.setProperty`). The fill's top edge has no rule of its own, so at a low share it never strikes through the "known" line. Navy ink reads on ground and fill alike. Inside: fact count (top-left), gap count with the dashed-box glyph or a tick when all are seen (top-right), the heavy symbol, the name and the known count. The link never moves under the pointer; only its face does. On hover the border turns Ink Navy and, when motion is allowed, the face lifts and tilts (see Motion). Focus draws a 3px Ink Navy outline offset 2px. Hovering or focusing opens the hover card; selecting opens that category in Collection. Its accessible name is its visible text in reading order plus `.visually-hidden` words ("facts,", "never seen,", ". Open in Collection."), with no `aria-label`, so a voice user can say what they see.

### The Key
Beneath the grid, under the title "How to read an element": a real tile (the largest category) drawn as a sample with four callouts joined by short Slate rules ("Facts in the category", "Never seen", "Symbol and name", "Marked as known"). Beside it, "Each element fills up as you learn it" over three small fill swatches in the sample's colour (10% known, half known, 90% known), and a note on the dashed gap box: "Mendeleev left gaps in his table too; yours close as you review." The sample is `aria-hidden`; the legend text carries the meaning.

### Element Badge
Each inner page's title carries a 3rem element square: Ra 88 for Activity (`tone-mark`: Sunken Paper ground, Chart Navy edge), Co 27 for Collection (`tone-known`: `known-1` ground, Known Green edge), Au 79 for Achievements (`tone-sticker`: Sticker Gold ground, amber edge), Si 14 for AI & app (`tone-ai`: `ai-soft` ground, AI Violet edge). Each is a real element whose atomic number sits top-left and whose symbol sits bottom-centre, inside a 2px border. It is decoration, `aria-hidden`; the heading's name is its text alone. Overview has no badge, because its tiles are the table.

### Meter
A 0.5rem (or 0.375rem small) square track in Sunken Paper with a Chart Navy fill, or Known Green or AI Violet by tone. In a goal row: name, "to go" chip and figure on one line, the meter below.

### Column Chart and History Strip
Square Chart Navy columns on a Hairline grid with an Axis Grey baseline and Slate tick labels. The group is focusable; arrow keys move an active column (drawn in Ink Navy, with a Slate guide line) and show the same readout as hover in a navy tooltip. On a narrow chart (container under 36rem) the in-between date ticks hide and the end dates stay. Centred labels behave by density: a tick row with more than eight centred labels (such as the 13-month charts) is marked dense and shows every other label at the normal Small size; histogram bins, which are not dense, keep every label and wrap within their band. The history strip keeps only its end dates. No tick label is ever shrunk below Small. The history strip adds the bracket spans beneath: solid for the best run, dashed for the quiet stretch.

### Wall Chart
Every fact as an 11px square with a 3px gap, grouped into one block per category. Each block head has a 3px rule in the category's strong colour, a symbol chip, the name and the count. Within a block, known is filled solid in the strong colour, seen-but-not-known is outlined (2px strong border on the soft ground), and never seen is a dashed Gap Slate outline. The legend borrows the largest category's colour, since every block shows its own. The wall is one `listbox` with `aria-activedescendant` moving over `option` squares; the active square takes a 2px Ink Navy outline. A switch can outline favourites the same way. The category chosen from Overview has its name highlighted in Next Yellow, like a marker pen on a poster, and is scrolled into view.

### Category Table
The Collection table names each category with its symbol chip, and draws its known share as an inline bar in the category's colour: a soft track with a strong fill. The section summary names the "most stable element", the category with the highest share known.

### Sticker Chart (Achievements)
A `role="grid"` table of tracks by tiers with a roving tabindex, on 3px spacing. Each slot is 3.6 × 3.75rem with its target along the bottom in tabular 700. An earned slot is Sheet White with a 1px Ink Navy border and a 30px gold star near the top at its fixed per-name tilt. The next slot in each track is `next-soft` with a 2px Next Yellow rim and a thin navy progress bar on a faint navy track. Locked slots are 1px dashed Gap Slate outlines with Slate figures at 500. Every slot opens the hover card with its track, target, reward and progress. A legend shows a small star for "Earned", the pale yellow slot and the dashed slot. Unlocks in the Overview feed and the "Latest stickers" list carry a 14px gold star before their label.

### Data Table (twin)
Every chart has a "Show as table" switch revealing a sortable table: Label-size text, Hairline row rules, a navy rule under the Slate header, right-aligned tabular figures and a Cool Paper row hover. Sort state is shown by `aria-sort` and a small chevron. Number cells never wrap, and dates and datetimes in text cells never break at a hyphen; on a phone the table's labelled region scrolls sideways instead.

### Hover Card
One shared card for tiles, wall squares and sticker slots, opened as a popover. It opens after 200ms of pointer rest, so a sweep across the grid never flashes cards; once open it follows to a neighbour at once. Keyboard focus opens it immediately. It stays open while the pointer crosses onto it, closes 120ms after leaving, and closes on Escape or blur. Its title leads with the category's symbol chip in the category's colour. It repeats what the trigger's accessible name already says, so it is `aria-hidden`.

### Motion
One idea: things fill up. Everything is opt-in under `prefers-reduced-motion: no-preference`; with reduced motion the page simply renders in its final state, and there is no blanket override. Nothing ever ends anywhere but its final state.
- **Opening a page:** plays the first time a page opens in a tab, never on a refresh and never on a return (`.is-opening`).
  - **Tile fill** (`fill-rise`, Overview): each tile's fill grows up from empty to its share, 0.8s on the shared ease-out (`cubic-bezier(0.16, 1, 0.3, 1)`), in fact-count order, starting after 0.1s with a 30ms stagger capped at 12 tiles so more categories never lengthen it. The tiles themselves never move or fade.
  - **Meter grow** (`meter-grow`, Overview only): meter fills grow from the left, 0.8s ease-out after 0.2s.
  - **Count up** (Collection's "known" figure, `[data-count]`): counts from zero over 650ms with a quartic ease-out. A visually hidden copy holds the final figure for screen readers, and the moving copy holds the final width so the sentence never shifts. Only whole numbers of 10 or more count; dates, times, decimals and money never do.
- **Sticker sticks on:** the newest sticker sticks on once per unlock per browser (remembered in `localStorage`), the first time it is 60% on screen. It drops from 1.9× out of focus, speeding up as it lands (ease-in), presses flat to 0.92, overshoots to 1.03 and settles at its tilt: 0.75s after a 0.3s delay. If storage is blocked or motion is reduced it simply sits there.
- **Tile hover lift:** 0.25s in, 0.15s out, so putting a tile down is quicker than picking it up and a sweep never leaves two in the air. The border colour changes in 0.15s both ways.
- **Refresh dim:** a refresh dims the sheet to 0.55 over 0.2s while the old numbers stay on screen; a filtered fact list dims the same way after a 0.15s delay.

## Do's and Don'ts

### Do:
- **Do** take every colour from `tokens.json` → `web` and regenerate with `python scripts/build_tokens.py`; reference colours in CSS as custom properties.
- **Do** pick a category's poster colour by its id with `hueOf()` and `data-hue`, then use `--hue-soft`, `--hue-mid` and `--hue`; keep each family's roles (soft ground, mid fill, strong edge and mark).
- **Do** put poster colours only on marks labelled with the category's name or symbol.
- **Do** give each chart one series in one colour, by meaning: Chart Navy for what happened, Known Green for share known across categories, AI Violet for AI.
- **Do** draw never-seen and locked items as 1px dashed Gap Slate outlines with no fill.
- **Do** keep Next Yellow for what comes next: "to go" chips, the next sticker slot, the targeted category highlight.
- **Do** draw an earned achievement as a gold star with its amber rim, at the tilt `stickerTilt()` gives its name.
- **Do** open each page with a status sentence whose figures are bold and inline, and give each inner page its element badge.
- **Do** order element tiles by fact count, largest first, and keep the key beneath them.
- **Do** put new motion under `prefers-reduced-motion: no-preference`, end it in the final state, and play opening moments only the first time a page opens in a tab.
- **Do** give every chart a "Show as table" twin and a keyboard readout identical to its hover readout.
- **Do** build accessible names from visible text plus `.visually-hidden` words on anything that has visible text.
- **Do** write UK English and show dates as DD-MM-YYYY (datetimes DD-MM-YYYY HH:MM:SS, 24-hour), built from integer day numbers, with `Intl` pinned to `en-GB`.
- **Do** keep wordplay light and chemical in labels and summaries, and keep money and AI copy factual.
- **Do** set dynamic values with `el.style.setProperty` (for example `--v`, `--i`, `--share`, `--tilt`) and insert database text as text nodes via `h()`.
- **Do** use tabular numerals for every figure in a column.

### Don't:
- **Don't** pick a poster colour by rank, size or position, or use one for a chart series.
- **Don't** add a shadow other than the hovered tile's lift and the sticker's contact shadow; no shadowed cards, no rounded cards, no rounded bar ends.
- **Don't** use pies, donuts, dual axes or a second colour within one series.
- **Don't** build rows of KPI or hero-metric cards; put figures in sentences.
- **Don't** use violet for anything that is not AI, Next Yellow for anything already earned, or gold in any shape but a star.
- **Don't** order tiles by periodic-table position.
- **Don't** put an `aria-label` on a control that has visible text.
- **Don't** call bare `toLocaleString()` / `toLocaleDateString()` or `new Date(...)` on the page.
- **Don't** use `innerHTML`, inline styles or inline scripts, literal colours in JavaScript, or any URL outside the app; `tests/test_web_page.py` enforces this under the page's strict CSP.
- **Don't** fade content in from transparent, move a tile's link under the pointer, or replay an opening moment on refresh or return.
- **Don't** make it look like a game: no confetti, bursts or sounds; the fun stays in colour and a few placed moments.
- **Don't** hand-edit `static/css/tokens.css`.
