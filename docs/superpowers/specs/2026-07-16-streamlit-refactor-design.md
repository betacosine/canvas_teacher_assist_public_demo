# Design: Professional Multi-Page Streamlit Refactor

**Date:** 2026-07-16
**Status:** Approved (pending written-spec review)

## Goal

Refactor the Canvas Assist app into a professional multi-page Streamlit
project: separate all business logic into `src/**.py` modules, keep `pages/`
as thin UI, manage every local path cross-platform with `pathlib`, and migrate
secrets to the Streamlit-native `.streamlit/secrets.toml`. Modernize the LLM
backend from the deprecated `openai.ChatCompletion` (gpt-3.5-turbo) to the
Anthropic SDK on a low-cost model.

## Decisions (locked with user)

| Topic | Decision |
|-------|----------|
| Secrets file | Standard `.streamlit/secrets.toml` (+ `config.toml`), accessed via `st.secrets`; committed `secrets.toml.example` template |
| LLM backend | Migrate OpenAI → Anthropic SDK, model `claude-haiku-4-5-20251001` (overridable via secrets/config) |
| `src/` granularity | Four modules: `config.py`, `canvas.py`, `llm.py`, `ui.py` |
| Page scope | All: `home.py`, `main.py`, `pages/01`–`05` |
| Auth / editor stack | Refactor paths only; keep auth + editor logic; move cookie key into secrets |
| Tests | Add `tests/` with pytest unit tests for pure functions in `src/` |
| Local testing mode | Env toggle `ST_LOCAL_TESTING` **or** missing Canvas secrets → intercept Canvas calls, return mock JSON |
| Mock storage | JSON fixture files (`src/mocks/*.json`), reused by the pytest suite |
| Mock write path | `post_reply` returns a simulated Canvas 201 created-entry; page renders a Canvas-styled preview of the reply |

## Reference implementation

The Anthropic and Canvas layers are built from user-supplied recent example
code (canonical patterns):
- `call_claude_with_retry(client, **kwargs)` — up to 3 attempts, backoff
  `[10, 30]s` on 429/529 and connection errors.
- `canvas_get(url, headers)` — GET + `raise_for_status()` + `.json()`.
- `canvas_get_paginated(url, headers)` — follows Canvas `Link` headers.
- `post_reply(content, headers, institution, course_id, topic_id, entry_id)`
  — POST a reply nested under an entry.

## Target structure

```
canvas_assist_app/
├── .streamlit/
│   ├── config.toml            # theme / server settings (committed)
│   ├── secrets.toml           # REAL secrets — gitignored
│   └── secrets.toml.example   # committed template, placeholder values
├── src/
│   ├── __init__.py
│   ├── config.py              # pathlib paths, reference data, st.secrets access
│   ├── canvas.py              # Canvas API client + local-testing mock toggle
│   ├── llm.py                 # Anthropic generation + voice rules
│   ├── ui.py                  # shared Streamlit widgets + Canvas preview render
│   └── mocks/                 # realistic Canvas REST fixtures (JSON)
│       ├── courses.json
│       ├── discussion_topics.json
│       ├── entries.json       # discussion entries w/ recent_replies
│       └── replies.json
├── pages/
│   ├── 01_Course_Selector.py
│   ├── 02_Discussion_Selector.py
│   ├── 03_Discussion_Posts.py
│   ├── 04_Discussion_Comment_Generator.py
│   └── 05_Editor.py
├── tests/
│   ├── test_canvas.py
│   ├── test_llm.py
│   └── test_config.py
├── users/user_auth.yml        # gitignored (cookie key + hashed pwds)
├── images/ta_ai.png
├── home.py
├── main.py
├── pyproject.toml
└── README.md
```

`config/` (`config.json` + `secret.py`) is retired.

## `src/` module interfaces

### `src/config.py`
Single source of truth for paths and secrets.
- `PROJECT_ROOT = Path(__file__).resolve().parent.parent`; derived
  `IMAGES_DIR`, `USERS_DIR`, `AUTH_FILE`, `BG_IMAGE`.
- Reference-data constants (not secrets): `INSTITUTIONS` (display-name → code
  map, from `inst_url_home`), `COURSE_TEXT` (citation HTML list).
- Secret accessors over `st.secrets`: `anthropic_key()`,
  `canvas_token(institution_code)`, `model()` (default
  `claude-haiku-4-5-20251001`), `cookie_key()`.

### `src/canvas.py`
- `canvas_headers(token) -> dict` → `{"Authorization": f"Bearer {token}"}`
- `canvas_get(url, headers)` / `canvas_get_paginated(url, headers)`
- URL builders: `courses_url(...)`, `discussions_url(...)`, `posts_url(...)`
- `post_reply(content, headers, institution, course_id, topic_id, entry_id)`
- `course_meta(url, headers)` — the single de-duplicated copy (was in 01/02/03)
- **Local-testing layer** (see dedicated section): `local_testing_enabled()`,
  `load_mock(name)`, and interception inside every network function.

### `src/llm.py`
All Anthropic generation and voice rules live here.
- `get_client() -> anthropic.Anthropic`
- `call_claude_with_retry(client, **kwargs)` (user example)
- `generate_reply(student_name, student_response, system_prompt) -> str`
- Voice rules as named constants: `SYSTEM_PROMPT` (persona/role) and the
  task-instruction template — no longer hardcoded mid-function.
- Output/content shaping: `get_formatted_response(s)` (BeautifulSoup input
  extraction) and `response_html(s, course_text)` (course-reference voice
  post-processing).

