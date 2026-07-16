import pandas as pd
import pytest

from src import canvas, config


# --------------------------------------------------------------------------- #
# Local-testing toggle
# --------------------------------------------------------------------------- #
def test_env_toggle_enables_local(monkeypatch):
    monkeypatch.setenv("ST_LOCAL_TESTING", "true")
    assert canvas.local_testing_enabled() is True


def test_local_when_no_canvas_secret(monkeypatch):
    monkeypatch.delenv("ST_LOCAL_TESTING", raising=False)
    monkeypatch.setattr(config, "_secrets", lambda: {})
    assert canvas.local_testing_enabled() is True


def test_not_local_when_secret_present(monkeypatch):
    monkeypatch.delenv("ST_LOCAL_TESTING", raising=False)
    monkeypatch.setattr(config, "_secrets", lambda: {"canvas": {"uagc": "tok"}})
    assert canvas.local_testing_enabled() is False


def test_per_institution_toggle(monkeypatch):
    monkeypatch.delenv("ST_LOCAL_TESTING", raising=False)
    monkeypatch.setattr(config, "_secrets", lambda: {"canvas": {"uagc": "tok"}})
    assert canvas.local_testing_enabled("waldenu") is True
    assert canvas.local_testing_enabled("uagc") is False


# --------------------------------------------------------------------------- #
# URL builders
# --------------------------------------------------------------------------- #
def test_url_builders():
    assert canvas.courses_url("uagc").startswith(
        "https://uagc.instructure.com:443/api/v1/courses"
    )
    assert "discussion_topics/77/entries/12/replies" in \
        canvas.replies_url("uagc", 5, 77, 12)
    assert canvas.entries_url("uagc", 5, 77).endswith(
        "discussion_topics/77/entries?per_page=100"
    )


# --------------------------------------------------------------------------- #
# Mock routing (offline mode serves the same fixtures the tests read)
# --------------------------------------------------------------------------- #
@pytest.fixture(autouse=True)
def _force_local(monkeypatch):
    monkeypatch.setenv("ST_LOCAL_TESTING", "1")


def test_mock_routing_courses():
    data = canvas.canvas_get(canvas.courses_url("uagc"), {})
    assert isinstance(data, list) and data[0]["course_code"] == "PSY-101"


def test_mock_routing_entries_vs_replies():
    entries = canvas.canvas_get_paginated(canvas.entries_url("uagc", 5, 77), {})
    replies = canvas.canvas_get_paginated(canvas.replies_url("uagc", 5, 77, 101), {})
    # entries and replies must resolve to different fixtures
    assert {e["id"] for e in entries} == {101, 102, 103, 104}
    assert all("parent_id" in r for r in replies)
    assert entries != replies


def test_mock_routing_self_is_dict():
    me = canvas.canvas_get(canvas.self_url(), {})
    assert isinstance(me, dict) and me["name"] == "Dr Cosley"


def test_post_reply_simulated_in_local_mode():
    created = canvas.post_reply("<p>hi</p>", {}, "uagc", 5, 77, 101)
    assert isinstance(created, dict)
    assert created["parent_id"] == 101
    assert created["message"] == "<p>hi</p>"


def test_build_test_session_seeds_full_downstream():
    s = canvas.build_test_session("waldenu")
    # Identity + config
    assert s["self_name"] == "Dr Cosley"
    assert s["institution"] == "waldenu"
    assert s["api_key"] == "LOCAL_TESTING"
    assert s["role"] == "Psychology"
    assert s["course_text"]  # defaulted from config
    # First course + first discussion selected
    assert len(s["selected_course_df"]) == 1
    assert len(s["selected_discussions_df"]) == 1
    # Posts loaded and reply-status computed (Dr Cosley replied to 101)
    assert list(s["posts_df"]["id"]) == [101, 102, 103, 104]
    assert s["to_reply"] == [102, 103, 104]
    assert s["num_replied_to"] == "1"
    # Flags land the user in the generator branch
    assert s["course_selector"] is True
    assert s["discussion_generator"] is False


def test_build_test_session_role_override():
    s = canvas.build_test_session("uagc", role="Statistics", course_text="<p>X (2020).</p>")
    assert s["role"] == "Statistics"
    assert s["course_text"] == "<p>X (2020).</p>"
    assert s["institution"] == "uagc"


def test_instructor_filter_flow():
    # Mirrors page 03's replied-vs-unreplied computation against the fixtures.
    entries = canvas.canvas_get_paginated(canvas.entries_url("uagc", 5, 77), {})
    replies = canvas.canvas_get_paginated(canvas.replies_url("uagc", 5, 77, 101), {})
    all_replies = pd.DataFrame(replies)
    instructor_replies = all_replies[all_replies["user_name"].str.contains("Dr Cosley")]
    replied = set(instructor_replies["parent_id"].unique())
    old_ids = [e["id"] for e in entries]
    new_ids = [x for x in old_ids if x not in replied]
    assert 101 in replied
    assert new_ids == [102, 103, 104]
