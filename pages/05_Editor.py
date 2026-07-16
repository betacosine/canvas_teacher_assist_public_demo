# -*- coding: utf-8 -*-
"""Editor — manually edit a generated reply before returning to the generator."""
import streamlit as st
from streamlit_quill import st_quill

from src import ui

st.set_page_config(page_title="Editor", page_icon="📝", layout="wide")

ui.require_prerequisites(["num", "new_post"])

with st.form(key=str(st.session_state["num"])):
    st.write("Please edit the post below, when done click 'Post' to see how it will look in Canvas.")
    # html=True so edits come back as HTML (paragraphs/spacing preserved);
    # the default (html=False) returns plain text and collapses newlines.
    edited = st_quill(st.session_state["new_post"][1], html=True)
    submitted = st.form_submit_button("Post")

if submitted:
    st.session_state["num"] += 1
    entry_id = st.session_state["new_post"][0]
    st.session_state["new_post"] = [entry_id, edited]
    # Reflect the edit back into the test-mode generator so it posts the edited text.
    st.session_state["tm_generated"] = edited

    ui.render_canvas_preview(
        {"user_name": "You", "created_at": "", "message": edited},
        title="Example of posted response for Canvas",
        note="",
    )
if st.button("↩️ Back to posts"):
    st.switch_page("pages/03_Discussion_Posts.py")
