"""Tab: Membros atuais."""
import streamlit as st

from app.ui.components import section_header


def render(conn, members) -> None:
    section_header("👥", "Membros atuais")
    search_col, _ = st.columns([1, 3])
    with search_col:
        search = st.text_input("🔍", placeholder="Procurar jogador...", label_visibility="collapsed")
    table = members[
        ["clan_rank", "name", "role_label", "th_level", "trophies", "donations",
         "donations_received", "donation_ratio", "war_stars", "capital_contributions"]
    ].rename(columns={
        "clan_rank": "#", "name": "Nome", "role_label": "Cargo", "th_level": "TH",
        "trophies": "Troféus", "donations": "Dados", "donations_received": "Recebidos",
        "donation_ratio": "Rácio", "war_stars": "Estrelas guerra", "capital_contributions": "Capital (total)",
    })
    if search:
        table = table[table["Nome"].str.contains(search, case=False, na=False)]
    st.dataframe(
        table, hide_index=True, use_container_width=True,
        height=35 * len(table) + 38,
        column_config={"Rácio": st.column_config.NumberColumn(format="%.2f", help="Doações dadas ÷ recebidas")},
    )
