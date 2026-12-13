"""Reusable UI helper components."""
import streamlit as st


def section_header(icon: str, title: str) -> None:
    """Render a styled section header with an icon and title."""
    st.markdown(
        f'<div class="section-header">'
        f'<span class="icon">{icon}</span>'
        f'<span>{title}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
