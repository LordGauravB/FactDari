# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Plain HTML, CSS and JavaScript served by the existing Flask app (`analytics_factdari.py`), with no framework and no build step (owner's choice, 05-12-2026). The page reads the Flask JSON API. Python tests cover the server; pure page logic can be tested with the repo's Node `.mjs` test runner, as before.

## Users

- **Primary: the FactDari owner.** They open the page from the desktop widget's analytics button, in a desktop browser on the same Windows PC (`http://localhost:5000`). Their reviewing happens in short widget sessions, mostly in the morning: about 34 facts and 9 minutes per session, a median of 5 seconds per fact, and 9am as the busiest hour. One profile exists today.
- **Secondary: portfolio viewers.** They are people who see the project's README screenshots or a demo. They meet the page cold, often as a static screenshot, with no context about what FactDari is.

## Product Purpose

FactDari is a personal fact-learning tool. A frameless, always-on-top desktop widget (tkinter) shows facts from the owner's own collection, at random or in sequence. It times every view, lets the owner mark facts known or favourite, asks AI-generated questions for active recall, explains facts with AI on demand, and rewards activity with XP, levels, review streaks and achievements.

The analytics page is the read-only window onto everything the widget records. It must help the owner:

1. **See whether they're keeping up:** when they last reviewed, streaks, quiet gaps, and which days and hours they review.
2. **Understand their learning:** what is known, coverage by category, facts never or rarely seen, and favourites.
3. **Track level and achievements:** level, XP, unlocked achievements, and the next goal in each track.
4. **Keep an eye on the app:** AI usage and cost, session lengths, reading time, and edits and deletions.

Success looks like this. One look answers "how am I doing, and what's next?". A portfolio viewer understands from a single screenshot what FactDari does and what its owner has done with it.

## Positioning

Facts come to the owner in a small always-on-top widget during their day, not in a separate study app. Each view is timed to the second, and each fact's AI questions are regenerated after 50 reviews of it. AI spend is the provider-reported cost (OpenRouter `usage.cost`), not an estimate. The analytics page is where that fine-grained record becomes visible.

## Operating Context

- **Storage and access.** Data lives in a local SQL Server Express database (`FactDari`). The widget and `gamification.py` write to it, and the Flask API only reads it. Every timestamp is London wall-clock time, written via `dbo.LondonNow()`.
- **Hosting.** Flask runs in debug mode on localhost only. The page must not be exposed publicly.
- **Entry point.** The widget's analytics button opens `/`, which returns 404 until this page exists.
- **Activity is bursty.** There are 30 active days between 22-12-2025 and 23-08-2026, followed by 104 days with no activity (as of 05-12-2026). The longest run is 14 consecutive days (22-12-2025 to 04-01-2026). The page will often be opened after a gap, so a quiet period is a normal state, not an error.
- **Screenshots.** The README is the main way strangers see the page. The previous analytics page had six README screenshots.

## Capabilities and Constraints

- **Data on hand (profiled 05-12-2026):**
  - 1,511 fact views, 23 deletions and 8 edits (FactLogs)
  - 44 review sessions
  - 795 facts in 16 categories, all imported on 22–23-12-2025, so "facts added over time" has no story to tell
  - 670 facts seen at least once, 125 never seen, 104 marked known, 9 favourites, and per-fact review counts from 1 to 7
  - 2,004 AI-generated questions across 668 facts, and 1,462 question views
  - 758 AI calls, costing US$0.12 in total
  - Level 11 with 4,199 XP, and 18 of 80 achievements unlocked
- **Question views record only when a question was shown and how long it was read. No right or wrong answer is stored**, so no accuracy metrics exist.
- **API.** There are six read-only JSON endpoints in `analytics_factdari.py`: `/api/today`, `/api/progress`, `/api/explore/facts`, `/api/explore/sessions`, `/api/explore/timing` and `/api/ai`. CSRF protection is on, and every route has its own rate limit. Every query must be scoped to the active ProfileID.
- **Dates.** The page uses UK formats everywhere: `DD-MM-YYYY` for dates and `DD-MM-YYYY HH:MM:SS` (24-hour) for datetimes. The API returns naive ISO datetimes in London time, and the page does the formatting. A browser's locale or UTC parsing must never shift a date.
- **Deleted facts.** Totals include activity on facts since deleted. Ranking lists exclude them. The activity feed and the AI log show the content snapshot taken at the time.
- **Review streak.** The streak shown is derived from review days in FactLogs, not from the gamification check-in counter. Streak achievements still key off check-ins; this mismatch is known and accepted.
- **Level cap.** The stored level stops at 99 until every achievement is unlocked.
- **Design tokens.** `tokens.json` is the single source of truth for the widget's palette, fonts and type sizes. Every text colour in it is tested to reach 4.5:1 contrast.
- **No paid services.** Building the page uses no paid services, no API keys, and no AI or image generation (owner, 05-12-2026).
- **Open decisions:**
  - Whether the web page shares the widget's `tokens.json` or keeps its own tokens.
  - Whether to offer a profile switcher (only one profile exists).
  - Whether third-party code and fonts are vendored or loaded from a CDN.

## Brand Commitments

- The name is **FactDari**.
- The widget's icon set is drawn for FactDari: SVG sources in `Resources/application_icons/svg/`, rendered by `scripts/build_icons.py` to the PNGs the widget loads (star, known, AI, analytics, add, edit, delete, info, speaker, home). Solid and one colour each; an off state is an outline and its on state the same shape filled gold.
- No logo, tagline or voice guide exists.

## Evidence on Hand

- The owner's real history is in the local database (see Capabilities). Screenshots should show this real data. Sample data must never be passed off as real.
- Widget screenshots are in `Resources/application_images/`: home page, main fact window, add, edit, delete, and keyboard shortcuts.
- The previous analytics page, its screenshots and its design documents were deleted in commit `200df2c` ahead of this from-scratch rebuild.
- Absent, and not to be fabricated: testimonials, user counts, answer accuracy, and any activity after 23-08-2026.

## Product Principles

1. **Honest over flattering.** Show real numbers, including gaps and zeros. Never pad, smooth or invent activity.
2. **Built for coming back.** The page must read well after weeks away. Lead with where the owner stands and what comes next, not with empty counters for today.
3. **Every number answers one of the four jobs.** Sparse data gets a compact form, not a large empty chart.
4. **Readable cold.** A stranger looking at one screenshot should grasp what FactDari is and what its owner has achieved.
5. **Exact about time.** Use London dates, UK formats and human-scale durations.

## Accessibility & Inclusion

The page carries over the widget's enforced rule that body text reaches 4.5:1 contrast, and targets WCAG 2.2 AA throughout:
- full keyboard operation with visible focus;
- motion that respects reduced-motion settings;
- a text or table alternative for every chart, so the data never depends on colour or hover alone.
