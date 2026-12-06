# FactDari

A lightweight desktop widget application for displaying and managing facts, designed to help you learn and review information throughout your day. FactDari sits on your desktop and provides quick access to categorised facts with built-in analytics tracking.

## Features

- **Desktop Widget Interface**: Minimal, always-accessible widget that stays on your desktop
- **Category Management**: Organize facts into categories for better organization
- **Favorites System**: Mark important facts as favorites for quick access
- **Knowledge Tracking**: Mark facts as "Known" or "Not Known" to track your learning progress
- **Review Tracking**: Automatically tracks when and how often you review each fact
- **Text-to-Speech**: Listen to facts with built-in TTS support
- **Analytics Page**: A local web page of your review history, collection, achievements and AI use (see below)
- **Gamification**: XP, levels, daily streaks, and unlockable achievements
- **Navigation Controls**: Easy navigation through facts with previous/next buttons
- **Search & Filter**: Filter facts by category, favorites, or knowledge status
- **Dark Theme**: Eye-friendly dark interface with customizable transparency
- **AI Explanations**: Get AI-powered explanations for any fact using OpenRouter (DeepSeek V4 Pro, Non-Think mode)
- **AI-Generated Questions**: Automatically generate review questions from facts to test your knowledge

## Key Functionality

### Main Application
- View random facts or navigate sequentially through your collection
- Add, edit, and delete facts directly from the widget
- Mark facts as favorites or known/unknown
- Category-based filtering
- Speech synthesis for audio learning
- Automatic review logging
- Click the level text to view achievements
- AI-powered fact explanations with usage tracking
- AI-generated questions for active recall practice

### Analytics Page

The widget's analytics button opens a web page served by `analytics_factdari.py`
on this PC. It is laid out like a classroom periodic table: each category is an
element tile in its own poster colour, ordered by how many facts it holds and
filled up as you learn it, and the facts you have never seen show as dashed
gaps. Achievements are a sticker chart of gold stars. It has five pages:

- **Overview**: your last review and best run in one sentence, the category
  tiles, your level and the next goals, a calendar of every day since your
  first review, your latest activity, and the questions and AI at a glance.
- **Activity**: four headline figures, a wall calendar of every day (each
  review day in the colour of the category you read most, the best run
  outlined with a gold star), when in the week and the day you review, every
  session as a square, and how long a fact takes to read.
- **Collection**: every fact as one square on a wall chart, how often facts
  come round, facts known over time, a searchable list of every fact, and the
  latest adds, edits and deletions.
- **Achievements**: every achievement as a grid of targets, and the next goal
  in every track.
- **AI & app**: what the AI cost and did, cost by month, models and providers,
  the questions it wrote and the facts closest to new ones, and the latest
  calls.

Every chart has a "Show as table" button, and its hover readout is also
reachable with the keyboard. The page is plain HTML, CSS and JavaScript: no
build step, no chart library, and nothing loaded from the internet. Its design
system is in [DESIGN.md](DESIGN.md). The data comes from the page's JSON
endpoints (`/api/today`, `/api/progress`, `/api/explore/facts`,
`/api/explore/sessions`, `/api/explore/timing`, `/api/ai`, `/api/history` and
`/api/collection`).

## Installation

1. Clone this repository
2. Install required Python packages:
   ```
   pip install -r util/requirements_factdari.txt
   ```
3. Set up the database: run `database_setup/factdari_setup.sql` in SSMS or `sqlcmd`, on SQL Server 2016 or later (Express is fine). It creates the `FactDari` database with 16 categories, 818 starter facts and the 80 achievements. **It deletes any existing `FactDari` database first**, so run it once, or back the database up before running it again.
4. Configure your database connection in `config.py`
5. (Optional) Set your OpenRouter API key for AI explanations:
   ```
   # Windows (PowerShell)
   $env:FACTDARI_OPENROUTER_API_KEY = "your-api-key"
   # Or set permanently via System Environment Variables
   ```
6. Run the application:
   ```
   python factdari.py
   ```

## Usage

### Main Widget
- **Home Page**: Shows statistics and quick actions
- **View Facts**: Click "Show Random Fact" or use navigation arrows
- **Add Facts**: Click the "+" button to add new facts
- **Edit/Delete**: Use the edit and delete buttons when viewing a fact
- **Mark Favorite**: Toggle the star icon to mark/unmark favorites
- **Mark Known**: Use the checkmark to track your knowledge progress
- **Filter**: Use the category dropdown to filter facts
- **Listen**: Click the speaker icon for text-to-speech
- **AI Explain**: Click the AI icon (or press `x`) to get an AI-generated explanation of the current fact

### Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `h` | Go to Home page |
| `r` | Start Reviewing |
| `Left Arrow` / `p` | Previous fact |
| `Right Arrow` / `n` | Next fact |
| `Space` / `Enter` | Reveal answer (Space also advances after reveal) |
| `a` | Add new fact |
| `e` | Edit current fact |
| `d` | Delete current fact |
| `f` | Toggle favorite |
| `k` | Toggle known/easy |
| `x` | AI explain fact |
| `v` | Speak fact (TTS) |
| `g` | Open Analytics |
| `c` | Manage Categories |
| `l` | View Achievements |
| `i` | Show Shortcuts |
| `s` | Set static position |

### Review Timer Pausing

The app tracks how long you spend reviewing each card. To ensure accurate timing, the review timer automatically pauses when you open any dialog or popup:

| Trigger | Description |
|---------|-------------|
| Keyboard Shortcuts (`i`) | Viewing the shortcuts help window |
| Achievements (`l`) | Viewing achievements and progress |
| AI Explanation (`x`) | Getting an AI-generated explanation |
| Question Display | Viewing an AI-generated question for the fact |
| Add Fact (`a`) | Adding a new fact |
| Edit Fact (`e`) | Editing an existing fact |
| Delete Fact (`d`) | Confirming fact deletion |
| Manage Categories (`c`) | Managing categories window |
| Category Dropdown | Opening the category filter dropdown |

The timer resumes automatically when the dialog closes.

### Analytics
- Run the analytics server:
  ```
  python analytics_factdari.py
  ```
- It listens on `http://localhost:5000`: the page is at `/`, and the widget's analytics button (`g`) opens it

## Screenshots

Below are screenshots of the desktop widget and the analytics page. Image files live in `Resources/application_images`.

### Desktop Widget

- Home Page
  
  ![Home Page](Resources/application_images/Home_Page.png)
  
  A compact welcome screen with brand header, quick stats (e.g., total facts, seen today), and a clear “Start Reviewing” call‑to‑action.

- Main Fact Window
  
  ![Main Fact Window](Resources/application_images/Main_Fact_Window.png)
  
  The primary viewing interface showing a random fact with previous/next navigation, favorite and known toggles, text‑to‑speech, category filter, and live stats.

- Keyboard Shortcuts
  
  ![Keyboard Shortcuts](Resources/application_images/Keyboard_Shortcuts_Window.png)
  
  A quick reference to keyboard controls (e.g., Left/Right arrows for navigation, Space/Enter to reveal, Space to advance after reveal, A/E/D for add/edit/delete, F for favorite, K for known).

- Add New Fact
  
  ![Add New Fact](Resources/application_images/Add_New_Fact_Window.png)
  
  Dialog to add a new fact with category selection and content box. Includes duplicate prevention and “Save & Add Another” for rapid entry.

- Update Fact
  
  ![Update Fact](Resources/application_images/Update_Fact_Window.png)
  
  Edit an existing fact’s text or category. Editing is paused from timing; upon close, the review timer resumes.

- Delete Fact Confirmation
  
  ![Delete Fact](Resources/application_images/Delete_Fact_Window.png)
  
  Confirmation prompt before deleting a fact. The app logs a delete action snapshot and updates session counters.

### Analytics Page

- Overview

  ![Analytics Overview](Resources/application_images/Analytics_Overview.png)

  The last review and best run in one sentence, one element tile per category (filled to the share you know; the dashed count is facts never seen), a key tile explaining how to read them, the level and the four nearest goals, and a calendar of every day since the first review, each review day in its main category's colour.

- Activity

  ![Analytics Activity](Resources/application_images/Analytics_Activity.png)

  Four headline figures, then a wall calendar of every day: each review day in the colour of the category read most that day, the best run outlined with a gold star on its last day, and the quiet stretch since the last review dashed. Further down: when in the week and the day reviews happen, every session as a square, and how long a fact takes to read.

- Collection

  ![Analytics Collection](Resources/application_images/Analytics_Collection.png)

  Every fact as one square, grouped by category and drawn in its category's colour: filled in when known, outlined when seen, a dashed gap when never seen. Hover a square, or move through them with the arrow keys, to read the fact.

- Achievements

  ![Analytics Achievements](Resources/application_images/Analytics_Achievements.png)

  Every achievement as a slot on a sticker chart, showing its target: a gold star once earned, the next one with its progress, or an empty dashed slot.

