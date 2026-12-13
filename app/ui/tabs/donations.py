"""Tab: Doações."""
import streamlit as st

import core.analytics as analytics
from app.ui.components import section_header


def render(conn, members, min_donations: int) -> None:
    mh = analytics.members_history(conn)
    seasons_df = analytics.donation_seasons(mh)
    summary_df = analytics.donation_season_summary(mh)
    n_seasons = len(summary_df)

    low = members[members["donations"] < min_donations].sort_values("donations")

    left, right = st.columns([2, 1])
    with left:
        section_header("📊", "Doações por membro (temporada atual)")
        chart = members.set_index("name")["donations"].sort_values(ascending=False)
        st.bar_chart(chart, color="#f0c040")
    with right:
        section_header("⚠️", f"Abaixo de {min_donations} doações")
        if low.empty:
            st.success("Todos acima do mínimo.")
        else:
            st.dataframe(
                low[["name", "donations", "donations_received"]].rename(
                    columns={"name": "Nome", "donations": "Dadas", "donations_received": "Recebidas"}
                ),
                hide_index=True, use_container_width=True,
            )

    section_header("📥", "Recebe muito mais do que doa")
    takers = members[members["donations_received"] >= 100].sort_values("donation_ratio").head(10)
    st.dataframe(
        takers[["name", "donations", "donations_received", "donation_ratio"]].rename(
            columns={"name": "Nome", "donations": "Dadas", "donations_received": "Recebidas", "donation_ratio": "Rácio"}
        ),
        hide_index=True, use_container_width=True,
        column_config={"Rácio": st.column_config.NumberColumn(format="%.2f")},
    )

    # ── Histórico de temporadas ──
    section_header("📅", "Histórico por temporada")

    if n_seasons < 2:
        st.info("Ainda só há dados de uma temporada. O histórico fica disponível após o primeiro reinício mensal.")
    else:
        # KPIs de evolução: comparar última vs anterior
        s_now  = summary_df.iloc[0]
        s_prev = summary_df.iloc[1]
        delta_total = int(s_now["clan_total"] - s_prev["clan_total"])
        delta_avg   = s_now["avg_per_member"] - s_prev["avg_per_member"]

        k1, k2, k3 = st.columns(3)
        k1.metric("Total clã (última temporada)",   f"{int(s_now['clan_total']):,}".replace(",", " "),
                  delta=f"{delta_total:+,}".replace(",", " ") + " vs anterior")
        k2.metric("Média por membro",               f"{s_now['avg_per_member']:.0f}",
                  delta=f"{delta_avg:+.0f} vs anterior")
        k3.metric("Top doador",                     f"{s_now['top_donor']} ({int(s_now['top_donations']):,})".replace(",", " "))

        # Tabela de resumo por temporada
        st.dataframe(
            summary_df.assign(
                season=summary_df["season"].dt.strftime("%Y-%m"),
                clan_total=summary_df["clan_total"].astype(int),
                avg_per_member=summary_df["avg_per_member"].round(0).astype(int),
            ).rename(columns={
                "season": "Temporada", "clan_total": "Total clã", "avg_per_member": "Média/membro",
                "members": "Membros", "top_donor": "Top doador", "top_donations": "Doações (top)",
            }),
            hide_index=True, use_container_width=True,
        )

        # Evolução do total do clã ao longo das temporadas
        section_header("📈", "Evolução do total de doações")
        chart_data = summary_df.set_index(summary_df["season"].dt.strftime("%Y-%m"))["clan_total"].sort_index()
        st.bar_chart(chart_data, color="#f0c040")

        # Ranking acumulado — quem mais doou no total registado
        section_header("🏅", "Ranking acumulado (todas as temporadas)")
        ranking = (
            seasons_df.groupby(["player_tag", "name"], as_index=False)["donations"]
            .sum()
            .sort_values("donations", ascending=False)
            .reset_index(drop=True)
        )
        ranking.index += 1
        st.dataframe(
            ranking[["name", "donations"]].rename(columns={"name": "Nome", "donations": "Total doações"}),
            use_container_width=True,
            height=35 * min(len(ranking), 20) + 38,
        )

        # Consistência — desvio padrão por jogador (quem é irregular)
        section_header("📉", "Consistência entre temporadas")
        st.caption("Desvio padrão alto = jogador muito irregular. Só conta quem esteve em 2+ temporadas.")
        consistency = (
            seasons_df.groupby(["player_tag", "name"])["donations"]
            .agg(temporadas="count", media="mean", desvio="std")
            .reset_index()
            .query("temporadas >= 2")
            .sort_values("desvio", ascending=False)
            .reset_index(drop=True)
        )
        consistency["media"]  = consistency["media"].round(0).astype(int)
        consistency["desvio"] = consistency["desvio"].round(0).astype(int)
        st.dataframe(
            consistency[["name", "temporadas", "media", "desvio"]].rename(columns={
                "name": "Nome", "temporadas": "Temporadas", "media": "Média", "desvio": "Desvio padrão",
            }),
            hide_index=True, use_container_width=True,
        )
