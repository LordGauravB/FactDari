# FactDari analytics page: plan

Draft for sign-off, 05-12-2026. Nothing is built yet. Every number below comes from the FactDari database as it stands today; the last activity was on 23-08-2026.

## 1. Who it's for and what it must answer

- **You**, clicking the widget's analytics button. It opens `http://localhost:5000` in your browser on the same PC, often after weeks away.
- **People reading the README.** They see a screenshot cold and need to grasp what FactDari is.

The first screen should answer, at a glance, *how am I doing, and what's next?* Everything on the page serves one of four jobs:

1. **Am I keeping up?** When I last reviewed, my runs and gaps, and when I review.
2. **What have I learned?** Known facts, coverage by category, and facts never seen.
3. **Where am I in levels and achievements?** Level, XP, and the next goal in each track.
4. **Is the app behaving?** AI use and cost, questions, and sessions.

## 2. What the data can show

Worth showing:

| Area | What's there |
|---|---|
| Reviewing | 1,511 timed fact views on 30 days between 22-12-2025 and 23-08-2026, from 1 to 189 a day. They fall into 44 sessions of about 9 minutes and 34 facts each. 9am is the busiest hour. |
| Collection | 795 facts in 16 categories: 670 seen, 125 never seen, 104 known and 9 favourites. Every fact in Mathematics and Nature has been seen. Technology has 29 facts never seen. |
| Repetition | 224 facts seen once, 355 seen two or three times, and 91 seen four to nine times. |
| Progress | Level 11, with 299 of the 1,000 XP needed for level 12. 18 of 80 achievements unlocked across 7 tracks. The nearest are "Favorite 10 facts" (9 of 10) and "Edit 10 facts" (8 of 10). |
| AI | 2,004 questions generated for 668 facts, shown 1,462 times. 758 AI calls, costing US$0.12 in total. |

Not worth a chart:

- **Facts added over time.** All 795 were imported on 22–23-12-2025, so the chart would be a single spike.
- **Answer accuracy.** It isn't recorded, so the page never shows a score or implies one.
- **Today's counters as the headline.** They're zero on most days you'll open the page, and have been for 104 days.

## 3. The look: Classroom Periodic Table

You picked this on the decision page. Your collection is drawn as a classroom wall chart. Each category is an element tile. Facts you've never seen are left as gaps, the way Mendeleev left empty boxes in his 1869 table for elements nobody had found yet.

**Each colour has one meaning, and keeps it across the whole page:**

| Colour | Means |
|---|---|
| Ink navy | Structure and text: the top bar, symbols, figures, and anything that has happened. |
| Green | Known facts. A tile's shade shows how much of that category you know. |
| Yellow | What's next: the nearest goals and the next achievement tier. |
| Dashed outline, no fill | Not yet: facts never seen and achievements still locked. |
| Violet | AI: questions, explanations and cost. |

The background is light, like a printed chart. Exact colours are picked at build time. Each is tested for text contrast (at least 4.5:1) and run through the dataviz colour-blindness checker.

**Type:** one plain grotesque family, in bold for symbols and regular for text, with fixed-width figures in tables so columns line up. My proposal is Libre Franklin (see decision 2).

**Signature pieces:**

1. **Category tiles.** The 16 categories as element tiles, largest first. Each tile shows:
   - its fact count (top left);
   - how many facts are never seen, beside a dashed box (top right), or a tick if none are;
   - a two-letter symbol and the full category name;
   - how many facts are known.

   The tile's shade shows the share known, in five steps from under 10% to 75% or more. Today 6 tiles sit in the lightest step and 8 in the next. Mathematics and Nature sit in the third.
2. **A key tile.** Real wall charts enlarge one element (usually hydrogen) and label each part of it. This one does the same for a FactDari tile. It is what makes a screenshot readable to a stranger.
3. **The gaps.** On the Collection page, each of the 795 facts is a small cell, and never-seen facts are dashed empty slots.
4. **The achievements table.** The 7 tracks are rows and their tiers are columns. Unlocked tiers are solid, the next one is yellow and the rest are dashed.

**Guardrails:**

