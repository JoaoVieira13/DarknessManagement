"""Recolhe um snapshot do clã e guarda-o na base de dados.

Uso:
    python -m collectors.clan              # uma recolha (ideal para cron)
    python -m collectors.clan --every 6   # recolhe de 6 em 6 horas, em ciclo
"""
import argparse
import logging
import time
from datetime import datetime, timezone

import core.config as config
from api.client import CocApi, CocApiError
from collectors.wars import parse_time
from core.db import connect

log = logging.getLogger("collect")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _games_points(player: dict) -> int | None:
    """Total de pontos de Jogos do Clã de sempre (conquista 'Games Champion')."""
    for a in player.get("achievements", []):
        if a.get("name") == "Games Champion":
            return a.get("value")
    return None


def collect_capital(api, conn, clan_tag: str) -> int:
    """Guarda os últimos raid weekends. Repetir é seguro: atualiza no sítio."""
    items = api.capital_raids(config.normalize_tag(clan_tag)).get("items", [])
    for raid in items:
        start = parse_time(raid["startTime"])
        conn.execute(
            "INSERT OR REPLACE INTO raids (start_time, end_time, state, total_loot) VALUES (?,?,?,?)",
            (start, parse_time(raid["endTime"]), raid.get("state"), raid.get("capitalTotalLoot")),
        )
        for m in raid.get("members", []):
            conn.execute(
                """INSERT OR REPLACE INTO raid_members
                   (start_time, player_tag, name, attacks, attack_limit, loot) VALUES (?,?,?,?,?,?)""",
                (start, m["tag"], m.get("name"), m.get("attacks", 0),
                 m.get("attackLimit", 5) + m.get("bonusAttackLimit", 0),
                 m.get("capitalResourcesLooted", 0)),
            )
    conn.commit()
    return len(items)


def collect(api, conn, clan_tag: str, fetch_players: bool = True, now: str | None = None) -> dict:
    """Faz uma recolha completa. `api` precisa de ter .clan(tag) e .player(tag)."""
    now = now or _now()
    clan_tag = config.normalize_tag(clan_tag)
    clan = api.clan(clan_tag)
    member_list = clan.get("memberList", [])

    cur = conn.execute(
        """INSERT INTO snapshots (taken_at, clan_tag, clan_level, clan_points, member_count,
                                  war_wins, war_ties, war_losses, war_win_streak)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            now,
            clan_tag,
            clan.get("clanLevel"),
            clan.get("clanPoints"),
            len(member_list),
            clan.get("warWins"),
            clan.get("warTies"),
            clan.get("warLosses"),
            clan.get("warWinStreak"),
        ),
    )
    snapshot_id = cur.lastrowid

    for m in member_list:
        extra = {}
        if fetch_players:
            try:
                extra = api.player(m["tag"])
            except CocApiError as exc:
                log.warning("Sem detalhes de %s (%s): %s", m.get("name"), m["tag"], exc)

        conn.execute(
            """INSERT INTO member_snapshots
               (snapshot_id, player_tag, name, role, th_level, trophies, best_trophies,
                clan_rank, donations, donations_received, war_stars, attack_wins,
                defense_wins, capital_contributions, games_points, last_online)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                snapshot_id,
                m["tag"],
                m.get("name"),
                m.get("role"),
                extra.get("townHallLevel"),
                m.get("trophies"),
                extra.get("bestTrophies"),
                m.get("clanRank"),
                m.get("donations"),
                m.get("donationsReceived"),
                extra.get("warStars"),
                extra.get("attackWins"),
                extra.get("defenseWins"),
                extra.get("clanCapitalContributions"),
                _games_points(extra),
                extra.get("lastOnline"),
            ),
        )

    joined, left = _update_members(conn, member_list, now)
    conn.commit()
    return {
        "snapshot_id": snapshot_id,
        "members": len(member_list),
        "joined": joined,
        "left": left,
    }


def _update_members(conn, member_list, now):
    """Atualiza a tabela `members` e regista entradas/saídas."""
    known = {r["player_tag"]: r for r in conn.execute("SELECT * FROM members")}
    first_run = len(known) == 0
    current = {m["tag"]: m for m in member_list}
    joined, left = [], []

    for tag, m in current.items():
        row = known.get(tag)
        if row is None:
            conn.execute(
                "INSERT INTO members (player_tag, name, first_seen, last_seen, in_clan) VALUES (?,?,?,?,1)",
                (tag, m.get("name"), now, now),
            )
            if not first_run:  # na primeira recolha toda a gente "entra", ignora
                conn.execute(
                    "INSERT INTO member_events (player_tag, name, event, at) VALUES (?,?,?,?)",
                    (tag, m.get("name"), "join", now),
                )
                joined.append(m.get("name"))
        else:
            if not row["in_clan"]:  # voltou ao clã
                conn.execute(
                    "INSERT INTO member_events (player_tag, name, event, at) VALUES (?,?,?,?)",
                    (tag, m.get("name"), "join", now),
                )
                joined.append(m.get("name"))
            conn.execute(
                "UPDATE members SET name=?, last_seen=?, in_clan=1 WHERE player_tag=?",
                (m.get("name"), now, tag),
            )

    for tag, row in known.items():
        if row["in_clan"] and tag not in current:
            conn.execute("UPDATE members SET in_clan=0 WHERE player_tag=?", (tag,))
            conn.execute(
                "INSERT INTO member_events (player_tag, name, event, at) VALUES (?,?,?,?)",
                (tag, row["name"], "leave", now),
            )
            left.append(row["name"])
    return joined, left


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--every", type=float, default=0, help="Repetir a cada N horas (0 = uma vez)")
    parser.add_argument("--no-players", action="store_true", help="Não pedir detalhes de cada jogador (mais rápido, sem TH)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not config.CLAN_TAG:
        raise SystemExit("CLAN_TAG em falta. Define-o no ficheiro .env.")

    api = CocApi(config.COC_TOKEN, config.API_BASE)
    conn = connect(config.DB_PATH)

    while True:
        try:
            result = collect(api, conn, config.CLAN_TAG, fetch_players=not args.no_players)
            log.info(
                "Snapshot #%s: %s membros | entraram: %s | saíram: %s",
                result["snapshot_id"],
                result["members"],
                ", ".join(result["joined"]) or "-",
                ", ".join(result["left"]) or "-",
            )
            try:
                log.info("Capital: %s raid weekends atualizados", collect_capital(api, conn, config.CLAN_TAG))
            except CocApiError as exc:
                log.warning("Capital falhou (o snapshot foi guardado): %s", exc)
        except CocApiError as exc:
            log.error("Recolha falhou: %s", exc)
            if not args.every:
                raise SystemExit(1)
        if not args.every:
            break
        time.sleep(args.every * 3600)


if __name__ == "__main__":
    main()
