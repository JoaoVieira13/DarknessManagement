"""Recrutamento: avaliar jogadores pela tag e acompanhar candidatos."""
from datetime import datetime, timezone

import pandas as pd

from core import analytics
from core.config import normalize_tag
from api.client import CocApiError

STATUSES = ["a avaliar", "convidado", "entrou", "recusado"]

SCHEMA = """CREATE TABLE IF NOT EXISTS recruits (
    player_tag TEXT PRIMARY KEY, name TEXT, th_level INTEGER, war_stars INTEGER,
    capital INTEGER, games INTEGER, donations INTEGER, heroes INTEGER,
    war_preference TEXT, clan_name TEXT, status TEXT NOT NULL DEFAULT 'a avaliar',
    updated_at TEXT NOT NULL)"""

FIELDS = ["name", "th_level", "war_stars", "capital", "games", "donations", "heroes",
          "war_preference", "clan_name", "updated_at"]


def evaluate(api, conn, tag: str) -> str:
    """Pede o perfil à API e guarda/atualiza o candidato. Mantém o estado já definido."""
    conn.execute(SCHEMA)
    tag = normalize_tag(tag)
    p = api.player(tag)
    games = next((a.get("value") for a in p.get("achievements", []) if a.get("name") == "Games Champion"), None)
    heroes = sum(h.get("level", 0) for h in p.get("heroes", []) if h.get("village") == "home")
    values = [p.get("name"), p.get("townHallLevel"), p.get("warStars"), p.get("clanCapitalContributions"),
              games, p.get("donations"), heroes, p.get("warPreference"), (p.get("clan") or {}).get("name"),
              datetime.now(timezone.utc).isoformat(timespec="seconds")]
    conn.execute(
        f"INSERT INTO recruits (player_tag, {','.join(FIELDS)}) VALUES ({','.join('?' * 11)}) "
        f"ON CONFLICT(player_tag) DO UPDATE SET {','.join(f'{f}=excluded.{f}' for f in FIELDS)}",
        [tag, *values],
    )
    conn.commit()
    return p.get("name")


def scan(api, country_code: str, own_tag: str, min_th=1, min_donations=0, min_trophies=0,
         max_clans=50, min_clan_points=0, max_clan_points=0, progress=None) -> pd.DataFrame:
    """Percorre clãs de um país e devolve os membros que cumprem os mínimos."""
    code = country_code.strip().upper()
    location = next((l for l in api.locations() if l.get("isCountry") and l.get("countryCode") == code), None)
    if location is None:
        raise ValueError(f"País desconhecido: {code}")
    clans = api.search_clans(location["id"], max_clans, min_clan_points, max_clan_points)
    found = {}
    for i, c in enumerate(clans, start=1):
        if progress:
            progress(i / len(clans))
        if c["tag"] == normalize_tag(own_tag or "#"):
            continue
        try:
            members = api.clan(c["tag"]).get("memberList", [])
        except CocApiError:
            continue
        for m in members:
            donations, trophies = m.get("donations", 0), m.get("trophies", 0)
            if m.get("role") == "leader" or donations < min_donations or trophies < min_trophies:
                continue
            th = m.get("townHallLevel")
            if th is None:
                try:
                    th = api.player(m["tag"]).get("townHallLevel")
                except CocApiError:
                    continue
            if th is not None and th >= min_th:
                found[m["tag"]] = (m["tag"], m.get("name"), th, donations, trophies, c.get("name"), c.get("clanPoints", 0))
    cols = ["player_tag", "name", "th_level", "donations", "trophies", "clan_name", "clan_points"]
    return pd.DataFrame(found.values(), columns=cols).sort_values(["th_level", "donations"], ascending=False)


def recruits(conn) -> pd.DataFrame:
    """Candidatos, comparados com a mediana dos teus membros do mesmo TH (100% = igual)."""
    from core.db import read_sql
    conn.execute(SCHEMA)
    df = read_sql("SELECT * FROM recruits", conn)
    if df.empty:
        return df
    members = analytics.current_members(conn)
    for col, mine, label in (("war_stars", "war_stars", "vs_war"), ("capital", "capital_contributions", "vs_capital")):
        values = []
        for r in df.itertuples():
            same = pd.to_numeric(members.loc[members["th_level"] == r.th_level, mine], errors="coerce") if len(members) else pd.Series(dtype=float)
            median = same.median()
            value = getattr(r, col)
            values.append(value / median * 100 if pd.notna(median) and median > 0 and pd.notna(value) else None)
        df[label] = values
    return df.sort_values("vs_war", ascending=False, na_position="last")


def set_status(conn, tag: str, status: str):
    conn.execute("UPDATE recruits SET status=? WHERE player_tag=?", (status, tag))
    conn.commit()


def former_members(conn) -> pd.DataFrame:
    from core.db import read_sql
    return read_sql(
        "SELECT name, player_tag, last_seen FROM members WHERE in_clan=0 ORDER BY last_seen DESC", conn)


def strong_opponents(conn) -> pd.DataFrame:
    from core.db import read_sql
    return read_sql(
        """SELECT m.name, a.attacker_tag AS player_tag, MAX(m.th_level) AS th,
                  COUNT(*) AS attacks, ROUND(AVG(a.stars), 2) AS avg_stars
           FROM war_attacks a JOIN war_members m
             ON m.war_id=a.war_id AND m.side=a.side AND m.player_tag=a.attacker_tag
           WHERE a.side='opponent' GROUP BY a.attacker_tag
           HAVING AVG(a.stars) >= 2.5 ORDER BY avg_stars DESC, th DESC LIMIT 20""", conn)