- AI & app

  ![Analytics AI](Resources/application_images/Analytics_AI.png)

  Four headline figures (spend, calls, typical response, tokens), what each task cost, the models and providers, and cost by month, a beaker per month filled to its share of the dearest. Further down: the questions it wrote, the facts closest to new questions, and the latest calls.

### Startup Configuration
For Windows users, use the VBS script to configure automatic startup:
```
util/RunFactDari.vbs
```

## Technical Details

- **Frontend**: Python tkinter for the desktop widget
- **Backend**: SQL Server database for fact storage
- **Analytics**: Flask serving a plain HTML, CSS and JavaScript page over its own JSON API (no build step, no chart library, nothing loaded from the internet)
- **Speech**: pyttsx3 for text-to-speech functionality
- **AI**: OpenRouter API with DeepSeek V4 Pro model (Non-Think mode) for fact explanations and question generation
- **Configuration**: Centralized config.py for all settings
- **Gamification**: SQL-backed XP/levels, daily streak tracking, and achievements (see `gamification.py`)

## Database Schema

- **Categories**: Manages categories for facts (active flag + metadata)
- **Facts**: Stores fact content, category link, global view counts, `QuestionsRefreshCountdown` for question regeneration scheduling, and computed content key for duplicate prevention
- **ProfileFacts**: Per-profile fact state (personal review count, favorite flag, known/easy flag, last viewed date, and `KnownSince` timestamp for learning velocity tracking)
- **ReviewSessions**: Tracks review sessions (start/end, duration, timeout flag, per-session action counters)
- **FactLogs**: One row per view/action (per-view duration, optional session link, action type, content snapshots for deleted facts)
- **GamificationProfile**: Single-row profile for XP, level, streaks, lifetime counters, and AI usage totals
- **Achievements**: Catalog of unlockable achievements (code, category, threshold, reward XP)
- **AchievementUnlocks**: Records which achievements have been unlocked (with notification flag)
- **AIUsageLogs**: Tracks every AI call, explanations and question generation (tokens, billed cost, latency, status, model/provider, reading duration)
- **Questions**: Stores AI-generated questions for facts (question text, generation status, times shown, last shown timestamp)
- **QuestionLogs**: Tracks when questions are displayed to users (session link, timing metrics, reading duration)

Column-by-column reference: [database_setup/schema_definitions.md](database_setup/schema_definitions.md). Diagram: [database_setup/database_ERD.mmd](database_setup/database_ERD.mmd).

## Configuration

Edit `config.py` to customize:
- Database connection settings
- Database driver override via `FACTDARI_DB_DRIVER` (e.g., `ODBC Driver 17 for SQL Server` or `ODBC Driver 18 for SQL Server`)
- With ODBC 18, you may also need:
  - `FACTDARI_DB_ENCRYPT` (e.g., `yes`/`no`)
  - `FACTDARI_DB_TRUST_CERT` (e.g., `yes` if using local/dev without a trusted cert)
- Window dimensions and positioning
- Color schemes
- Font settings
- UI element sizes
- Inactivity timeout behavior
- XP reward tuning

### Inactivity Timeout
- `FACTDARI_IDLE_TIMEOUT_SECONDS` (default: `300`): seconds of no input before the app considers you idle.
- `FACTDARI_IDLE_END_SESSION` (default: `true`): when idle, end the active session as timed out. If set to `false`, only the current fact view is finalized as timed out and the session remains open.

### XP Rewards
- `FACTDARI_XP_REVIEW_BASE` (default: `1`): base XP per completed view
- `FACTDARI_XP_REVIEW_GRACE_SECONDS` (default: `2`): seconds before counting a view
- `FACTDARI_XP_REVIEW_BONUS_STEP_SECONDS` (default: `5`): +1 XP per step beyond grace
- `FACTDARI_XP_REVIEW_BONUS_CAP` (default: `5`): max time-based bonus
- `FACTDARI_XP_FAVORITE` (default: `1`), `FACTDARI_XP_KNOWN` (default: `10`), `FACTDARI_XP_ADD` (default: `2`), `FACTDARI_XP_EDIT` (default: `1`), `FACTDARI_XP_DELETE` (default: `0`)
- `FACTDARI_XP_DAILY_CHECKIN` (default: `2`): XP on daily streak check-in

### Design system

The desktop widget's colours, fonts and type sizes come from a single source
of truth, `tokens.json` (data only, no logic).

