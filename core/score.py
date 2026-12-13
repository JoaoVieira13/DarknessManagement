"""Fase 3: Capital, Jogos do Clã e score de contribuição."""
import pandas as pd

from core import analytics
from core.db import read_sql

# Os Jogos do Clã costumam ir de dia 22 a dia 28, às 08:00 UTC. Ajusta se a Supercell mudar as datas.
GAMES_START_DAY, GAMES_END_DAY, GAMES_HOUR = 22, 28, 8

DEFAULT_WEIGHTS = {"war": 40, "capital": 25, "games": 15, "donations": 20}


# ---------------------------------------------------------------- Capital

def raids_df(conn) -> pd.DataFrame:
    return read_sql("SELECT * FROM raids ORDER BY start_time DESC", conn)


def raid_participation(conn, last_n: int = 4, state: str = "ended") -> pd.DataFrame:
    if state == "ongoing":
        return read_sql(
            """SELECT rm.player_tag, rm.name, r.start_time,
                      rm.attacks, rm.attack_limit, rm.loot
               FROM raids r
               JOIN raid_members rm ON rm.start_time = r.start_time
               WHERE r.state = 'ongoing'
               ORDER BY rm.attacks ASC""",
            conn,
        )
    return read_sql(
        """SELECT m.player_tag, m.name, r.start_time,
                  COALESCE(rm.attacks, 0) AS attacks,
                  COALESCE(rm.attack_limit, 6) AS attack_limit,
                  COALESCE(rm.loot, 0) AS loot
           FROM (SELECT * FROM raids WHERE state = ? ORDER BY start_time DESC LIMIT ?) r
           JOIN members m ON m.in_clan = 1
           LEFT JOIN raid_members rm
                  ON rm.start_time = r.start_time AND rm.player_tag = m.player_tag
           WHERE rm.player_tag IS NOT NULL OR m.first_seen <= r.end_time""",
        conn,
        params=(state, last_n),
    )


def capital_stats(conn, last_n: int = 4) -> pd.DataFrame:
    df = raid_participation(conn, last_n)
    if df.empty:
        return pd.DataFrame(columns=["player_tag", "name", "weekends", "attended", "attacks", "possible", "loot", "capital"])
    df = df.assign(attended=df["attacks"] > 0, rate=(df["attacks"] / df["attack_limit"]).clip(upper=1))
    return df.groupby("player_tag", as_index=False).agg(
        name=("name", "last"), weekends=("start_time", "count"), attended=("attended", "sum"),
        attacks=("attacks", "sum"), possible=("attack_limit", "sum"), loot=("loot", "sum"),
        capital=("rate", "mean"),
    )


# ---------------------------------------------------------------- Jogos do Clã

def games_points(hist: pd.DataFrame) -> pd.DataFrame:
    """Pontos por jogador em cada edição dos Jogos já terminada.

    Precisa de um snapshot antes do início (até 14 dias antes) e de outro depois do fim
    (até 14 dias depois). Sem os dois, o jogador fica sem valor nessa edição (não conta como 0).
    """
    rows = []
    if not hist.empty:
        h = hist.dropna(subset=["games_points"])
        margin = pd.Timedelta(days=14)
        for month in sorted({(t.year, t.month) for t in h["taken_at"]}):
            start = pd.Timestamp(*month, GAMES_START_DAY, GAMES_HOUR, tz="UTC")
            end = pd.Timestamp(*month, GAMES_END_DAY, GAMES_HOUR, tz="UTC")
            for tag, g in h.groupby("player_tag"):
                g = g.sort_values("taken_at")
                before = g[(g["taken_at"] <= start) & (g["taken_at"] >= start - margin)]
                after = g[(g["taken_at"] >= end) & (g["taken_at"] <= end + margin)]
                if not before.empty and not after.empty:
                    points = after.iloc[0]["games_points"] - before.iloc[-1]["games_points"]
                    rows.append((tag, after.iloc[0]["name"], f"{month[0]}-{month[1]:02d}", int(points)))
    return pd.DataFrame(rows, columns=["player_tag", "name", "event", "points"])


