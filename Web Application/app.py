import importlib

import streamlit as st

import ui

ui.setup()  

PAGES = ["home", "translate", "about", "privacy", "terms"]
page = st.query_params.get("page", "home")
if page not in PAGES:
    page = "home"

importlib.import_module(f"views.{page}").render()