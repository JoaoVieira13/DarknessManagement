"""Tab: Score de contribuição."""
import streamlit as st

import core.score as score
from app.ui.components import section_header


def render(conn, min_donations: int) -> None:
    with st.expander("⚙️ Pesos e critérios"):
        labels = {"war": "Guerra", "capital": "Capital", "games": "Jogos", "donations": "Doações"}
        weights = {
            k: col.slider(f"Peso: {labels[k]}", 0, 100, v)
            for col, (k, v) in zip(st.columns(4), score.DEFAULT_WEIGHTS.items())
        }
        a, b, c, d = st.columns(4)
        games_target = a.number_input("Pontos de Jogos para nota máxima", 500, 10000, 4000, step=500)
        promote_at   = b.slider("Promover a partir de", 0, 100, 75)
        review_below = c.slider("Avaliar abaixo de", 0, 100, 40)
        min_days     = d.slider("Mínimo de dias seguidos", 0, 60, 14)

    scores = score.contribution_scores(
        conn, weights=weights, donation_target=min_donations, games_target=games_target
    )
    promote, review = score.candidates(scores, promote_at, review_below, min_days)
    st.caption(
        f"Só são julgados pelo score membros seguidos há {min_days}+ dias e com dados em pelo menos "
        "metade do peso total. São sugestões, não decisões."
    )

    left, right = st.columns(2)
    for column, title, data, extra in (
        (left,  "⬆️ Candidatos a promover", promote, []),
        (right, "🔍 Candidatos a avaliar",  review,  ["reason"]),
    ):
        column.markdown(f'<div class="section-header"><span>{title}</span></div>', unsafe_allow_html=True)
        if data.empty:
            column.caption("Ninguém, por agora.")
        else:
            column.dataframe(
                data[["name", "role_label", "score", *extra]].rename(
                    columns={"name": "Nome", "role_label": "Cargo", "score": "Score", "reason": "Motivo"}
                ),
                hide_index=True, use_container_width=True,
                column_config={"Score": st.column_config.NumberColumn(format="%.0f")},
            )

    section_header("📊", "Todos os membros")
    parts = ["war", "capital", "games", "donations_score", "coverage"]
    st.dataframe(
        scores[["name", "role_label", "score", *parts, "days_tracked"]].rename(columns={
            "name": "Nome", "role_label": "Cargo", "score": "Score", "war": "Guerra",
            "capital": "Capital", "games": "Jogos", "donations_score": "Doações",
            "coverage": "Dados disponíveis", "days_tracked": "Dias seguidos",
        }),
        hide_index=True, use_container_width=True,
        column_config={
            "Score": st.column_config.NumberColumn(format="%.0f"),
            "Dias seguidos": st.column_config.NumberColumn(format="%.0f"),
            **{
                n: st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)
                for n in ("Guerra", "Capital", "Jogos", "Doações", "Dados disponíveis")
            },
        },
    )
