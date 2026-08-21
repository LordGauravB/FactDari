# FactDari Design System — Design

**Date:** 2026-08-21
**Status:** Approved for planning
**Scope:** Complete UI/UX redesign of both FactDari surfaces against a single shared token system.

---

## 1. Goal

FactDari currently runs two unrelated visual systems. The Flask analytics dashboard is light-first with a blue→purple gradient, 16px radii and an eight-step shadow scale. The tkinter desktop widget is flat dark grey on black in Trebuchet MS. They share no palette, no type scale and no spacing rules.

The goal is one design system, expressed once, consumed by both surfaces, so the widget and the dashboard read as the same product.

## 2. Design direction

**Swiss minimalism as the system, data-dense as the tuning.**

Both come from the `ui-ux-pro-max` skill (v2.13.0), installed at `.claude/skills/ui-ux-pro-max/`.

- Swiss supplies: type hierarchy, grid, a single accent, `radius: 0`, `shadow: none`, separation by 1px rules.
- Data-dense supplies: `grid-gap 8px`, `card-padding 12px`, `row-height 36px`, small type sizes, tabular figures.

They share a spine — flat surfaces, no ornament, grid-driven — so combining them is a combination, not a compromise.

### 2.1 Why not the skill's higher-ranked options

The skill ranked Claymorphism first for "flashcard learning gamification" and Glassmorphism first for "adult analytics dashboard". Both were rejected for the same structural reason.

The skill ships stack guidance for 22 frameworks. **tkinter is not among them, and neither is Flask/vanilla-JS.** tkinter cannot render backdrop blur, layered box-shadows, rounded corners on arbitrary frames, or web fonts. Claymorphism's identity is `radius 20px` + `3–4px borders` + inner/outer double shadows; Glassmorphism's is `backdrop-filter: blur(15px)` over a vibrant ground. In both cases the half of the design carrying the identity is exactly the half the widget drops — so either choice yields a redesigned dashboard beside a widget that still looks like a different application.

Claymorphism carries a second problem: the skill lists it for "educational apps, children's apps, casual games". It reads childish above a per-token cost table.

Swiss and data-dense depend only on flat surfaces, spacing, type hierarchy and a single accent — all of which tkinter can reproduce. They are the only directions that can be applied consistently to both surfaces.

## 3. Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Scope | Dashboard full redesign; widget restyled | Skill applies fully to the dashboard via `html-tailwind`; widget gets tokens within tkinter's limits |
| Direction | Swiss minimalism + data-dense tuning | Only direction reproducible on both surfaces |
| Theme posture | Light-first, full dark theme | User decision |
| Default per surface | Dashboard opens light; widget opens dark | Widget is always-on-top at 0.7–1.0 opacity; a white card glares over other work. Same tokens, different side selected — nothing redefined |
| Accent | Blue (`Dari` brand blue lineage) | Green already carries semantic meaning (success/streak). The skill's rule keeps semantic colour separate from the accent |
| Architecture | One token module, two consumers | Structurally enforces coherence; a colour change is a one-line edit |
| Widget change | Presentation only | Preserves review-loop invariants and the 176 passing tests |
| Fonts | Self-hosted | Dashboard runs locally; a CDN link breaks it offline |
| Theme toggle | Included | Without one, "light-first" is invisible on a dark-OS machine |

## 4. Token system

### 4.1 Source of truth

`design_tokens.py` at the repo root. Plain dicts, no dependencies. Exports `LIGHT`, `DARK`, `TYPE_SCALE`, `SPACING`, `FONTS`.

Three consumers:

1. **`config.py`** imports it and derives `UI_CONFIG` colour/font values for the widget (dark set).
2. **`static/css/tokens.css`** is generated from it by `scripts/build_tokens.py` and committed.
3. **Chart.js** reads the generated custom properties at runtime via `getComputedStyle(document.documentElement)`, replacing the ad-hoc `isDarkMode` colour logic in `static/js/analytics.js`.

### 4.2 Palette

All values below are verified to meet WCAG AA (4.5:1) for every text-on-ground pair in their own theme. Verification is automated — see §7.

**Light (dashboard default)**

| Token | Value |
|---|---|
| `ground` | `#FFFFFF` |
| `surface` | `#FFFFFF` |
| `surface-sunken` | `#F5F6F8` |
| `ink` | `#111318` |
| `ink-2` | `#4A5260` |
| `ink-muted` | `#626B7A` |
| `rule` | `#D9DDE4` |
| `rule-strong` | `#111318` |
| `accent` | `#1D4ED8` |
| `accent-ink` | `#FFFFFF` |
| `accent-quiet` | `#E8EDFB` |
| `success` | `#0F7B4F` |
| `warning` | `#9A6400` |
| `danger` | `#B4271F` |

**Dark (widget default)**

