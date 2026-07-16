# -*- coding: utf-8 -*-
"""Discussion Selector — lists discussion topics for the chosen course."""
import pandas as pd
import streamlit as st

from src import canvas, ui


def main():
    st.write(
        """
        # Discussion Selector
        This page works by collecting all discussions for your chosen course from Course Selector.
        You will be asked to select a discussion topic to focus on for the Discussion Commentor page.
        """
    )

    ui.require_prerequisites(["selected_course_df", "institution", "api_key"])

    if "discussion_selector" not in st.session_state:
        st.session_state["discussion_selector"] = False

    if st.session_state["discussion_selector"] is False:
        courses_df = st.session_state["selected_course_df"]
        course_name = courses_df["name"].iloc[0]
        course_start = courses_df["start_at"].iloc[0]
        institution = st.session_state["institution"]
        course_id = courses_df["id"].iloc[0]
        st.write(f"# Course Name Selected: {course_name}")
        st.write(f"Course Start Date: {course_start}")
        st.write("Your Selected Course ID: " + str(course_id))

        with st.spinner("Please wait while we gather discussions..."):
            headers = canvas.canvas_headers(st.session_state["api_key"])

            st.write(
                "Please Select the Discussion to Generate Comments for in Your "
                "List of Discussion Topics Below."
            )
            url_discussions = canvas.discussions_url(institution, course_id)
            rjson_discuss = canvas.canvas_get(url_discussions, headers)
            discussions_df = pd.DataFrame(rjson_discuss)

            st.session_state["discussion_selector"] = True
            st.session_state["discussions_df"] = discussions_df
            st.button("View Discussions")

    elif st.session_state["discussion_selector"] is True:
        discussions_df = st.session_state["discussions_df"]
        st.write("Please choose the discussion you would like to generate comments for:")
        selection = ui.dataframe_with_selections(discussions_df)
        if selection is not None and len(selection) == 1:
            st.session_state["selected_discussions_df"] = selection
            st.switch_page("pages/03_Discussion_Posts.py")


if __name__ == "__main__":
    st.set_page_config(page_title="Discussion Selector", page_icon="📈", layout="wide")
    main()
