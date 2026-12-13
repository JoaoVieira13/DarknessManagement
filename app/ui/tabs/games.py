"""Tab: Jogos do Clã."""
import streamlit as st

import core.analytics as analytics
import core.score as score
from app.ui.components import section_header


def render(conn, members) -> None:
    games = score.games_points(analytics.members_history(conn))
    games = games[games["player_tag"].isin(members["player_tag"])]
    if games.empty:
        st.info("Ainda não há uma edição completa. É preciso um snapshot antes do início (dia 22) e outro depois do fim (dia 28).")
        return

    section_header("🎯", "Pontos por edição")
    names_by_tag = members.set_index("player_tag")["name"]
    pivot = games.pivot(index="player_tag", columns="event", values="points")
    pivot.insert(0, "Nome", pivot.index.map(names_by_tag))
    st.dataframe(pivot.sort_values(pivot.columns[-1], ascending=False), hide_index=True, use_container_width=True)
