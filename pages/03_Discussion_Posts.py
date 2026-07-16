# -*- coding: utf-8 -*-
"""Discussion Posts — retrieves entries and existing replies for a discussion."""
import time

import pandas as pd
import streamlit as st

from src import canvas, ui


def main():
    st.write(
        """
        # Discussion Posts
        This page analyzes all posts for the selected discussion.
        """
    )

    ui.require_prerequisites([
        "selected_course_df", "institution", "selected_discussions_df",
        "self_name", "api_key",
    ])

    if "discussion_posts" not in st.session_state:
        st.session_state["discussion_posts"] = False

    if st.session_state["discussion_posts"] is False:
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

        st.write("When ready, click the 'Go' button below to launch the analysis of existing posts.")
        st.write("Please note, this next step may take a few minutes to retrieve results.")

        if st.button("Go!"):
            with st.spinner("Please wait while we analyze discussion posts, you will see a sample appear below..."):
                headers = canvas.canvas_headers(st.session_state["api_key"])

                url_posts = canvas.entries_url(institution, course_id, topic_id)
                rjson_discuss_entries = canvas.canvas_get_paginated(url_posts, headers)
                posts_df = pd.DataFrame(rjson_discuss_entries)
                st.dataframe(posts_df.head(5))

                if len(posts_df) > 0:
                    old_entry_ids = list(posts_df["id"].unique())
                    replies_to_entries = []
                    with st.spinner("Please wait while we gather replies to existing posts..."):
                        for entry_id in old_entry_ids[:5]:
                            replies = canvas.replies_url(institution, course_id, topic_id, entry_id)
                            repliesjson = canvas.canvas_get_paginated(replies, headers)
                            replies_df = pd.DataFrame(repliesjson)
                            replies_to_entries.append(replies_df)
                            if not canvas.local_testing_enabled():
                                time.sleep(1)

                    all_replies = pd.concat(replies_to_entries)
                    if len(all_replies) > 0:
                        instructor = st.session_state["self_name"]
                        instructor_replies = all_replies[all_replies["user_name"].str.contains(instructor)]
                        replied_entry_ids = list(instructor_replies["parent_id"].unique())
                        new_entry_ids = [x for x in old_entry_ids if x not in replied_entry_ids]
                    else:
                        new_entry_ids = old_entry_ids
                        replied_entry_ids = []

                    st.session_state["to_reply"] = new_entry_ids
                    st.session_state["posts_df"] = posts_df
                    st.session_state["num_replied_to"] = str(len(replied_entry_ids))
                    st.session_state["discussion_posts"] = True
                    st.switch_page("pages/04_Discussion_Comment_Generator.py")

                else:
                    st.write(
                        """
                        There are no discussion posts for this discussion at this time.
                        Please return when students have posted to this discussion.
                        """
                    )

    if st.session_state["discussion_posts"] is True:
        st.write(
            "We have already analyzed and retreived the posts for the selected "
            "discussion. You will be automatically taken to the next page in 5 seconds."
        )
        with st.spinner("Automatic routing to Discussion Comment Generator..."):
            time.sleep(5)
            st.switch_page("pages/04_Discussion_Comment_Generator.py")


if __name__ == "__main__":
    st.set_page_config(page_title="Discussion Posts", page_icon="📈", layout="wide")
    main()
