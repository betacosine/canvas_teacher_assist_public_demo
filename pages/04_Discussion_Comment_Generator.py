# -*- coding: utf-8 -*-
"""Discussion Comment Generator — generates, previews, and posts replies."""
import time

import pandas as pd
import streamlit as st

from src import canvas, llm, ui

st.set_page_config(page_title="Discussion Comment Generator", page_icon="📈", layout="wide")

# Simulated "thinking" steps shown in test mode (label, seconds). Tests
# monkeypatch time.sleep so these don't slow the suite.
THINKING_STEPS = [
    ("Reading the student's post…", 1.0),
    ("Drafting a thoughtful response…", 1.3),
    ("Adding a citation and formatting…", 0.7),
]

if "num" not in st.session_state:
    st.session_state.num = 0
if "data" not in st.session_state:
    st.session_state.data = []


def main():
    st.write(
        """
        # Discussion Comment Generator
        This page works by generating replies to discussion posts.
        You will be asked to post or delete comments before they post to your course.
        """
    )

    ui.require_prerequisites([
        "selected_course_df", "institution", "selected_discussions_df",
        "to_reply", "posts_df", "num_replied_to", "role", "course_text", "api_key",
    ])

    # Test mode uses a focused single-student picker; real mode keeps the
    # original review-every-post loop below.
    if canvas.local_testing_enabled():
        _test_mode_generator()
        return

    if "discussion_generator" not in st.session_state:
        st.session_state["discussion_generator"] = False

    if st.session_state["discussion_generator"] is False:
        courses_df = st.session_state["selected_course_df"]
        course_name = courses_df["name"].iloc[0]
        course_start = courses_df["start_at"].iloc[0]
        institution = st.session_state["institution"]
        course_id = courses_df["id"].iloc[0]

        discussions_df = st.session_state["selected_discussions_df"]
        discussion_name = discussions_df["title"]
        topic_id = discussions_df["id"].iloc[0]
        st.write(f"# Course Name Selected: {course_name}")
        st.write(f"Course Start Date: {course_start}")
        st.write("Your Selected Course ID: " + str(course_id))
        st.write("Your Selected Discussion is: ")
        st.write(discussion_name)

        new_entry_ids = st.session_state["to_reply"]
        posts_df = st.session_state["posts_df"]
        replied_to_num = st.session_state["num_replied_to"]

        st.write("There are currently # " + str(len(posts_df)) + " student posts to this discussion.")
        st.write("You have replied to # " + replied_to_num + " student posts to date.")
        st.write("There are # " + str(len(new_entry_ids)) + " student posts that DO NOT have replies.")
        st.write("Begin editing below, when done click the Post button. When done posting, click the End button")

        headers = canvas.canvas_headers(st.session_state["api_key"])

        post_interest = posts_df[posts_df["id"].isin(new_entry_ids)].copy()
        post_interest["clean_response"] = post_interest["message"].apply(llm.get_formatted_response)
        entry_ids = list(zip(
            post_interest["id"].unique(),
            post_interest["user_name"],
            post_interest["message"],
            post_interest["clean_response"],
        ))

        placeholder = st.empty()
        placeholder2 = st.empty()

        while True:
            num = st.session_state.num

            if placeholder2.button("End", key=num):
                placeholder2.empty()
                st.session_state["discussion_generator"] = True
                df = pd.DataFrame(st.session_state.data)
                st.dataframe(df)
                break
            else:
                with placeholder.form(key=str(num)):
                    if "discussion_posted" not in st.session_state:
                        st.session_state["discussion_posted"] = False
                    if st.session_state["discussion_posted"] is False:
                        st.session_state["discussion_posted"] = True
                        try:
                            eids = entry_ids[num]
                        except IndexError:
                            st.error("You have reviewed all posts for this discussion.")
                            st.stop()
                        student_name = eids[1].split(" ")[0]
                        reply = eids[3]

                        with st.spinner("Generating auto reply to discussion post..."):
                            generated = llm.generate_reply(student_name, reply, st.session_state["role"])
                            generated = llm.response_html(generated, st.session_state["course_text"])

                        st.title(f"Student: {student_name}'s Discussion Post")
                        st.write(reply)
                        st.title("Generated Response to Student's Post:")
                        st.markdown(generated, unsafe_allow_html=True)
                        st.session_state["new_post"] = [eids[0], generated]

                    if st.form_submit_button("Post") and st.session_state["discussion_posted"] is True:
                        st.session_state["discussion_posted"] = False
                        content = st.session_state["new_post"][1]
                        entry_id = st.session_state["new_post"][0]

                        result = canvas.post_reply(
                            content, headers, institution, course_id, topic_id, entry_id
                        )
                        _remember_preview(result, entry_id, content, posts_df)

                        st.session_state.data.append({
                            "posted": "Yes", "id": num,
                            "entry_id": entry_id, "new_post": content,
                        })
                        st.session_state.num += 1
                        placeholder.empty()
                        placeholder2.empty()

                    elif st.form_submit_button("Edit"):
                        st.session_state["discussion_posted"] = False
                        st.switch_page("pages/05_Editor.py")

                    elif st.form_submit_button("Delete") and st.session_state["discussion_posted"] is True:
                        st.session_state["discussion_posted"] = False
                        content = st.session_state["new_post"][1]
                        entry_id = st.session_state["new_post"][0]

                        st.session_state.data.append({
                            "posted": "No", "id": num,
                            "entry_id": entry_id, "new_post": content,
                        })
                        st.session_state.num += 1
                        placeholder.empty()
                        placeholder2.empty()
                    else:
                        st.stop()

    if st.session_state["discussion_generator"] is True:
        st.write("You have clicked the End button for your session today.")


