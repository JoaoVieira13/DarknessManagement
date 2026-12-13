"""Tab: Entradas e saídas de membros."""
import streamlit as st

import core.analytics as analytics
from app.ui.components import section_header


def render(conn) -> None:
    events = analytics.member_events(conn)
    if events.empty:
        st.info("Ainda sem entradas ou saídas registadas desde o primeiro snapshot.")
        return

    joins  = events[events["event"] == "join"]
    leaves = events[events["event"] == "leave"]

    e1, e2 = st.columns(2)
    e1.metric("➡️ Entradas", len(joins))
    e2.metric("⬅️ Saídas",  len(leaves))

    section_header("🚪", "Histórico")
    events = events.copy()
    events["event"] = events["event"].map({"join": "➡️ Entrou", "leave": "⬅️ Saiu"})
    st.dataframe(
        events[["at", "name", "event"]].rename(columns={"at": "Quando", "name": "Nome", "event": "Evento"}),
        hide_index=True, use_container_width=True,
    )
