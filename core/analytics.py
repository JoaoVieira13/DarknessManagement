"""Cálculos sobre os snapshots (independentes do Streamlit, para serem testáveis)."""
import pandas as pd

from core.db import read_sql

ROLE_LABELS = {
    "leader": "Líder",
    "coLeader": "Co-líder",
    "admin": "Ancião",
    "member": "Membro",
}


def clan_history(conn) -> pd.DataFrame:
    df = read_sql("SELECT * FROM snapshots ORDER BY taken_at", conn)
    df["taken_at"] = pd.to_datetime(df["taken_at"])
    return df


def members_history(conn) -> pd.DataFrame:
    df = read_sql(
        """SELECT ms.*, s.taken_at FROM member_snapshots ms
           JOIN snapshots s ON s.id = ms.snapshot_id
           ORDER BY ms.player_tag, s.taken_at""",
        conn,
    )
    df["taken_at"] = pd.to_datetime(df["taken_at"])
    return df


def last_activity(hist: pd.DataFrame) -> pd.DataFrame:
    """Mantida por compatibilidade interna. Devolve tracked_since por jogador."""
    if hist.empty:
        return pd.DataFrame(columns=["player_tag", "tracked_since"])
    tracked = hist.groupby("player_tag")["taken_at"].min().rename("tracked_since")
    return tracked.reset_index()


def current_members(conn) -> pd.DataFrame:
    """Estado atual de cada membro + rácio de donativos."""
    hist = members_history(conn)
    if hist.empty:
        return pd.DataFrame()

    latest_time = hist["taken_at"].max()
    latest = hist[hist["taken_at"] == latest_time].copy()

    received = latest["donations_received"]
    latest["donation_ratio"] = (latest["donations"] / received).where(received > 0)
    latest["role_label"] = latest["role"].map(ROLE_LABELS).fillna(latest["role"])
    return latest.sort_values("clan_rank")


def member_events(conn) -> pd.DataFrame:
    df = read_sql("SELECT * FROM member_events ORDER BY at DESC", conn)
    if not df.empty:
        df["at"] = pd.to_datetime(df["at"])
    return df


def donation_seasons(hist: pd.DataFrame, reset_threshold: float = 0.7) -> pd.DataFrame:
    """Divide o histórico de doações em temporadas e devolve o total por jogador por temporada."""
    if hist.empty:
        return pd.DataFrame(columns=["player_tag", "name", "season", "donations"])

    hist = hist.sort_values("taken_at")
    clan_totals = hist.groupby("taken_at")["donations"].sum()
    pct_change = clan_totals.pct_change()
    reset_times = set(pct_change[pct_change < -reset_threshold].index)

    times = sorted(clan_totals.index)
    season_map = {}
    season_start = times[0]
    for t in times:
        if t in reset_times:
            season_start = t
        season_map[t] = season_start

    hist = hist.copy()
    hist["season"] = hist["taken_at"].map(season_map)

    rows = []
    for (tag, season), g in hist.groupby(["player_tag", "season"]):
        g = g.sort_values("taken_at")
        vals = pd.to_numeric(g["donations"], errors="coerce").dropna()
        if vals.empty:
            continue
        total = int(vals.max())
        name = g["name"].iloc[-1]
        rows.append({"player_tag": tag, "name": name, "season": season, "donations": total})

    return pd.DataFrame(rows)


def donation_season_summary(hist: pd.DataFrame, reset_threshold: float = 0.7) -> pd.DataFrame:
    """Resumo por temporada: total do clã, top doador, média por membro."""
    seasons = donation_seasons(hist, reset_threshold)
    if seasons.empty:
        return pd.DataFrame(columns=["season", "clan_total", "avg_per_member", "top_donor", "top_donations", "members"])

    summary = seasons.groupby("season").agg(
        clan_total=("donations", "sum"),
        avg_per_member=("donations", "mean"),
        members=("player_tag", "nunique"),
    ).reset_index()

    top = seasons.loc[seasons.groupby("season")["donations"].idxmax(), ["season", "name", "donations"]]
    top = top.rename(columns={"name": "top_donor", "donations": "top_donations"})
    return summary.merge(top, on="season").sort_values("season", ascending=False)


# ---------------------------------------------------------------- Guerras

KIND_LABELS = {"war": "Guerra", "cwl": "CWL"}
RESULT_LABELS = {"win": "✅ Vitória", "lose": "❌ Derrota", "tie": "➖ Empate"}


def wars_df(conn, kind: str | None = None) -> pd.DataFrame:
    df = read_sql("SELECT * FROM wars ORDER BY start_time DESC, id DESC", conn)
    if df.empty:
        return df
    if kind:
        df = df[df["kind"] == kind]
    for col in ("preparation_start", "start_time", "end_time", "updated_at"):
        df[col] = pd.to_datetime(df[col])
    return df