- Tiles go in order of fact count, never in periodic-table positions, which would imply links between categories that don't exist.
- Symbols come from the category names by a fixed rule, so a new category gets one automatically. Today's are Te, Gk, An, Hm, Sa, Sc, Di, Ge, Fd, Es, Hi, Ll, Ma, Ac, Pl and Na. Six of them match real chemical symbols (Na here is Nature, not sodium), so the full name is always printed underneath.
- No chemistry jokes in the wording, and no beakers, atoms or glow effects.

## 4. The five pages

Tabs sit in the navy top bar: **Overview, Activity, Collection, Achievements, AI & app**. The bar also shows when the data was read, in London time, with a refresh button.

### Overview

The first screen, sketched with today's data (not to scale):

```
NAVY BAR   FactDari   Overview  Activity  Collection  Achievements  AI & app      Data as of 05-12-2026 10:42:13   Refresh

Last review 23-08-2026, 104 days ago. Your best run is 14 days, 22-12-2025 to 04-01-2026.
795 facts in 16 categories, reviewed in the FactDari desktop widget since 22-12-2025.

┌─────┬─────┬─────┬─────┬─────┬─────┬─────┬─────┐   Level 11
│ 147 │ 145 │ 121 │  59 │  54 │  45 │  41 │  31 │   ███░░░░░░░  299 of 1,000 XP to level 12
│ Te  │ Gk  │ An  │ Hm  │ Sa  │ Sc  │ Di  │ Ge  │
├─────┼─────┼─────┼─────┼─────┼─────┼─────┼─────┤   Next goals
│  29 │  27 │  27 │  25 │  14 │  13 │  13 │   4 │   Favorite 10 facts      9 of 10
│ Fd  │ Es  │ Hi  │ Ll  │ Ma  │ Ac  │ Pl  │ Na  │   Edit 10 facts          8 of 10
└─────┴─────┴─────┴─────┴─────┴─────┴─────┴─────┘   Delete 50 facts       23 of 50
  Key: shade = share known, dashed box = never seen  Know 300 facts       104 of 300

▮▮▮▮▮▮▮▮▮▮▮▮▮▮     ▮▮▮▮ ▮    ▮   ▮       ▮▮ ▮      ▮ ▮      ▮ ▮    ▮ ▮   ..............................
└ best run, 14 days ┘                                                    └── 104 days, no reviews ──┘
22-12-2025                                                                                 05-12-2026
```

| Section | What it shows | Form |
|---|---|---|
| Status line | A plain sentence on the last review and the best run. Under it, one context line saying what FactDari is, built from real figures. | Text |
| Category tiles | Signature piece 1, with the key tile. Hovering over or focusing a tile shows all its numbers. Clicking opens that category on the Collection page. | Element tiles |
| Level and next goals | Level 11 with an XP bar to level 12. Below it, the 4 nearest goals, one row each: the name, a bar and a figure such as "9 of 10". | Meter and meter list |
| History strip | Every day from 22-12-2025 to today. Each active day gets a column whose height is the number of facts viewed; quiet days are bare baseline. The 14-day best run is bracketed, and the quiet stretch since 23-08-2026 is labelled "104 days, no reviews". | Column strip |
| Recent activity (below the fold) | The last 10 events (views, edits, deletions and unlocks), grouped by day, with each fact's text. | List |
| Questions and AI (below the fold) | One line, "2,004 questions generated, shown 1,462 times, US$0.12 spent on AI", linking to the AI & app page. | Figures |

The status line changes with the state:

- **Quiet (as today):** "Last review 23-08-2026, 104 days ago. Your best run is 14 days, 22-12-2025 to 04-01-2026."
- **Reviewed today:** for example, "34 facts reviewed today, day 6 of your current run. Your best is 14 days."
- **New, empty database:** "No reviews yet. Review a few facts in the widget and this page fills in."

### Activity: am I keeping up?

| Section | What it shows | Form |
|---|---|---|
| Headline figures | The last review (date and days ago), the current run, the best run with its dates, and active days (30 of 349). | 4 stat tiles |
| Month by month | Facts viewed per month from December 2025 to now, empty months included. | Column chart |
| Runs and gaps | Each run of consecutive review days and each quiet gap, with dates and views. | A larger history strip and a table |
| When you review | Weekday by hour, with Monday first, shaded by views. A one-line summary sits above, such as "Your busiest hour is 09:00." | Heatmap |
| Sessions | All 44 sessions: typical length and facts per session, how lengths spread, and a sortable table of every session. | Stat tiles, histogram and table |
| Reading time | Seconds spent per fact (median 5 s): how they spread, and the median for each category. | Histogram and ranked bars |

