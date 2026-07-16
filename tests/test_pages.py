"""Page-level regression tests.

Streamlit exposes every file in pages/ as a sidebar nav link, so a user can
open a downstream page before completing the selection flow. These pages must
guard their prerequisites instead of raising a KeyError.
"""
import os

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture(autouse=True)
def _local(monkeypatch):
    monkeypatch.setenv("ST_LOCAL_TESTING", "1")


@pytest.mark.parametrize("page", [
    "pages/02_Discussion_Selector.py",
    "pages/03_Discussion_Posts.py",
    "pages/04_Discussion_Comment_Generator.py",
])
def test_cold_boot_shows_guard_not_error(page):
    at = AppTest.from_file(page, default_timeout=30).run()
    assert at.exception == [] or not at.exception, f"{page} raised: {at.exception}"
    # A guard message should be visible.
    warnings = [w.value for w in at.warning]
    assert any("Course Selector" in (w or "") for w in warnings), \
        f"{page} did not show a guard message; warnings={warnings}"


def test_course_selector_proceed_seeds_session():
    at = AppTest.from_file("pages/01_Course_Selector.py", default_timeout=30).run()
    assert not at.exception
    proceed = [b for b in at.button if "Proceed in test mode" in b.label]
    assert proceed, f"no Proceed button; buttons={[b.label for b in at.button]}"
    proceed[0].click().run()
    # switch_page is invoked after seeding; the session must be fully populated.
    ss = at.session_state
    for key in ("selected_course_df", "selected_discussions_df", "posts_df",
                "to_reply", "role", "course_text", "api_key", "institution"):
        assert key in ss, f"Proceed did not seed {key}"
    assert ss["to_reply"] == [102, 103, 104]
    assert ss["discussion_generator"] is False


def test_test_mode_generator_pick_generate_post(monkeypatch):
    from src import canvas, llm
    monkeypatch.setattr("time.sleep", lambda *a, **k: None)  # skip thinking delay
    monkeypatch.setattr(
        llm, "generate_reply",
        lambda *a, **k: "Here is a helpful intro.\n" + ("y" * 130) + "\nWhat next?")

    seed = canvas.build_test_session("waldenu")
    at = AppTest.from_file(
        "pages/04_Discussion_Comment_Generator.py", default_timeout=60)
    for k, v in seed.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception

    # Step 1: the student picker is shown.
    assert any("Select a student" in (s.value or "") for s in at.subheader)
    assert at.radio, "no student radio shown"

    # Pick the first student and generate.
    at.radio[0].set_value(at.radio[0].options[0])
    gen = [b for b in at.button if b.label == "Generate response"]
    assert gen, f"no Generate button; {[b.label for b in at.button]}"
    gen[0].click().run()
    assert not at.exception

    # Step 2/3: a response is generated and an expander for the full post exists.
    assert at.session_state["tm_generated"]
    assert any("full discussion post" in (e.label or "") for e in at.expander)

    # Post it -> preview stored and the student leaves the queue.
    before = list(at.session_state["to_reply"])
    post = [b for b in at.button if b.label == "✅ Post"]
    assert post, f"no Post button; {[b.label for b in at.button]}"
    post[0].click().run()
    assert not at.exception
    assert "last_preview" in at.session_state
    assert len(at.session_state["to_reply"]) == len(before) - 1


def test_editor_post_shows_clean_heading():
    at = AppTest.from_file("pages/05_Editor.py", default_timeout=30)
    at.session_state["num"] = 0
    at.session_state["new_post"] = [102, "<p>draft reply</p><p><br></p><p>Dr Cosley</p>"]
    at.run()
    assert not at.exception
    post = [b for b in at.button if b.label == "Post"]
    assert post, f"no Post submit; {[b.label for b in at.button]}"
    post[0].click().run()
    assert not at.exception
    # Clean Canvas-style heading is shown and the edit is captured.
    assert any("Example of posted response for Canvas" in (m.value or "")
               for m in at.markdown)
    assert at.session_state["tm_generated"] == at.session_state["new_post"][1]

    # The preview HTML must render (not print as a code block): the styled div
    # must be present AND no line may be indented >=4 spaces (Streamlit would
    # treat that as an indented code block and show raw HTML).
    preview = [m.value for m in at.markdown if m.value and "border-radius" in m.value]
    assert preview, "preview box not rendered"
    assert not any(line.startswith("    ") for line in preview[0].split("\n")), \
        "preview HTML is indented -> Streamlit renders it as a code block"


def test_page02_happy_path_with_prereqs():
    at = AppTest.from_file("pages/02_Discussion_Selector.py", default_timeout=30)
    at.session_state["selected_course_df"] = pd.DataFrame(
        [{"name": "PSY-101", "start_at": "2026-05-04", "id": 5001}])
    at.session_state["institution"] = "waldenu"
    at.session_state["api_key"] = "LOCAL_TESTING"
    at.run()
    assert not at.exception
    ddf = at.session_state["discussions_df"]
    assert list(ddf["title"]) == [
        "Week 3: Operant vs. Classical Conditioning",
        "Week 4: Memory and Forgetting",
    ]
