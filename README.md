# Canvas Assist App (Teacher Assist)

A multi-page [Streamlit](https://streamlit.io/) app that helps instructors
generate replies to Canvas LMS discussion posts. It pulls your courses,
discussion topics, and student posts from the Canvas REST API, drafts a reply
with Anthropic's Claude, lets you edit or preview it, and posts it back to
Canvas.

It also ships with a **local testing mode** so you can try the entire
select → generate → edit → submit flow with realistic mock data and **no API
keys**.

## Requirements

- [uv](https://docs.astral.sh/uv/) (Python package/environment manager)
- Python 3.13 (uv installs it automatically if missing)

## Quick start

```bash
# 1. Clone
git clone <your-repo-url> canvas_assist_app
cd canvas_assist_app

# 2. Install dependencies into a local .venv
uv sync

# 3. Run the app
uv run streamlit run home.py
```

Streamlit opens the app in your browser (usually http://localhost:8501). The
entry point is `home.py`; the additional screens live in `pages/`.

## Local testing mode (no API keys needed)

Local testing intercepts every Canvas API call and serves realistic mock JSON
from `src/mocks/` that mirrors the native Canvas REST API. Submitting a reply is
simulated (nothing is sent to Canvas) and rendered as a Canvas-styled preview so
you can see what *would* post.

It turns on automatically in **either** of these cases:

1. The `ST_LOCAL_TESTING` environment variable is truthy
   (`1`, `true`, `yes`, or `on`), **or**
2. No Canvas token is configured in `.streamlit/secrets.toml`.

Run it explicitly with the environment variable:

```bash
# macOS / Linux
ST_LOCAL_TESTING=1 uv run streamlit run home.py
```

```powershell
# Windows (PowerShell)
$env:ST_LOCAL_TESTING = "1"; uv run streamlit run home.py
```

In local mode the Course Selector shows an info banner, a Canvas API key is
optional, and you'll see mock courses, discussions, and student posts. To return
to live Canvas calls, unset the variable (and configure real secrets, below):

```bash
unset ST_LOCAL_TESTING   # macOS / Linux
```

## Configuring secrets (for live Canvas + Anthropic use)

Secrets are read via Streamlit's native `st.secrets` from
`.streamlit/secrets.toml`. Copy the template and fill in your values:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

```toml
# .streamlit/secrets.toml
anthropic_key = "sk-ant-..."
model = "claude-haiku-4-5-20251001"   # optional override

[canvas]
uagc = "REPLACE_WITH_UAGC_CANVAS_TOKEN"

[auth]
cookie_key = "REPLACE_WITH_A_RANDOM_SECRET"
```

- `anthropic_key` — your [Anthropic API key](https://console.anthropic.com/) for
  reply generation.
- `[canvas]` — Canvas API tokens keyed by institution code. If a token is
  missing, the app falls back to local testing mode.
- `[auth].cookie_key` — signing key for the login cookie.

`.streamlit/secrets.toml` is gitignored and must never be committed.

## Running the tests

```bash
uv run pytest
```

The suite covers the Canvas client, local-testing toggle, URL builders, mock
routing, and the LLM formatting helpers. Tests load the same `src/mocks/*.json`
fixtures that power local testing, so the two never drift.

## Project structure

```
canvas_assist_app/
├── home.py                     # Streamlit entry point (auth + welcome)
├── main.py                     # console launcher: `python main.py`
├── pages/                      # UI screens (thin — logic lives in src/)
│   ├── 01_Course_Selector.py
│   ├── 02_Discussion_Selector.py
│   ├── 03_Discussion_Posts.py
│   ├── 04_Discussion_Comment_Generator.py
│   └── 05_Editor.py
├── src/                        # business logic
│   ├── config.py               # paths (pathlib), reference data, secrets access
│   ├── canvas.py               # Canvas REST client + local-testing mocks
│   ├── llm.py                  # Anthropic generation + voice rules
│   ├── ui.py                   # shared Streamlit widgets + Canvas preview
│   └── mocks/                  # Canvas-shaped JSON fixtures
├── tests/                      # pytest suite
├── .streamlit/
│   ├── config.toml             # app/theme settings (committed)
│   ├── secrets.toml            # real secrets (gitignored)
│   └── secrets.toml.example    # template
└── pyproject.toml
```

## How it works

1. **Course Selector** — lists your five most recent courses.
2. **Discussion Selector** — pick a discussion topic in the chosen course.
3. **Discussion Posts** — fetches student entries and existing replies, and
   flags which posts you haven't answered yet.
4. **Discussion Comment Generator** — drafts a reply with Claude, formats it
   with an in-text reference and signature, and posts it (or previews it in
   local mode).
5. **Editor** — optionally hand-edit a draft before posting.