| Token | Value |
|---|---|
| `ground` | `#0D1117` |
| `surface` | `#151B24` |
| `surface-sunken` | `#10161E` |
| `ink` | `#E9EDF4` |
| `ink-2` | `#B3BDCD` |
| `ink-muted` | `#7F8B9D` |
| `rule` | `#28313F` |
| `rule-strong` | `#E9EDF4` |
| `accent` | `#38BDF8` |
| `accent-ink` | `#06212E` |
| `accent-quiet` | `#10243A` |
| `success` | `#34D399` |
| `warning` | `#E0A83C` |
| `danger` | `#FF8B81` |

**Brand continuity.** The existing brand colours (`brand_fact_color` `#34D399`, `brand_dari_color` `#38BDF8` in `config.py`) return unchanged as the dark theme's `success` and `accent`. Light mode uses deepened counterparts because the originals measure 1.92:1 and 2.14:1 on white and fail AA. Near-black is `#111318` rather than pure black — a slight blue bias toward the accent, so the neutral reads as chosen.

### 4.3 Type scale

Steps: `10 · 11 · 12 · 14 · 16 · 20 · 28 · 40` (px).

| Role | Size / line-height | Weight | Tracking |
|---|---|---|---|
| `display` | 40 / 1.0 | 700 | -0.03em |
| `h1` | 28 / 1.1 | 700 | -0.02em |
| `h2` | 20 / 1.2 | 600 | -0.01em |
| `body` | 16 / 1.55 | 400 | 0 |
| `dense` | 14 / 1.45 | 400 | 0 |
| `small` | 12 / 1.4 | 400 | 0 |
| `label` | 11 / 1.2 | 600 | 0.14em, uppercase |
| `micro` | 10 / 1.2 | 500 | 0.16em, uppercase |

`label` is the Swiss eyebrow and is the primary structural device for section identification.

### 4.4 Fonts

One family throughout — the authentic Swiss move — with a monospace second voice for figures.

| Surface | UI family | Figures |
|---|---|---|
| Dashboard | Archivo (self-hosted, `static/fonts/`) | IBM Plex Mono (self-hosted) |
| Widget | Segoe UI, fallback Arial | Consolas |

tkinter can only use locally installed fonts, so the widget uses the Windows-native counterparts rather than loading the dashboard's faces. Segoe UI is chosen over Arial as the primary because it renders materially better at the widget's 8–16px sizes; Arial is the fallback and is the closer Helvetica analogue.

`config.get_font()` exposes five roles: `title`, `normal`, `small`, `large`, `stats`. Consolas applies to `stats` only — the role carrying counts, levels and timings. The other four use Segoe UI.

### 4.5 Spacing and density

| Token | Value |
|---|---|
| `grid-gap` | 8px |
| `card-padding` | 12px |
| `card-padding-comfortable` | 20px |
| `row-height` | 36px |
| `header-height` | 56px |
| `radius` | 0 |
| `shadow` | none |

Separation is by 1px `rule` borders throughout. Tabular figures (`font-variant-numeric: tabular-nums`; Consolas in the widget) wherever digits align in columns.

## 5. Dashboard work

### 5.1 Information architecture — unchanged

The existing IA is sound and is retained: navbar, XP progress section, metrics section, lifetime stats section, and seven tabs (`overview`, `progress`, `insights`, `sessions`, `questions`, `achievements`, `ai-usage`). This is a restyle within the existing structure, not an IA rewrite.

### 5.2 CSS

`static/css/analytics.css` (2,654 lines) is rewritten against the tokens:

- `radius: 16px → 0` throughout
- the eight-step shadow scale is removed; separation becomes 1px `rule` borders
- gradient-filled numerals become solid `ink`
- padding tightened to `card-padding`; table rows to `row-height`
- tabular figures on all numeric columns

### 5.3 Charts

A single Chart.js defaults object reads the CSS custom properties, so all 35 canvases inherit theme automatically. Per-chart colour literals and the `isDarkMode` branching in `static/js/analytics.js` are removed.

**Colour policy.** Swiss mandates a single accent, but categorical charts (Category Distribution, Category Reviews, Questions by Category, and similar) need to distinguish series.

- Single-series charts use `accent` alone.
- Categorical charts use an ordered ramp defined once in `design_tokens.py` as `CATEGORICAL_LIGHT` / `CATEGORICAL_DARK`, derived from the accent hue plus desaturated companions. Every entry is contrast-checked against its own ground by the test in §7.2.
- The ramp is capped at 6 entries. A chart needing more series does not extend the ramp; it switches to a sorted bar chart with direct labels.
- Colour never carries meaning alone. Direct labels and legends carry it; colour reinforces. This is the skill's explicit chart anti-pattern ("Relying on color alone to convey meaning").

### 5.4 Theme

