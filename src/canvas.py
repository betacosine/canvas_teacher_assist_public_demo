"""Canvas LMS REST client.

All Canvas HTTP access goes through this module. It also implements an offline
**local-testing** layer: when ``ST_LOCAL_TESTING`` is truthy, or when no Canvas
secret is configured, network calls are intercepted and served from realistic
mock fixtures in ``src/mocks/*.json`` that mirror the native Canvas REST API.
This lets a user exercise the full select -> generate -> edit -> submit flow
with no API key.
"""
from __future__ import annotations

import json
import os

import pandas as pd
import requests

from src import config

# --------------------------------------------------------------------------- #
# Local-testing toggle
# --------------------------------------------------------------------------- #
_TRUTHY = {"1", "true", "yes", "on"}


def local_testing_enabled(institution_code: str | None = None) -> bool:
    """Return True when Canvas calls should be served from mocks.

    Active when ``ST_LOCAL_TESTING`` is truthy, or when the relevant Canvas
    secret is missing. Pass ``institution_code`` to check that institution's
    token specifically; otherwise any configured Canvas token disables mocks.
    """
    if os.environ.get("ST_LOCAL_TESTING", "").strip().lower() in _TRUTHY:
        return True
    if institution_code is not None:
        return config.canvas_token(institution_code) is None
    return not _has_any_canvas_secret()


def _has_any_canvas_secret() -> bool:
    return any(config.canvas_token(code) for code in config.INSTITUTIONS.values())


# --------------------------------------------------------------------------- #
# Mock loading + URL routing
# --------------------------------------------------------------------------- #
def load_mock(name: str):
    """Load a mock fixture (``src/mocks/<name>.json``)."""
    with open(config.MOCKS_DIR / f"{name}.json", "r", encoding="utf-8") as f:
        return json.load(f)


def _mock_for_url(url: str):
    """Return the fixture matching a Canvas endpoint. Order matters: the more
    specific paths (which also contain ``/courses/``) are checked first."""
    u = url.lower()
    if "/users/self" in u:
        return load_mock("users_self")
    if "/replies" in u:
        return load_mock("replies")
    if "/entries" in u:
        return load_mock("entries")
    if "/discussion_topics" in u:
        return load_mock("discussion_topics")
    if "/courses" in u:
        return load_mock("courses")
    return []


def mock_created_entry(content: str, entry_id: int) -> dict:
    """Simulated Canvas 201 response for a newly created reply entry."""
    return {
        "id": 900000 + int(entry_id),
        "parent_id": int(entry_id),
        "user_id": 1,
        "user_name": "You (local testing)",
        "created_at": "2026-07-16T12:00:00Z",
        "updated_at": "2026-07-16T12:00:00Z",
        "message": content,
    }


# --------------------------------------------------------------------------- #
# Headers + URL builders
# --------------------------------------------------------------------------- #
def canvas_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _base(institution: str) -> str:
    return f"https://{institution}.instructure.com:443/api/v1"


def self_url() -> str:
    return "https://canvas.instructure.com:443/api/v1/users/self"


def courses_url(institution: str) -> str:
    return f"{_base(institution)}/courses?enrollment_type=teacher&per_page=100"


def discussions_url(institution: str, course_id) -> str:
    return f"{_base(institution)}/courses/{course_id}/discussion_topics?per_page=50"


def entries_url(institution: str, course_id, topic_id) -> str:
    return (
        f"{_base(institution)}/courses/{course_id}/discussion_topics/"
        f"{topic_id}/entries?per_page=100"
    )


def replies_url(institution: str, course_id, topic_id, entry_id) -> str:
    return (
        f"{_base(institution)}/courses/{course_id}/discussion_topics/"
        f"{topic_id}/entries/{entry_id}/replies"
    )


# --------------------------------------------------------------------------- #
# HTTP client (mock-aware)
# --------------------------------------------------------------------------- #
def canvas_get(url: str, headers: dict) -> list | dict:
    """GET a single Canvas resource (mock-served in local-testing mode)."""
    if local_testing_enabled():
        return _mock_for_url(url)
    r = requests.get(url, headers=headers)
    r.raise_for_status()
    return r.json()


