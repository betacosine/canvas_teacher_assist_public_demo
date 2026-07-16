# -*- coding: utf-8 -*-
"""Home page: background, welcome copy, and authentication.

Auth logic is unchanged from the original; only the file paths (now via
pathlib) and the cookie signing key (now from st.secrets) were updated.
"""
import streamlit as st
import streamlit_authenticator as stauth
import yaml
from yaml.loader import SafeLoader
from streamlit_js_eval import streamlit_js_eval

from src import config, ui

st.set_page_config(page_title="Home", page_icon="👋")

ui.set_background()

st.write("# Welcome to Teacher Assist! 👋")
st.markdown(
    """
    Teacher Assist aims to provide you with automated teaching solutions.
    We currently support automatic discussion commenting.
    To get started, provide some information about you below.
    """
)

with open(config.AUTH_FILE) as file:
    auth_config = yaml.load(file, Loader=SafeLoader)

# Prefer the cookie key from secrets; fall back to the value in the auth file.
cookie_key = config.cookie_key() or auth_config["cookie"]["key"]

authenticator = stauth.Authenticate(
    auth_config["credentials"],
    auth_config["cookie"]["name"],
    cookie_key,
    auth_config["cookie"]["expiry_days"],
    auth_config["preauthorized"],
)

do = st.radio(
    "What would you like to do?",
    options=["Login", "Register a New Account"],
    horizontal=True,
)

if do == "Login":
    authenticator.login("Login", "main")
    if st.session_state["authentication_status"]:
        authenticator.logout("Logout", "main", key="unique_key")
        st.write(f'Welcome *{st.session_state["name"]}*')
        st.switch_page("pages/01_Course_Selector.py")
    elif st.session_state["authentication_status"] is False:
        st.error("Username/password is incorrect")
        st.write("Please click the 'Register New User' button")
    elif st.session_state["authentication_status"] is None:
        st.warning("Please enter your username and password")

if do == "Register a New Account":
    try:
        if authenticator.register_user("Register user", preauthorization=True):
            st.success("User registered successfully, please login!")
    except Exception as e:
        st.error(e)

    with open(config.AUTH_FILE, "w") as file:
        yaml.dump(auth_config, file, default_flow_style=False)
    if st.button("Refresh to Login"):
        streamlit_js_eval(js_expressions="parent.window.location.reload()")
