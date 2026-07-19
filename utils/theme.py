import streamlit as st
import os

def get_cached_css():
    style_css_path = "assets/style.css"
    if os.path.exists(style_css_path):
        with open(style_css_path) as f:
            return f.read()
    return ""

def load_theme():
    css = get_cached_css()
    if css:
        st.markdown(
            f"<style>{css}</style>",
            unsafe_allow_html=True
        )