# --------------------------------------------------------------------------- #
# Test-mode generator: pick one student -> think -> generate -> post/edit
# --------------------------------------------------------------------------- #
def _student_options(posts_df, entry_ids):
    """Map a display label -> entry id for each student awaiting a reply."""
    rows = posts_df[posts_df["id"].isin(entry_ids)]
    options = {}
    for _, r in rows.iterrows():
        snippet = llm.get_formatted_response(r["message"])[:70].strip()
        options[f'{r["user_name"]} — {snippet}…'] = r["id"]
    return options


def _clear_selection():
    st.session_state["tm_entry"] = None
    st.session_state["tm_generated"] = None


def _test_mode_generator():
    institution = st.session_state["institution"]
    courses_df = st.session_state["selected_course_df"]
    course_name = courses_df["name"].iloc[0]
    course_id = courses_df["id"].iloc[0]
    discussions_df = st.session_state["selected_discussions_df"]
    discussion_name = discussions_df["title"].iloc[0]
    topic_id = discussions_df["id"].iloc[0]
    headers = canvas.canvas_headers(st.session_state["api_key"])
    posts_df = st.session_state["posts_df"]
    entry_ids = st.session_state["to_reply"]
    role = st.session_state["role"]
    course_text = st.session_state["course_text"]

    st.write(f"### Course: {course_name}")
    st.caption(f"Discussion: {discussion_name}")
    st.info("🧪 Local-testing mode — submissions are previewed, not sent to Canvas.")

    # Show the most recent simulated submission, if any.
    if st.session_state.get("last_preview"):
        lp = st.session_state["last_preview"]
        ui.render_canvas_preview(lp["entry"], parent=lp.get("parent"))

    if not entry_ids:
        st.success("🎉 Every student in this discussion now has a reply. Nothing left to generate.")
        return

    selected = st.session_state.get("tm_entry")

    # --- Step 1: pick a student ---
    if selected is None or selected not in entry_ids:
        st.subheader("Select a student to respond to")
        options = _student_options(posts_df, entry_ids)
        label = st.radio("Students awaiting a reply:", list(options.keys()))
        if st.button("Generate response", type="primary"):
            st.session_state["tm_entry"] = options[label]
            st.session_state["tm_generated"] = None
            st.rerun()
        return

    row = posts_df[posts_df["id"] == selected].iloc[0]
    student_name = str(row["user_name"]).split(" ")[0]
    clean = llm.get_formatted_response(row["message"])

    # --- Step 2: generate (with a simulated "thinking" status bar) ---
    if st.session_state.get("tm_generated") is None:
        with st.status(f"Generating a response for {student_name}…", expanded=True) as status:
            for step_label, secs in THINKING_STEPS:
                status.update(label=step_label)
                time.sleep(secs)
            generated = llm.generate_reply(student_name, clean, role)
            generated = llm.response_html(generated, course_text)
            status.update(label="Response ready ✅", state="complete")
        st.session_state["tm_generated"] = generated

    generated = st.session_state["tm_generated"]

    # --- Step 3: review the student's post + the generated reply ---
    with st.expander(f"📄 View {row['user_name']}'s full discussion post"):
        st.markdown(row["message"], unsafe_allow_html=True)

    st.subheader(f"Generated response to {student_name}")
    st.markdown(generated, unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    if c1.button("✅ Post", type="primary"):
        result = canvas.post_reply(generated, headers, institution, course_id, topic_id, selected)
        _remember_preview(result, selected, generated, posts_df)
        st.session_state["data"].append(
            {"posted": "Yes", "entry_id": selected, "new_post": generated})
        st.session_state["to_reply"] = [e for e in entry_ids if e != selected]
        _clear_selection()
        st.rerun()
    if c2.button("✏️ Edit"):
        st.session_state["new_post"] = [selected, generated]
        st.switch_page("pages/05_Editor.py")
    if c3.button("🗑️ Delete"):
        st.session_state["data"].append(
            {"posted": "No", "entry_id": selected, "new_post": generated})
        st.session_state["to_reply"] = [e for e in entry_ids if e != selected]
        _clear_selection()
        st.rerun()
    if c4.button("↩️ Pick another student"):
        _clear_selection()
        st.rerun()


def _remember_preview(result, entry_id, content, posts_df):
    """Store a Canvas-shaped entry for previewing what was (or would be) posted."""
    if isinstance(result, dict):
        entry = result
    else:
        entry = canvas.mock_created_entry(content, entry_id)
    parent = None
    match = posts_df[posts_df["id"] == entry_id]
    if len(match):
        row = match.iloc[0]
        parent = {"user_name": row.get("user_name", "Student"),
                  "message": row.get("message", "")}
    st.session_state["last_preview"] = {"entry": entry, "parent": parent}


if __name__ == "__main__":
    main()