def attacks_df(conn) -> pd.DataFrame:
    return read_sql(
        """SELECT a.*, w.kind, w.start_time,
                  am.name AS attacker_name, am.th_level AS attacker_th, am.map_position AS attacker_pos,
                  dm.th_level AS defender_th, dm.map_position AS defender_pos
           FROM war_attacks a
           JOIN wars w ON w.id = a.war_id
           LEFT JOIN war_members am
                  ON am.war_id = a.war_id AND am.side = a.side AND am.player_tag = a.attacker_tag
           LEFT JOIN war_members dm
                  ON dm.war_id = a.war_id AND dm.player_tag = a.defender_tag
                 AND dm.side = CASE a.side WHEN 'clan' THEN 'opponent' ELSE 'clan' END
           WHERE a.side = 'clan'""",
        conn,
    )


STAT_COLUMNS = ["player_tag", "name", "th_level", "wars", "available", "used", "missed", "use_rate",
                "stars", "avg_stars", "avg_destruction", "three_stars", "up", "same", "down"]


def player_war_stats(conn, last_n: int = 10, kind: str | None = None) -> pd.DataFrame:
    wars = wars_df(conn, kind)
    if wars.empty:
        return pd.DataFrame(columns=STAT_COLUMNS)
    wars = wars[wars["final"] == 1].head(last_n)
    if wars.empty:
        return pd.DataFrame(columns=STAT_COLUMNS)
    ids = wars["id"].tolist()
    marks = ",".join("?" * len(ids))

    lineup = read_sql(
        f"""SELECT wm.*, w.attacks_per_member FROM war_members wm
            JOIN wars w ON w.id = wm.war_id
            WHERE wm.side = 'clan' AND wm.war_id IN ({marks})
            ORDER BY w.start_time""",
        conn,
        params=tuple(ids),
    )
    base = lineup.groupby("player_tag").agg(
        name=("name", "last"),
        th_level=("th_level", "last"),
        wars=("war_id", "nunique"),
        available=("attacks_per_member", "sum"),
    ).reset_index()

    atk = attacks_df(conn)
    atk = atk[atk["war_id"].isin(ids)]
    if atk.empty:
        atk_stats = pd.DataFrame(columns=["player_tag", "used", "stars", "avg_destruction", "three_stars", "up", "same", "down"])
    else:
        atk = atk.assign(
            three=atk["stars"] == 3,
            up=atk["defender_th"] > atk["attacker_th"],
            same=atk["defender_th"] == atk["attacker_th"],
            down=atk["defender_th"] < atk["attacker_th"],
        )
        atk_stats = (
            atk.groupby("attacker_tag")
            .agg(used=("attack_order", "count"), stars=("stars", "sum"),
                 avg_destruction=("destruction", "mean"), three_stars=("three", "sum"),
                 up=("up", "sum"), same=("same", "sum"), down=("down", "sum"))
            .rename_axis("player_tag")
            .reset_index()
        )

    out = base.merge(atk_stats, on="player_tag", how="left")
    for col in ("used", "stars", "three_stars", "up", "same", "down"):
        out[col] = out[col].fillna(0).astype(int)
    out["missed"] = (out["available"] - out["used"]).clip(lower=0)
    out["use_rate"] = out["used"] / out["available"]
    out["avg_stars"] = (out["stars"] / out["used"]).where(out["used"] > 0)
    return out.sort_values(["missed", "avg_stars"], ascending=[False, True])[STAT_COLUMNS].reset_index(drop=True)


def live_war(conn):
    df = wars_df(conn)
    if df.empty:
        return None, None
    df = df[df["final"] == 0]
    if df.empty:
        return None, None
    war = df.iloc[0]
    lineup = read_sql(
        """SELECT wm.player_tag, wm.name, wm.th_level, wm.map_position,
                  (SELECT COUNT(*) FROM war_attacks a
                    WHERE a.war_id = wm.war_id AND a.side = 'clan' AND a.attacker_tag = wm.player_tag) AS used,
                  (SELECT COALESCE(SUM(a.stars), 0) FROM war_attacks a
                    WHERE a.war_id = wm.war_id AND a.side = 'clan' AND a.attacker_tag = wm.player_tag) AS stars
           FROM war_members wm
           WHERE wm.war_id = ? AND wm.side = 'clan'
           ORDER BY wm.map_position""",
        conn,
        params=(int(war["id"]),),
    )
    lineup["left"] = (war["attacks_per_member"] - lineup["used"]).clip(lower=0)
    return war, lineup