# ---------------------------------------------------------------- Score

def season_donations(hist: pd.DataFrame) -> pd.Series:
    """Por jogador: o maior entre os donativos atuais e o total antes do último reinício.

    Evita que toda a gente pareça má nos primeiros dias de uma temporada.
    """
    out = {}
    for tag, g in hist.sort_values("taken_at").groupby("player_tag"):
        d = pd.to_numeric(g["donations"], errors="coerce").dropna().reset_index(drop=True)
        if d.empty:
            continue
        resets = d.index[d.diff() < 0]
        previous = d.iloc[resets[-1] - 1] if len(resets) else 0
        out[tag] = max(d.iloc[-1], previous)
    return pd.Series(out, dtype=float)


def contribution_scores(conn, weights=None, donation_target: int = 100, games_target: int = 4000,
                        wars_n: int = 10, raids_n: int = 4, games_n: int = 3,
                        min_wars: int = 2) -> pd.DataFrame:
    """Score de 0 a 100 por membro atual.

    Componentes sem dados ficam vazios e os pesos são redistribuídos pelos restantes.
    `coverage` diz que fração do peso total tem dados (para não decidir com base em pouco).
    """
    weights = weights or DEFAULT_WEIGHTS
    df = analytics.current_members(conn)
    if df.empty:
        return df
    hist = analytics.members_history(conn)
    tags = df["player_tag"]

    wars = analytics.player_war_stats(conn, last_n=wars_n)
    wars = wars[wars["wars"] >= min_wars].set_index("player_tag")
    # Metade por usar os ataques, metade pelas estrelas que fazem
    war = 0.5 * wars["use_rate"].astype(float) + 0.5 * wars["avg_stars"].astype(float).fillna(0) / 3
    df["war"] = tags.map(war)

    df["capital"] = tags.map(capital_stats(conn, raids_n).set_index("player_tag")["capital"])

    games = games_points(hist)
    events = sorted(games["event"].unique())[-games_n:]
    games = games[games["event"].isin(events)]
    ratio = (games["points"] / games_target).clip(0, 1)
    df["games"] = tags.map(ratio.groupby(games["player_tag"]).mean())

    if donation_target > 0:
        df["donations_score"] = tags.map((season_donations(hist) / donation_target).clip(0, 1))
    else:
        df["donations_score"] = float("nan")

    cols = {"war": "war", "capital": "capital", "games": "games", "donations": "donations_score"}
    parts = df[list(cols.values())].astype(float)
    w = pd.Series({cols[k]: float(v) for k, v in weights.items()})
    available = parts.notna().mul(w, axis=1).sum(axis=1)
    df["score"] = (parts.fillna(0).mul(w, axis=1).sum(axis=1) / available * 100).where(available > 0)
    df["coverage"] = available / w.sum() if w.sum() > 0 else 0.0
    tracked_since = hist.groupby("player_tag")["taken_at"].min()
    df["days_tracked"] = (hist["taken_at"].max() - df["player_tag"].map(tracked_since)).dt.total_seconds() / 86400
    return df.sort_values("score", ascending=False, na_position="last")


def candidates(scores: pd.DataFrame, promote_at: int = 75, review_below: int = 40,
               min_days: int = 14, min_coverage: float = 0.5):
    """Devolve (a promover, a avaliar). São sugestões: a decisão é do líder."""
    if scores.empty:
        return scores, scores
    enough = (scores["days_tracked"] >= min_days) & (scores["coverage"] >= min_coverage)

    promote = scores[enough & (scores["score"] >= promote_at)
                     & scores["role"].isin(["member", "admin"])]
    review = scores[enough & (scores["score"] < review_below) & (scores["role"] != "leader")].copy()
    review["reason"] = "score baixo"
    return promote, review