def canvas_get_paginated(url: str, headers: dict) -> list:
    """Follow Canvas ``Link`` headers to collect every page.

    In local-testing mode the matching fixture list is returned directly.
    """
    if local_testing_enabled():
        data = _mock_for_url(url)
        return data if isinstance(data, list) else data
    out: list = []
    next_url = url
    while next_url:
        r = requests.get(next_url, headers=headers)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, list):
            out.extend(data)
        else:
            return data
        next_url = None
        link = r.headers.get("Link", "")
        for part in link.split(","):
            if 'rel="next"' in part:
                next_url = part[part.find("<") + 1 : part.find(">")]
                break
    return out


# Backwards-compatible alias for the old helper name used across the pages.
def course_meta(url: str, headers: dict) -> list | dict:
    return canvas_get(url, headers)


def post_reply(content: str, headers: dict, institution: str,
               course_id, topic_id, entry_id):
    """Post ``content`` as a reply nested under ``entry_id``.

    In local-testing mode this skips the network and returns a Canvas-shaped
    201 created-entry dict; otherwise it returns the ``requests.Response``.
    """
    if local_testing_enabled():
        return mock_created_entry(content, entry_id)
    url = replies_url(institution, course_id, topic_id, entry_id)
    return requests.post(url, data={"message": content}, headers=headers)


def build_test_session(institution: str, role: str = "Psychology",
                       course_text: str | None = None) -> dict:
    """Assemble a complete downstream session from mock data (test mode only).

    Mirrors the normal Course -> Discussion -> Posts flow using the first mock
    course and first mock discussion, loads posts and replies, and computes
    which entries still need a reply. The returned dict is meant to be merged
    into ``st.session_state`` so the user lands ready in the Comment Generator.
    """
    headers = canvas_headers("LOCAL_TESTING")
    if course_text is None:
        course_text = config.COURSE_TEXT.get(institution, "")

    selfjson = canvas_get(self_url(), headers)

    courses_df = pd.DataFrame(canvas_get(courses_url(institution), headers))
    courses_df["start_date"] = pd.to_datetime(courses_df["created_at"])
    courses_df = courses_df.sort_values(by="start_date", ascending=False).head(5)
    selected_course_df = courses_df.head(1)
    course_id = selected_course_df["id"].iloc[0]

    discussions_df = pd.DataFrame(
        canvas_get(discussions_url(institution, course_id), headers))
    selected_discussions_df = discussions_df.head(1)
    topic_id = selected_discussions_df["id"].iloc[0]

    posts_df = pd.DataFrame(
        canvas_get_paginated(entries_url(institution, course_id, topic_id), headers))

    old_entry_ids = list(posts_df["id"].unique())
    replies = []
    for entry_id in old_entry_ids[:5]:
        replies.append(pd.DataFrame(
            canvas_get_paginated(
                replies_url(institution, course_id, topic_id, entry_id), headers)))
    all_replies = pd.concat(replies) if replies else pd.DataFrame()

    instructor = selfjson["name"]
    if len(all_replies) > 0 and "user_name" in all_replies:
        instructor_replies = all_replies[all_replies["user_name"].str.contains(instructor)]
        replied_entry_ids = list(instructor_replies["parent_id"].unique())
        new_entry_ids = [x for x in old_entry_ids if x not in replied_entry_ids]
    else:
        replied_entry_ids = []
        new_entry_ids = old_entry_ids

    return {
        "self_name": selfjson["name"],
        "institution": institution,
        "api_key": "LOCAL_TESTING",
        "role": role,
        "course_text": course_text,
        "courses_df": courses_df,
        "selected_course_df": selected_course_df,
        "discussions_df": discussions_df,
        "selected_discussions_df": selected_discussions_df,
        "posts_df": posts_df,
        "to_reply": new_entry_ids,
        "num_replied_to": str(len(replied_entry_ids)),
        # Page-state flags so downstream pages render in the correct branch.
        "course_selector": True,
        "discussion_selector": True,
        "discussion_posts": True,
        "discussion_generator": False,
    }
