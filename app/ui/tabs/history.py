"""Tab: Histórico do clã e evolução individual."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core.analytics as analytics
from app.ui.components import section_header


def render(conn, history, members) -> None:
    hist_idx = history.set_index("taken_at")

    h1, h2 = st.columns(2)
    with h1:
        section_header("🏆", "Pontos do clã")
        st.line_chart(hist_idx["clan_points"], color="#f0c040")
    with h2:
        section_header("👥", "Número de membros")
        st.line_chart(hist_idx["member_count"], color="#38bdf8")

    section_header("📈", "Evolução de um jogador")
    mh = analytics.members_history(conn)
    names = members.sort_values("name")["name"].tolist()
    chosen = st.selectbox("Jogador", names)
    tag = members.loc[members["name"] == chosen, "player_tag"].iloc[0]
    player_hist = mh[mh["player_tag"] == tag].sort_values("taken_at")

    METRICS = {
        "trophies":              ("Troféus",        "#f0c040"),
        "donations":             ("Doações",         "#4ade80"),
        "war_stars":             ("Estrelas guerra", "#f87171"),
        "capital_contributions": ("Capital",         "#38bdf8"),
    }

    fig = go.Figure()
    for col, (label, color) in METRICS.items():
        vals = pd.to_numeric(player_hist[col], errors="coerce")
        fig.add_trace(go.Scatter(
            x=player_hist["taken_at"],
            y=vals,
            name=label,
            mode="lines+markers",
            line=dict(color=color, width=2),
            marker=dict(size=5, color=color),
            hovertemplate=f"<b>{label}</b>: %{{y:,}}<br>%{{x|%Y-%m-%d %H:%M}}<extra></extra>",
        ))

    fig.update_layout(
        paper_bgcolor="#0f1117",
        plot_bgcolor="#0f1117",
        font=dict(family="Inter, sans-serif", color="#e2e8f0"),
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.02,
            xanchor="left",   x=0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=13),
        ),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#1a1f2e",
            bordercolor="#2a2f3e",
            font=dict(color="#e2e8f0", size=13),
        ),
        xaxis=dict(
            gridcolor="#2a2f3e", showgrid=True,
            zeroline=False, tickfont=dict(color="#8b95a9"),
        ),
        yaxis=dict(
            gridcolor="#2a2f3e", showgrid=True,
            zeroline=False, tickfont=dict(color="#8b95a9"),
        ),
        margin=dict(l=0, r=0, t=40, b=0),
        height=380,
    )

    fig.update_traces(
        line=dict(width=2),
        selector=dict(mode="lines+markers"),
    )

    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("""
    <style>
    .js-plotly-plot .plotly .scatter.trace { transition: opacity 0.2s; }
    </style>
    """, unsafe_allow_html=True)
