"""Crossline: counts people crossing a line in both directions. Run: streamlit run app.py"""
import streamlit as st

from ui import components, views

st.set_page_config(page_title="Crossline people counter", page_icon="↕", layout="wide")
components.page_style()
st.html('<div class="masthead"><i></i><b>Crossline</b><span>People counting for entrances and exits</span></div>')
screen = st.session_state.setdefault("screen", "upload")
components.scroll_to_top_on(screen)
views.SCREENS[screen]()