### Collection: what have I learned?

| Section | What it shows | Form |
|---|---|---|
| Wall chart | All 795 facts as cells, in 16 category blocks with the same order and symbols as the tiles. Known facts are green, seen facts navy tint, never-seen facts dashed slots. Hovering over a cell shows the fact's text. A switch outlines your 9 favourites. | Cell grid |
| Category table | For each category: facts, seen, never seen, known (with a bar), favourites, reviews, question coverage and last reviewed. Sortable. It also serves as the wall chart's text version. | Table with bars |
| How often facts come round | 125 never seen, 224 seen once, 355 two or three times, and 91 four to nine times. | Columns |
| Known over time | Facts marked known, added up by date. | Step line |
| Fact list | Search, filter, sort and page through every fact. Filters: category, known, favourite, never seen and question coverage. | Table |
| Changes | Adds, edits and deletions, showing deleted facts' text as it was. | Short list |

### Achievements

| Section | What it shows | Form |
|---|---|---|
| Level | Level 11 and 4,199 XP, with 299 of 1,000 XP towards level 12. A short note explains that level 100 needs every achievement unlocked. | Large figure and meter |
| Achievements table | 7 tracks and 80 tiers. Each cell shows its target (5, 10, 50 and so on up to 100k; streaks run from 3 to 365 days). Unlocked tiers are solid, with the date on hover. The next tier is yellow and shows progress. Locked tiers are dashed. | Cell grid |
| Next goal in every track | All 7 tracks, nearest first: favourites 9 of 10, edits 8 of 10, deletions 23 of 50, known 104 of 300, reviews 1,485 of 5,000, adds 0 of 5, and the streak (best 14 days, next 30). | Meter list |
| Recent unlocks | Up to 10, with dates and XP earned. | List |

A plain note under the streak row: streak achievements count the days you started a review session. That can differ slightly from the review days on the history strip.

### AI & app

| Section | What it shows | Form |
|---|---|---|
| Headline figures | Total cost (US$0.12), 758 calls with 757 successful, and typical response time. | Stat tiles |
| What the AI did | Question generation (683 calls) and explanations (75): calls, cost and response time for each. | Two-row table with bars |
| Cost by month | Spend per month. | Column chart |
| Response times | Average and slowest 5% for each operation. | Small table |
| Models and providers | Calls, cost and response time per model and provider. Most calls went to DeepSeek V3.1 through Together. The current setup, DeepSeek V4 Pro through OpenRouter, has handled 1 call so far. | Table |
| Questions | 2,004 generated for 668 facts, shown 1,462 times, with an average reading time of 5.6 s. Also the facts closest to their next question refresh, which happens every 50 reviews. | Figures and list |
| Recent AI calls | The last 50: time, operation, fact text, tokens, cost, response time and status. | Table |

## 5. States

- **Quiet spell (as today).** The page leads with the last review and the days since. The history strip shows the gap. No large "0 today" anywhere.
- **Reviewing today.** The status line switches to today's numbers, and the history strip's last column grows.
- **Empty database.** Each page says in one line what will appear here and how: by reviewing in the widget.
- **Server down or a request fails.** The affected section says so and offers a retry. It never shows zeros instead. Flask sends its errors as HTML pages, so the page checks a response is JSON before reading it.
- **Loading and refreshing.** The layout holds its shape. On refresh, the old numbers stay, dimmed, until the new ones arrive, with no flashing placeholders.
- **Deleted facts.** Totals include their activity. Rankings leave them out. Feeds and logs show their text as it was, marked as deleted.
- **Growth.** The layout copes with about 30 categories (tiles wrap onto more rows), a few thousand facts (cells shrink and blocks wrap) and hundreds of sessions (tables page). Long names like "Language & Linguistics" wrap onto two lines.

## 6. Layout and interaction

- **Desktop first.** Checked at 1920×1080, 1440×900 and 1366×768. Tiles run 8 across, then 4 across on a tablet and 2 or 3 across on a phone, where the charts stack.
- **Every chart:**
  - hover and keyboard focus show the same details;
  - a "Show table" switch gives its numbers as a table;
  - a one-line summary says it in words.
