"""Tab: Recrutamento."""
import streamlit as st

import core.config as config
import core.recruit as recruit
from api.client import CocApi, CocApiError
from app.ui.components import section_header


def render(conn) -> None:

    # ── Pesquisa em massa ────────────────────────────────────────────────────
    section_header("🔍", "Pesquisa em massa")
    s1, s2, s3, s4, s5 = st.columns(5)
    country       = s1.text_input("País (código)", "PT")
    min_th        = s2.number_input("TH mínimo", 1, 30, 13)
    min_don       = s3.number_input("Doações mínimas", 0, 100000, 200, step=100)
    min_tro       = s4.number_input("Troféus mínimos", 0, 10000, 0, step=100)
    max_clans     = s5.number_input("Clãs a percorrer", 10, 500, 50, step=10)

    st.caption("Pontos do clã: limita a que tipo de clãs pertençam os jogadores. 0 = sem limite.")
    p1, p2 = st.columns(2)
    min_clan_pts = p1.number_input("Pontos mínimos do clã", 0, 100000, 0, step=1000,
                                    help="Ex: 20000 para clãs medianos. 0 = sem mínimo.")
    max_clan_pts = p2.number_input("Pontos máximos do clã", 0, 100000, 0, step=1000,
                                    help="Ex: 40000 para excluir os tops. 0 = sem máximo.")

    if st.button("🔎 Pesquisar"):
        bar = st.progress(0.0)
        try:
            st.session_state["scan"] = recruit.scan(
                CocApi(config.get_coc_token(), config.get_api_base()),
                country, config.get_clan_tag(),
                min_th, min_don, min_tro, int(max_clans),
                int(min_clan_pts), int(max_clan_pts),
                bar.progress,
            )
        except (CocApiError, ValueError) as exc:
            st.error(str(exc))

    found = st.session_state.get("scan")
    if found is not None:
        st.caption(f"{len(found)} jogadores encontrados.")
        table = found.assign(
            perfil="https://link.clashofclans.com/en?action=OpenPlayerProfile&tag="
                   + found["player_tag"].str.lstrip("#")
        )
        st.dataframe(
            table.rename(columns={
                "player_tag": "Tag", "name": "Nome", "th_level": "TH",
                "donations": "Doações", "trophies": "Troféus",
                "clan_name": "Clã atual", "clan_points": "Pts clã", "perfil": "Perfil",
            }),
            hide_index=True, use_container_width=True,
            column_config={"Perfil": st.column_config.LinkColumn(display_text="Abrir no jogo")},
        )
        names = found.set_index("player_tag")["name"]
        picked = st.multiselect("Juntar aos candidatos", names.index, format_func=names.get)
        if st.button("➕ Avaliar selecionados") and picked:
            api = CocApi(config.get_coc_token(), config.get_api_base())
            for t in picked:
                try:
                    name = recruit.evaluate(api, conn, t)
                    st.success(f"Avaliado: {name}")
                except CocApiError as exc:
                    st.error(f"{t}: {exc}")

    # ── Avaliar por tag ──────────────────────────────────────────────────────
    section_header("🏷️", "Avaliar por tag")
    typed = st.text_input("Tags de jogadores (separadas por vírgula)", placeholder="#ABC123, #XYZ789")
    if st.button("✅ Avaliar") and typed.strip():
        api = CocApi(config.get_coc_token(), config.get_api_base())
        for t in filter(None, (x.strip() for x in typed.split(","))):
            try:
                st.success(f"Avaliado: {recruit.evaluate(api, conn, t)}")
            except CocApiError as exc:
                st.error(f"{t}: {exc}")

    # ── Candidatos ───────────────────────────────────────────────────────────
    section_header("📋", "Candidatos")
    cands = recruit.recruits(conn)
    if cands.empty:
        st.caption("Ainda sem candidatos. Avalia jogadores acima.")
    else:
        cands["perfil"] = (
            "https://link.clashofclans.com/en?action=OpenPlayerProfile&tag="
            + cands["player_tag"].str.lstrip("#")
        )
        cols = ["name", "th_level", "heroes", "war_stars", "vs_war", "capital",
                "vs_capital", "games", "donations", "war_preference", "clan_name", "status", "perfil"]
        st.caption("'vs clã' compara com a mediana dos teus membros do mesmo TH (100 = igual à mediana).")
        st.dataframe(
            cands[cols].rename(columns={
                "name": "Nome", "th_level": "TH", "heroes": "Heróis", "war_stars": "Estrelas guerra",
                "vs_war": "Guerra vs clã %", "capital": "Capital", "vs_capital": "Capital vs clã %",
                "games": "Jogos (total)", "donations": "Doações", "war_preference": "Quer guerra",
                "clan_name": "Clã atual", "status": "Estado", "perfil": "Perfil",
            }),
            hide_index=True, use_container_width=True,
            column_config={
                "Perfil": st.column_config.LinkColumn(display_text="Abrir"),
                "Guerra vs clã %": st.column_config.NumberColumn(format="%.0f"),
                "Capital vs clã %": st.column_config.NumberColumn(format="%.0f"),
            },
        )

        a, b, c = st.columns([2, 2, 1])
        who    = a.selectbox("Candidato", cands["player_tag"],
                             format_func=lambda t: cands.set_index("player_tag").loc[t, "name"])
        status = b.selectbox("Novo estado", recruit.STATUSES)
        if c.button("💾 Guardar", use_container_width=True):
            recruit.set_status(conn, who, status)
            st.rerun()

    # ── Ex-membros ───────────────────────────────────────────────────────────
    section_header("🚪", "Ex-membros")
    ex = recruit.former_members(conn)
    if ex.empty:
        st.caption("Sem ex-membros registados.")
    else:
        ex["perfil"] = (
            "https://link.clashofclans.com/en?action=OpenPlayerProfile&tag="
            + ex["player_tag"].str.lstrip("#")
        )
        st.dataframe(
            ex.rename(columns={"name": "Nome", "player_tag": "Tag", "last_seen": "Última vez no clã", "perfil": "Perfil"}),
            hide_index=True, use_container_width=True,
            column_config={"Perfil": st.column_config.LinkColumn(display_text="Abrir")},
        )

    # ── Adversários fortes ───────────────────────────────────────────────────
    section_header("⚠️", "Adversários de guerra fortes")
    opp = recruit.strong_opponents(conn)
    if opp.empty:
        st.caption("Ainda sem dados (precisa de guerras terminadas).")
    else:
        st.caption("Jogadores adversários com média ≥ 2.5 estrelas contra nós — potenciais recrutas ou ameaças a monitorizar.")
        opp["perfil"] = (
            "https://link.clashofclans.com/en?action=OpenPlayerProfile&tag="
            + opp["player_tag"].str.lstrip("#")
        )
        st.dataframe(
            opp.rename(columns={"name": "Nome", "th": "TH", "attacks": "Ataques", "avg_stars": "Média ★", "perfil": "Perfil"}),
            hide_index=True, use_container_width=True,
            column_config={"Perfil": st.column_config.LinkColumn(display_text="Abrir")},
        )