Default light. Honours `prefers-color-scheme: dark`. A manual toggle overrides both and persists the choice in `localStorage`.

### 5.5 Fonts

Archivo and IBM Plex Mono are self-hosted under `static/fonts/` with `@font-face` declarations and real fallback stacks. No external font requests, so the dashboard works offline.

## 6. Widget work

### 6.1 Colour attributes

`factdari.py` reads colour into 12 attributes, each assigned exactly once in `__init__` from `UI_CONFIG`. They are renamed from appearance-based to semantic roles and re-pointed at the dark token set:

| Current | Becomes | Usages |
|---|---|---|
| `BG_COLOR` | `GROUND` | 76 |
| `TEXT_COLOR` | `INK` | 46 |
| `GREEN_COLOR` | `SUCCESS` | 26 |
| `STATUS_COLOR` | `WARNING` | 16 |
| `RED_COLOR` | `DANGER` | 16 |
| `BLUE_COLOR` | `ACCENT` | 15 |
| `GRAY_COLOR` | `INK_MUTED` | 8 |
| `LISTBOX_BG_COLOR` | `SURFACE` | 4 |
| `TITLE_BG_COLOR` | `SURFACE_SUNKEN` | 3 |
| `YELLOW_COLOR` | `WARNING` | 2 |
| `BRAND_FACT_COLOR` | `SUCCESS` | 2 |
| `BRAND_DARI_COLOR` | `ACCENT` | 2 |

In dark mode the surfaces order `ground #0D1117` < `surface-sunken #10161E` < `surface #151B24`. This deliberately inverts the widget's current relationship, where the title bar (`#000000`) is *darker* than the body (`#1E1E1E`). Under Swiss the title bar becomes a slightly lighter band separated by a 1px rule rather than a darker block.

The 214 call sites are a mechanical rename. `YELLOW_COLOR` and `STATUS_COLOR` both collapse into `WARNING`; `BRAND_FACT_COLOR`/`BRAND_DARI_COLOR` collapse into `SUCCESS`/`ACCENT`, which preserves the wordmark's existing appearance exactly in dark mode.

The widget ships dark-only in this work. The token module defines both themes and the widget reads the dark set; no widget-side theme toggle is built. Adding one later requires no token changes.

### 6.2 Visual changes

- `corner_radius: 15 → 0`
- `font_family: Trebuchet MS → Segoe UI`; figures in Consolas
- spacing moved onto the shared scale
- window opacity and always-on-top behaviour unchanged

### 6.3 Explicitly not touched

The review loop, `start_reviewing()` / `track_fact_view()`, timer pausing on modals, `IDLE_TIMEOUT_SECONDS` handling, session lifecycle, question-refresh countdown, the OpenRouter integration and all gamification hooks. This change is presentation only.

## 7. Testing

Existing suite: 176 tests, all currently passing. They must remain passing.

Three new tests are added, because an unenforced design system decays:

1. **Token staleness.** `scripts/build_tokens.py` regenerates `static/css/tokens.css`; the test fails on any diff against the committed file. `tokens.css` cannot drift from the Python source.
2. **Contrast.** Every text-on-ground pair in both themes is asserted at ≥4.5:1 using WCAG relative-luminance maths. This encodes the skill's highest-priority rule permanently. The palette in §4.2 has been verified against this test; `ink-muted` was moved from `#737C8C` to `#626B7A` because the former measured 4.21:1 on `ground` and 3.89:1 on `surface-sunken`.
3. **No literal colour.** No literal hex remains in `factdari.py` or `analytics.css`; every colour resolves through a token.

## 8. Non-goals

- No change to database schema, queries or Flask routes.
- No change to any review, session, gamification or AI logic.
- No dashboard information-architecture rewrite; tabs and sections are retained.
- No re-platforming of the widget away from tkinter.
- No new dependencies.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Widget rename touches 214 call sites | Mechanical, single-pass, covered by the existing suite |
| Swiss can read cold | The accent is where warmth returns — one colour, used only where it means something (today's bar, the active control). It does not become a second brand colour |
| Categorical charts strain a single-accent system | Explicit ramp policy in §5.3; colour never carries meaning alone |
| CSS rewrite is large (2,654 lines) | Tokens land first and are tested before any consumer is rewritten |
| Widget visual identity changes completely | Intended and confirmed; stated plainly for the record |

## 10. Sequence

1. `design_tokens.py` plus the contrast test — the system, proven, before any consumer.
2. `scripts/build_tokens.py` plus `tokens.css` and the staleness test.
3. Dashboard: fonts self-hosted, `analytics.css` rewritten, theme toggle.
4. Dashboard: Chart.js defaults and colour policy.
5. Widget: semantic rename, re-point to tokens, flatten, fonts.
6. Full suite, plus the no-literal-colour test.
