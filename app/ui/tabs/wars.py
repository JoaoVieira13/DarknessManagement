"""Tab: Guerras."""
import pandas as pd
import streamlit as st

import core.analytics as analytics
from app.ui.components import section_header


def render(conn) -> None:
    all_wars = analytics.wars_df(conn)
    if all_wars.empty:
        st.info("Ainda não há guerras guardadas. Corre `python -m collectors.wars` (idealmente de hora a hora). O war log do clã tem de estar público.")
        return

    STATE_LABELS = {"preparation": "Preparação", "inWar": "A decorrer", "warEnded": "Terminada"}
    STATE_COLORS = {"preparation": "#f0c040", "inWar": "#4ade80", "warEnded": "#8b95a9"}

    war, lineup = analytics.live_war(conn)
    section_header("⚔️", "Guerra atual")

    if war is None:
        st.caption("Sem guerra em curso no último snapshot.")
    else:
        now_utc = pd.Timestamp.now(tz="UTC")
        target = war["start_time"] if war["state"] == "preparation" else war["end_time"]
        hours_left = (target - now_utc).total_seconds() / 3600 if pd.notna(target) else None

        state_color = STATE_COLORS.get(war["state"], "#8b95a9")
        state_label = STATE_LABELS.get(war["state"], war["state"])
        st.markdown(f"""
        <div style="background:#1a1f2e;border:1px solid #2a2f3e;border-left:4px solid {state_color};
                    border-radius:10px;padding:14px 20px;margin-bottom:1rem;
                    display:flex;align-items:center;gap:12px;">
            <span style="background:{state_color}22;color:{state_color};font-weight:700;
                         font-size:0.75rem;text-transform:uppercase;letter-spacing:1px;
                         padding:4px 10px;border-radius:6px;border:1px solid {state_color}55;
                         white-space:nowrap;">{state_label}</span>
            <span style="color:#8b95a9;font-size:0.85rem;">vs</span>
            <span style="color:#e2e8f0;font-weight:600;font-size:1rem;">{war['opponent_name'] or '-'}</span>
        </div>
        """, unsafe_allow_html=True)

        if war["state"] == "preparation":
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Estado", state_label)
            m2.metric("Adversário", war["opponent_name"] or "-")
            m3.metric("Tamanho", f"{int(war['team_size'] or 0)} vs {int(war['team_size'] or 0)}")
            if hours_left is None:
                m4.metric("Guerra começa em", "-")
            elif hours_left <= 0:
                m4.metric("Guerra começa em", "já começou")
            else:
                m4.metric("Guerra começa em", f"{hours_left:.1f} h")

            st.caption(f"Dados de {war['updated_at']:%Y-%m-%d %H:%M} UTC.")

            # Alinhamento da preparação
            if lineup is not None and not lineup.empty:
                section_header("🗺️", "Alinhamento")
                st.dataframe(
                    lineup[["map_position", "name", "th_level"]].rename(
                        columns={"map_position": "Pos.", "name": "Nome", "th_level": "TH"}
                    ),
                    hide_index=True, use_container_width=True,
                    height=35 * len(lineup) + 38,
                )
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Estado", state_label)
            m2.metric("Adversário", war["opponent_name"] or "-")
            m3.metric("Estrelas (nós × eles)", f"{int(war['clan_stars'] or 0)} × {int(war['opp_stars'] or 0)}")
            if hours_left is None:
                m4.metric("Tempo restante", "-")
            elif hours_left <= 0:
                m4.metric("Tempo restante", "terminou")
            else:
                m4.metric("Para o fim", f"{hours_left:.1f} h")

            st.caption(f"Dados de {war['updated_at']:%Y-%m-%d %H:%M} UTC.")

            if war["state"] == "inWar":
                pending = lineup[lineup["left"] > 0]
                section_header("🎯", f"Ainda por atacar: {len(pending)} de {len(lineup)}")
                st.dataframe(
                    pending[["map_position", "name", "th_level", "left"]].rename(
                        columns={"map_position": "Pos.", "name": "Nome", "th_level": "TH", "left": "Ataques por usar"}
                    ),
                    hide_index=True, use_container_width=True,
                )

    section_header("📋", "Desempenho por jogador")
    f1, f2 = st.columns(2)
    last_n = f1.slider("Últimas N guerras terminadas", 1, 30, 10)
    kind_choice = f2.selectbox("Tipo", ["Todas", "Guerra normal", "CWL"])
    kind = {"Todas": None, "Guerra normal": "war", "CWL": "cwl"}[kind_choice]

    stats = analytics.player_war_stats(conn, last_n=last_n, kind=kind)
    if stats.empty:
        st.info("Ainda não há guerras terminadas para este filtro.")
    else:
        st.caption("Só contam guerras terminadas. 'A subir' = ataques a bases de TH superior; 'a descer' = TH inferior.")
        st.dataframe(
            stats.drop(columns=["player_tag"]).rename(columns={
                "name": "Nome", "th_level": "TH", "wars": "Guerras", "available": "Ataques possíveis",
                "used": "Usados", "missed": "Falhados", "use_rate": "% usados", "stars": "Estrelas",
                "avg_stars": "Média estrelas", "avg_destruction": "Média destruição %",
                "three_stars": "3★", "up": "A subir", "same": "Iguais", "down": "A descer",
            }),
            hide_index=True, use_container_width=True,
            column_config={
                "% usados": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                "Média estrelas": st.column_config.NumberColumn(format="%.2f"),
                "Média destruição %": st.column_config.NumberColumn(format="%.1f"),
            },
        )

    section_header("📜", "Histórico de guerras")
    finished = all_wars[all_wars["final"] == 1]
    if kind:
        finished = finished[finished["kind"] == kind]
    if finished.empty:
        st.caption("Sem guerras terminadas.")
    else:
        wins   = int((finished["result"] == "win").sum())
        losses = int((finished["result"] == "lose").sum())
        ties   = int((finished["result"] == "tie").sum())

        w1, w2, w3 = st.columns(3)
        w1.metric("✅ Vitórias",  wins)
        w2.metric("❌ Derrotas", losses)
        w3.metric("➖ Empates",  ties)

        hist_table = finished.assign(
            Tipo=finished["kind"].map(analytics.KIND_LABELS),
            Resultado=finished["result"].map(analytics.RESULT_LABELS),
        )[["end_time", "Tipo", "opponent_name", "Resultado", "clan_stars", "opp_stars",
           "clan_destruction", "opp_destruction", "team_size"]].rename(columns={
            "end_time": "Fim", "opponent_name": "Adversário", "clan_stars": "★ nós", "opp_stars": "★ eles",
            "clan_destruction": "% nós", "opp_destruction": "% eles", "team_size": "Tamanho",
        })
        st.dataframe(
            hist_table, hide_index=True, use_container_width=True,
            column_config={
                "% nós": st.column_config.NumberColumn(format="%.1f"),
                "% eles": st.column_config.NumberColumn(format="%.1f"),
            },
        )
