"""Dashboard de gestão do clã. Correr com: streamlit run dashboard.py"""
import streamlit as st

import core.analytics as analytics
import core.config as config
from app.ui import styles
from app.ui.tabs import (
    capital,
    donations,
    events,
    games,
    history,
    members,
    recruit,
    score,
    wars,
)
from core.db import connect

st.set_page_config(page_title=".: Darkness :.", page_icon="⚔️", layout="wide", initial_sidebar_state="collapsed")

styles.inject()

# ── Ligação ──────────────────────────────────────────────────────────────────
@st.cache_resource
def get_conn():
    turso_url   = config.get_turso_url()
    turso_token = config.get_turso_token()
    if not turso_url or not turso_token:
        st.error(f"Turso não configurado. TURSO_URL='{turso_url[:20] if turso_url else ''}' TURSO_TOKEN='{turso_token[:20] if turso_token else ''}'")
    return connect()


conn = get_conn()
clan_history = analytics.clan_history(conn)

# ── Cabeçalho ────────────────────────────────────────────────────────────────
st.markdown("# ⚔️ .: Darkness :.")

if clan_history.empty:
    st.info("Ainda não há dados. Corre `python -m collectors.clan` para guardar o primeiro snapshot.")
    st.stop()

current_members = analytics.current_members(conn)
last_snap = clan_history.iloc[-1]

# ── Barra lateral ────────────────────────────────────────────────────────────
st.sidebar.markdown("### ⚙️ Parâmetros")
min_donations = st.sidebar.number_input("Mínimo de doações na temporada", 0, 5000, 100, step=50)
st.sidebar.markdown("---")
st.sidebar.caption(f"🕐 Último snapshot: **{last_snap['taken_at']:%Y-%m-%d %H:%M}** UTC")
st.sidebar.caption(f"📸 Total de snapshots: **{len(clan_history)}**")

# ── KPIs ─────────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("👥 Membros", int(last_snap["member_count"]))
c2.metric("🏰 TH médio", f"{current_members['th_level'].mean():.1f}" if current_members["th_level"].notna().any() else "-")
c3.metric("🎁 Doações (temporada)", f"{int(current_members['donations'].sum()):,}".replace(",", " "))
c4.metric("🏆 Pontos do clã", f"{int(last_snap['clan_points']):,}".replace(",", " "))

st.markdown("<div style='margin-top:1.5rem'></div>", unsafe_allow_html=True)

# ── Tabs ─────────────────────────────────────────────────────────────────────
tab_members, tab_donations, tab_wars, tab_capital, tab_games, tab_score, tab_history, tab_events, tab_recruit = st.tabs(
    ["👥 Membros", "🎁 Doações", "⚔️ Guerras", "🏰 Capital", "🎯 Jogos", "🏆 Score", "📈 Histórico", "🚪 Entradas/Saídas", "🧲 Recrutamento"]
)

with tab_members:
    members.render(conn, current_members)

with tab_donations:
    donations.render(conn, current_members, min_donations)

with tab_wars:
    wars.render(conn)

with tab_capital:
    capital.render(conn)

with tab_games:
    games.render(conn, current_members)

with tab_score:
    score.render(conn, min_donations)

with tab_history:
    history.render(conn, clan_history, current_members)

with tab_events:
    events.render(conn)

with tab_recruit:
    recruit.render(conn)