### `src/ui.py`
- `dataframe_with_selections(df)` — single de-duplicated copy (was in 01/02/03)
- `add_bg_from_local(image_file)` / `set_background()`
- `render_canvas_preview(entry, parent=None)` — renders a reply styled as it
  would appear nested in a Canvas discussion thread (author, timestamp, message
  HTML, indentation). Used by page 04 and `05_Editor.py` to preview what would
  be submitted, especially in local-testing mode.

## Local testing / offline mock mode

Goal: let a user exercise the full select → generate → edit → submit flow with
no Canvas API key.

**Activation** (in `src/canvas.py`): local mode is on when either
- env var `ST_LOCAL_TESTING` is truthy (`"1"`, `"true"`, `"True"`, `"yes"`), or
- the required Canvas secret for the active institution is missing.

`local_testing_enabled()` centralizes this check.

**Read interception:** `canvas_get` and `canvas_get_paginated` inspect the
requested URL, and in local mode return the matching fixture from
`src/mocks/*.json` instead of calling `requests`. Fixtures mirror the **native
Canvas LMS REST API** payload shapes exactly:
- `courses.json` — `[{id, name, course_code, start_at, enrollment_term_id, ...}]`
- `discussion_topics.json` — `[{id, title, message, posted_at, ...}]`
- `entries.json` — discussion entries: `[{id, user_id, user_name, message,
  created_at, updated_at, parent_id, recent_replies, has_more_replies, ...}]`
- `replies.json` — `[{id, user_id, user_name, message, created_at, parent_id,
  ...}]`

Field names must match both the native Canvas API and what the pages currently
read, so downstream DataFrame code is unchanged.

**Write interception:** in local mode `post_reply` skips the network and
returns a realistic Canvas **201 created-entry** dict (echoing the submitted
message, a synthetic `id`, `created_at`, and `parent_id`). The calling page then
calls `render_canvas_preview(...)` to show the reply as it would appear in the
Canvas thread.

**Fixtures are the single source of truth** — the pytest suite loads the same
`src/mocks/*.json` files, so tests and offline mode never drift.

## Secrets migration

`.streamlit/secrets.toml` (gitignored), keyed by institution code:
```toml
anthropic_key = "sk-ant-..."
model = "claude-haiku-4-5-20251001"

[canvas]
uagc = "7549~..."
waldenu = "21453~..."

[auth]
cookie_key = "..."   # relocated from users/user_auth.yml
```
A committed `secrets.toml.example` documents the shape with placeholders. The
OpenAI key is dropped. The Canvas `api_key`/`institution` parallel lists become
an explicit `[canvas]` code→token table.

## Cross-platform paths

Every hardcoded relative path — `./config/`, `./images/ta_ai.png`,
`./users/user_auth.yml` — becomes a `pathlib.Path` derived from `PROJECT_ROOT`
in `src/config.py`. No string concatenation, no `./` assumptions.

## Pages

`pages/*.py` and `home.py` keep only Streamlit UI and `st.session_state`
flow, importing logic from `src`. Session-state keys, page order, and
user-facing behavior remain **identical**. The only behavior changes:
1. LLM backend OpenAI → Anthropic Haiku.
2. Canvas discussion-post retrieval uses robust `Link`-header pagination
   instead of the manual `while` / `time.sleep` loop in page 03.

Auth flow (`streamlit_authenticator`) and `05_Editor.py` keep their logic;
only their paths and the cookie key move.

When local-testing mode is active, pages transparently receive mock data (no
code branches in the pages themselves — interception happens in `src/canvas.py`)
and page 04 / the editor call `render_canvas_preview(...)` after a simulated
submit.

## Dependencies (`pyproject.toml`)

Populate the empty `dependencies = []` with actually-imported packages:
`streamlit`, `requests`, `pandas`, `anthropic`, `beautifulsoup4`, `pyyaml`,
`streamlit-authenticator`, `streamlit-extras`, `streamlit-quill`,
`streamlit-js-eval`. Add `pytest` as a dev dependency.

## Security

`config/config.json` currently holds plaintext OpenAI, Anthropic, and Canvas
credentials. Nothing has been pushed to a remote, so no key rotation is
required. To keep it that way, `.gitignore` will be extended with
`.streamlit/secrets.toml`, `config/`, and `users/user_auth.yml` before any
commit, and `config/config.json` will be deleted once its values are migrated
into `secrets.toml`.

## Testing / verification

- `tests/` with pytest for pure functions: URL builders, `canvas_get_paginated`
  `Link` parsing (mocked `requests`), institution mapping, `response_html`
  formatting, config path resolution, and the local-testing toggle.
- Tests load the same `src/mocks/*.json` fixtures used by offline mode, so the
  two never diverge.
- With `ST_LOCAL_TESTING=True`, the full select → generate → edit → submit flow
  is exercisable offline; `render_canvas_preview` confirms output visually.
- Anthropic live calls remain manual (require a real key).
- Smoke check: `streamlit run home.py` boots without import/path errors.

## Implementation notes (deviations discovered during build)

- **`switch_page`**: the current `streamlit-extras` dropped
  `switch_page_button`, so page navigation (broken with modern deps) was
  migrated to native `st.switch_page("pages/..py")`. `streamlit-extras` was
  removed from dependencies.
- **`streamlit-authenticator`**: 0.4.x removed the `pre_authorized` argument and
  changed the login/register API. To honor "keep auth logic unchanged," the
  dependency is pinned to `==0.2.3`, matching the original code's API.
- **`05_Editor.py`**: fixed a latent bug — `st.quill(...)` → `st_quill(...)`.

## Out of scope

- Rewriting the auth mechanism or the Quill editor behavior.
- Any UI redesign or new features.
- Unrelated refactoring beyond what serves this restructure.