After changing `tokens.json`, regenerate the widget's token module:

```bash
python scripts/build_tokens.py
```

This writes `tokens_generated.py` (read by `config.py` for the desktop
widget), which carries a `GENERATED FILE - DO NOT EDIT BY HAND` header — edit
`tokens.json` and regenerate instead of hand-editing it.
`tests/test_build_tokens.py` fails if it drifts from `tokens.json`, so it can
never go stale. Contrast maths (`relative_luminance`, `contrast_ratio`) live in
`scripts/build_tokens.py`. Further tests keep it honest: no literal colours in
`factdari.py`, and every text colour at 4.5:1 contrast or better against each
background the widget uses.

The desktop widget is dark, since it floats above other windows.

The widget's icons are drawn for FactDari, as SVG in
`Resources/application_icons/svg/`: one colour each, on the 20 by 20 grid the
widget shows them at. After changing an icon, or the palette, regenerate the
PNGs the widget loads:

```bash
python scripts/build_icons.py
```

It paints each icon from the dark palette (gold for a favourite or known fact)
and needs Python 3.14 or later, whose Tk can read SVG. The PNGs are committed,
so the widget itself runs on any Python. `tests/test_build_icons.py` fails if a
PNG drifts from its SVG.

The UI/UX guidance skill used to design the system is **not tracked in git**
(`.claude/` is gitignored). To reinstall it:

```bash
git clone --depth 1 https://github.com/nextlevelbuilder/ui-ux-pro-max-skill /tmp/uiux
cp -r /tmp/uiux/.claude/skills/ui-ux-pro-max .claude/skills/
```

### AI Configuration
- `FACTDARI_OPENROUTER_API_KEY` or `OPENROUTER_API_KEY`: Your OpenRouter API key (required for AI explanations and question generation)
- The AI feature uses the DeepSeek V4 Pro model (`deepseek/deepseek-v4-pro`) via OpenRouter
- `FACTDARI_AI_MODEL`: override the model id (default: `deepseek/deepseek-v4-pro`)
- `FACTDARI_AI_ENDPOINT`: override the API endpoint (default: `https://openrouter.ai/api/v1/chat/completions`)
- `FACTDARI_AI_REFERER` / `FACTDARI_AI_TITLE`: optional OpenRouter attribution headers (`HTTP-Referer` / `X-Title`)
- `FACTDARI_AI_REASONING_ENABLED` (default: `false`): runs DeepSeek V4 Pro in Non-Think mode for fast, direct answers; set to `true` to enable thinking
- `FACTDARI_AI_PROMPT_COST_PER_1K` (default: `0.0016`) and `FACTDARI_AI_COMPLETION_COST_PER_1K` (default: `0.0032`): **fallback** per-1K-token prices ($1.60 / $3.20 per 1M, DeepSeek V4 Pro list price). Normally unused — cost tracking logs the actual billed amount OpenRouter returns in `usage.cost` on each response. These apply only if a response omits it.
- Cost tracking is automatic based on token usage
- All AI usage is logged to the `AIUsageLogs` table for analytics
- Questions are cached in the `Questions` table and refresh based on `QuestionsRefreshCountdown`

### Leveling Configuration
- `FACTDARI_LEVEL_TOTAL_XP_L100` (default: `1000000`): total XP to reach Level 100
- `FACTDARI_LEVEL_BAND1_END` (default: `4`): last level of band 1
- `FACTDARI_LEVEL_BAND1_STEP` (default: `100`): XP per level for band 1
- `FACTDARI_LEVEL_BAND2_END` (default: `9`): last level of band 2
- `FACTDARI_LEVEL_BAND2_STEP` (default: `500`): XP per level for band 2
- `FACTDARI_LEVEL_BAND3_END` (default: `14`): last level of band 3
- `FACTDARI_LEVEL_BAND3_STEP` (default: `1000`): XP per level for band 3
- `FACTDARI_LEVEL_BAND4_END` (default: `19`): last level of band 4
- `FACTDARI_LEVEL_BAND4_STEP` (default: `5000`): XP per level for band 4
- `FACTDARI_LEVEL_CONST_END` (default: `98`): end level of the constant step band (start is `BAND4_END+1`; final step is at 99)

## How XP Works

- Per-view reviews: Awards XP when you finish viewing a fact and move away or the view is finalized by inactivity.
  - Base: +1 XP after a short grace (default 2s).
  - Time bonus: +1 for each additional step (default 5s) after grace, capped (default +5).
  - Max per view with defaults: 6 XP (1 base + 5 bonus).
