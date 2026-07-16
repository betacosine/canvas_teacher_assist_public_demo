# -*- coding: utf-8 -*-
"""Course Selector — collects the instructor's five most recent courses."""
import pandas as pd
import streamlit as st

from src import canvas, config, ui

st.set_page_config(page_title="Course Selector", page_icon="🎓", layout="wide")

if "course_selector" not in st.session_state:
    st.session_state["course_selector"] = False


def main():
    st.write(
        """
        # Course Selector
        This page works by collecting data on your 5 most recent courses.
        You will be asked to select a course to focus on for the course analysis page.
        """
    )

    if st.session_state["course_selector"] is False:
        # In test mode, offer a one-click path that fills the entire downstream
        # session from mock data and jumps straight to the generator.
        if canvas.local_testing_enabled():
            st.info(
                "🧪 Local-testing mode is active (no Canvas token configured). "
                "You'll see realistic mock data — no live API calls are made."
            )
            if st.button("🧪 Proceed in test mode — auto-fill everything and open the generator"):
                chosen = st.session_state.get("inst_selected_radio", "None")
                institution = (config.institution_code(chosen)
                               or next(iter(config.INSTITUTIONS.values())))
                st.session_state.update(canvas.build_test_session(institution))
                st.switch_page("pages/04_Discussion_Comment_Generator.py")
            st.divider()

        inst_selected = st.radio(
            "Which University Would You Like to Collect Data From?",
            options=["None", *config.INSTITUTIONS.keys()],
            key="inst_selected_radio",
        )

        if inst_selected != "None":
            institution = config.institution_code(inst_selected)
            local = canvas.local_testing_enabled()

            API_KEY = st.text_input("Please copy and paste your Canvas API key below")
            role = st.text_input("What is your role?")
            course_text = st.text_input(
                "Copy paste your APA course text ref",
                value=config.COURSE_TEXT.get(institution, ""),
            )

            # In local mode a Canvas key is optional; otherwise it's required.
            if role and (API_KEY or local):
                token = API_KEY or "LOCAL_TESTING"
                st.session_state["api_key"] = token
                st.session_state["role"] = role
                st.session_state["course_text"] = course_text
                headers = canvas.canvas_headers(token)

                with st.spinner("Please wait while we gather courses..."):
                    selfjson = canvas.canvas_get(canvas.self_url(), headers)
                    rjson = canvas.canvas_get(canvas.courses_url(institution), headers)
                    courses_df = pd.DataFrame(rjson)
                    courses_df["start_date"] = pd.to_datetime(courses_df["created_at"])
                    courses_df = courses_df.sort_values(by="start_date", ascending=False)
                    courses_df = courses_df.head(5)
                    st.session_state["self_name"] = selfjson["name"]
                    st.session_state["courses_df"] = courses_df
                    st.session_state["institution"] = institution
                    st.session_state["course_selector"] = True
                    st.button("View Courses")

    elif st.session_state["course_selector"] is True:
        courses_df = st.session_state["courses_df"]
        self_name = st.session_state["self_name"]
        st.write("# Hello Professor {name}".format(name=self_name.split(" ")[-1]))
        st.write("Here are a list of your most recent 5 courses:")
        st.caption("✅ Check the box next to one course to open it in the Discussion Selector.")

        selection = ui.dataframe_with_selections(courses_df)
        if selection is not None and len(selection) == 1:
            st.session_state["selected_course_df"] = selection
            st.switch_page("pages/02_Discussion_Selector.py")


if __name__ == "__main__":
    main()
