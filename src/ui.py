"""Shared Streamlit widgets used across pages.

De-duplicates the row-selection table and background helper that were copied
into several pages, and adds a Canvas-styled reply preview for local testing.
"""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from src import config


def add_bg_from_local(image_file) -> None:
    """Set the app background to a base64-encoded local image."""
    with open(image_file, "rb") as f:
        encoded_string = base64.b64encode(f.read())
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: url(data:image/jpg;base64,{encoded_string.decode()});
            background-size: cover
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def set_background() -> None:
    """Apply the app's default background image (cross-platform path)."""
    if config.BG_IMAGE.exists():
        add_bg_from_local(config.BG_IMAGE)


def dataframe_with_selections(df, require_confirmation: bool = False):
    """Render a dataframe with a leading checkbox column and return the
    selected rows (without the checkbox column).

    ``require_confirmation=True`` reproduces the page-03 behavior where a
    radio must be set to "Yes" before the selection is returned.
    """
    df_with_selections = df.copy()
    df_with_selections.insert(0, "Select", False)

    edited_df = st.data_editor(
        df_with_selections,
        hide_index=True,
        column_config={"Select": st.column_config.CheckboxColumn(required=True)},
        disabled=df.columns,
    )

    selected_rows = edited_df[edited_df.Select]

    if require_confirmation:
        ready = st.radio(
            "Have you selected the course of interest?",
            options=["Not Yet", "Yes"],
        )
        if ready != "Yes":
            return None

    return selected_rows.drop("Select", axis=1)


def render_canvas_preview(entry: dict, parent: dict | None = None,
                          title: str = "🧵 Canvas preview",
                          note: str = "(local testing — not actually posted)") -> None:
    """Render a reply styled as it would appear nested in a Canvas thread.

    Used after a (simulated) submit so the user can see what would post,
    especially in local-testing mode where nothing is sent to Canvas.
    ``title``/``note`` let callers customize the heading.
    """
    heading = f"#### {title}"
    if note:
        heading += f" &nbsp;<span style='color:#8a6d3b'>{note}</span>"
    st.markdown(heading, unsafe_allow_html=True)

    # NOTE: the HTML below must stay left-aligned (no leading indentation).
    # Streamlit's markdown treats lines indented >=4 spaces as a code block,
    # which would print the raw HTML instead of rendering it.
    parent_html = ""
    if parent:
        parent_html = (
            '<div style="border-left:3px solid #c7cdd1; padding:6px 12px; '
            'margin-bottom:8px; color:#555;">'
            f'<div style="font-weight:600;">{parent.get("user_name", "Student")}</div>'
            f'<div>{parent.get("message", "")}</div>'
            '</div>'
        )

    author = entry.get("user_name", "You")
    created = entry.get("created_at", "")
    message = entry.get("message", "")
    margin = "24px" if parent else "0"

    html = (
        '<div style="border:1px solid #d6dbdf; border-radius:6px; '
        'padding:12px 16px; background:#ffffff; color:#2d3b45;">'
        f'{parent_html}'
        f'<div style="margin-left:{margin};">'
        '<div style="display:flex; justify-content:space-between;">'
        f'<span style="font-weight:600;">{author}</span>'
        f'<span style="color:#8b969e; font-size:0.85em;">{created}</span>'
        '</div>'
        f'<div style="margin-top:6px;">{message}</div>'
        '</div>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def require_prerequisites(keys, back_page: str = "pages/01_Course_Selector.py") -> None:
    """Guard a downstream page against out-of-order navigation.

    Streamlit exposes every page in the sidebar, so a user can open this page
    before completing the selection flow. If any required ``st.session_state``
    key is missing, show a friendly message and a button back to the Course
    Selector, then halt the page instead of raising a KeyError.
    """
    missing = [k for k in keys if k not in st.session_state]
    if missing:
        st.warning(
            "Please start from the **Course Selector**. Select a course "
            "(and a discussion, where required) before opening this page."
        )
        if st.button("Go to Course Selector"):
            st.switch_page(back_page)
        st.stop()