- Daily check-in: The first time you start a reviewing session on a new day, you gain daily XP (default +2) and the app evaluates streak achievements (3, 7, 14, 30, 60, 90, 180, 365 days).
- Actions: Small XP for common actions.
  - Favorite (mark ON): +1 XP (default).
  - Known (mark ON): +10 XP (default).
  - Add fact: +2 XP (default).
  - Edit fact: +1 XP (default).
  - Delete fact: +0 XP (default).
  - Note: These award when toggled/triggered; they are not 'first-time only' by default.
- Achievements: Unlock thresholds grant additional XP automatically across categories (known, favorites, reviews, adds, edits, deletes, streak). If you jump past multiple thresholds, you receive all applicable rewards.
- Leveling:
  - Level step sizes are designed to total exactly 1,000,000 XP at Level 100 (configurable via env):
    - Level 1-4: +100 XP per level (FACTDARI_LEVEL_BAND1_STEP)
    - Level 5-9: +500 XP per level (FACTDARI_LEVEL_BAND2_STEP)
    - Level 10-14: +1000 XP per level (FACTDARI_LEVEL_BAND3_STEP)
    - Level 15-19: +5000 XP per level (FACTDARI_LEVEL_BAND4_STEP)
    - Level 20-98: constant step automatically fitted so that the total is exactly `FACTDARI_LEVEL_TOTAL_XP_L100`
    - Level 99->100: final step equals the exact remainder to hit the target total
  - Level 100 is gated - your stored Level stays at 99 until all achievements are unlocked, even if you meet the XP target.

All values are configurable via environment variables listed in "XP Rewards" above.
## Making This Repo Public

Before making the repository public:

- Hide local environment folders:
  - A `.gitignore` has been added to exclude `.venv/`, `__pycache__/`, editor folders, etc. If `.venv/` was already committed, untrack it with:
    - `git rm -r --cached .venv`
    - `git commit -m "chore: stop tracking .venv"`
- Database host defaults:
  - Default DB server changed to `localhost\SQLEXPRESS`. Set environment variables to point to your own SQL Server if different.
- Email privacy:
  - Your past commits may include your email in Git metadata. Consider enabling GitHub email privacy and using your noreply address for future commits.
- Assets and licenses:
  - Ensure all images in `Resources/` are yours or properly licensed.
- Debug mode:
  - `analytics_factdari.py` runs the Flask app in debug for local use. Do not expose this publicly.

## Requirements

- Python 3.7+
- SQL Server (or SQL Server Express)
- Windows OS (for desktop widget functionality)
- Required Python packages (see requirements_factdari.txt)

## Testing

The project includes a comprehensive test suite using pytest.

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-cov pytest-mock

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_config.py

# Run specific test class
pytest tests/test_gamification.py::TestLevelCalculation

# Run with coverage report
pytest --cov=. --cov-report=html

# Run only fast tests (exclude slow/integration tests)
pytest -m "not slow and not integration"
```

### Test Structure

```
tests/
├── __init__.py              # Test package init
├── conftest.py              # Shared fixtures and configuration
├── test_config.py           # Tests for config.py
├── test_gamification.py     # Tests for gamification.py
├── test_analytics.py        # Tests for analytics_factdari.py
├── test_analytics_page_api.py     # The JSON shapes the analytics page reads
├── test_analytics_integration.py  # Analytics endpoints against the real DB (integration)
├── test_web_page.py         # Static guards for templates/ and static/ (no innerHTML, en-GB, no CDN)
├── test_js_suite.py         # Runs tests/js/*.test.mjs with node --test
├── test_build_tokens.py     # tokens.json and its generated files stay in step
├── test_design_tokens.py    # Colour contrast for the widget and the page
├── test_factdari.py         # Tests for factdari.py helpers
├── test_integration_db.py   # DB-backed tests (marked @pytest.mark.integration)
├── test_ui_smoke.py         # tkinter smoke tests (marked @pytest.mark.ui)
└── js/                      # node --test suites for the page's pure JS logic
```

### Test Categories

- **Unit Tests**: Test individual functions and methods in isolation
- **Integration Tests**: Test database interactions (marked with `@pytest.mark.integration`)
- **UI Tests**: Test tkinter UI components (marked with `@pytest.mark.ui`)

## License

[MIT License](LICENSE)

---

*FactDari - Your daily companion for fact-based learning*
