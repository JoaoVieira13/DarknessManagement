"""Tab: Capital Raid weekends."""
import streamlit as st

import core.score as score
from app.ui.components import section_header


def render(conn) -> None:
    if score.raids_df(conn).empty:
        st.info("Ainda não há raid weekends guardados. Corre `python -m collectors.clan`.")
        return

    ongoing = score.raid_participation(conn, last_n=1, state="ongoing")
    if not ongoing.empty:
        missing = ongoing[ongoing["attacks"] < ongoing["attack_limit"]].sort_values("attacks")
        section_header("🔴", f"Weekend a decorrer — {len(missing)} com ataques por usar")
        st.dataframe(
            missing[["name", "attacks", "attack_limit", "loot"]].rename(
                columns={"name": "Nome", "attacks": "Usados", "attack_limit": "Limite", "loot": "Loot"}
            ),
            hide_index=True, use_container_width=True,
            height=35 * len(missing) + 38,
        )

    section_header("🏰", "Participação nos weekends")
    raids_n = st.slider("Últimos N weekends terminados", 1, 10, 4)
    cap = score.capital_stats(conn, raids_n)
    if cap.empty:
        st.info("Ainda não há weekends terminados.")
    else:
        st.dataframe(
            cap.sort_values(["capital", "loot"])[
                ["name", "weekends", "attended", "attacks", "possible", "capital", "loot"]
            ].rename(columns={
                "name": "Nome", "weekends": "Weekends", "attended": "Participou",
                "attacks": "Ataques", "possible": "Possíveis", "capital": "% usados", "loot": "Loot",
            }),
            hide_index=True, use_container_width=True,
            column_config={"% usados": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)},
        )