- **Keyboard:** fully usable from the keyboard, with a visible focus ring. Arrow keys move through the tiles and the cell grids.
- **Motion:** little, and none when the computer asks for reduced motion.
- **Dates:** DD-MM-YYYY and DD-MM-YYYY HH:MM:SS, in London time, all through one formatting module. Never the browser's own locale.
- **Money:** in US dollars, which is what the AI providers bill in, with enough decimals that a small call doesn't show as zero.
- **Refresh:** the data is read again when you switch back to the browser tab, so a session you just finished in the widget shows up.

## 7. Server changes and tests

The six existing endpoints stay. Every addition is read-only, scoped to the active profile and rate-limited like the existing routes, and gets dates from `london_today()`.

| Change | Why |
|---|---|
| `GET /` serves the page and `/static/` its files. A Content-Security-Policy header lets the page load only from this server. | The widget's button opens `/`, and the page fetches nothing from the internet. |
| New `/api/history`: every active day (views, sessions, seconds), the first review date, today's date, and each run with its start and end dates | The history strip, the monthly chart and the runs table. The current API only covers 14 days. |
| `/api/progress`: add seen, never seen and last reviewed for each category | The tiles and the wall chart. |
| `/api/progress`: add each track's current count and next target, counted the way `gamification.py` counts them | Next goals and the achievements table. The streak shows 0 once the last check-in is older than yesterday; the stored value of 1 is out of date. |
| New `/api/collection`: one short row per fact (category, state, reviews, favourite, last seen, number of questions, and the first 140 characters of its text) | The wall chart. |
| `/api/explore/sessions`: add lifetime totals | Totals stay right after the 100th session. |
| `/api/ai`: add a breakdown by model, spend by month, and lifetime question figures | The AI & app page. The current question figures cover only the last 30 days. |
| `asOf` (London time) in each response | The "Data as of" stamp. |

Tests:

- **pytest** for every change: response shape, profile scoping, London dates and the deleted-fact rules. A database-backed test for each, marked `integration`.
- **JavaScript tests.** The old Node setup (`node --test`, no npm install, run by pytest) was deleted with the old page, and comes back. pytest runs it twice: in local time and in Los Angeles time, which catches dates that render a day early. It covers date and number formatting, run detection, the symbol rule, shade steps and sorting.
- **A contrast test** for the page's colours, like the existing one for the widget.

## 8. Build order

Each step ends with the tests passing and a look at the real page in a browser.

0. **Groundwork.** Record the design direction in Impeccable's surface brief (its process requires this before code). Bring back the Node tests, add the page's colours, and add the font.
1. **Server.** The API changes in section 7, with tests.
2. **Shell.** The `/` route, the top bar and tabs, data loading and error states, date and number formatting, and the shared chart parts: columns, heatmap, meters, cells, tooltip and table view.
3. **Overview.**
4. **Collection.**
5. **Activity.**
6. **Achievements.**
7. **AI & app.**
8. **Finish.**
   - Impeccable's independent finish review, and its fixes.
   - An accessibility pass: Lighthouse and a keyboard walk-through.
   - DESIGN.md and new README screenshots.
   - Updates to CLAUDE.md, which still says the page doesn't exist.

## 9. What stays out

- Scores or accuracy, which aren't recorded.
- Nagging or guilt, such as "Don't lose your streak!".
- Confetti, trophies or glowing badges.
- Sample or invented data, on the page or in the screenshots.
- Editing from the page. It only reads; the widget edits.
- Chart libraries, CDNs, fonts loaded from other servers, and tracking. The charts are drawn in SVG by hand, so there is nothing to install or vet.
- Paid services, API keys, and AI or image generation in building it.
- Pie and donut charts, and charts with two y-axes.
- A dark theme, for now (see decision 3).

## 10. Decisions for you

1. **Where the page's colours live.** I recommend a new light section in `tokens.json`, from which `scripts/build_tokens.py` generates the page's CSS, as it did for the old page. That keeps one source for all colours, and the existing contrast tests cover it. The alternative is a separate CSS file with its own test.
2. **Font.** I recommend Libre Franklin. It's free under the open SIL Open Font License, and stored in the repo, so nothing loads from Google. The alternative is Segoe UI: Windows already has it, but it gives the page the same look as every Windows app.
3. **Light only for now?** I recommend yes. The widget stays dark, and a dark version of the page can come later.
