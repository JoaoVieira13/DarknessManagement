"""Recolhe a guerra atual e a CWL e guarda os ataques na base de dados.

Os dados de guerra são efémeros, por isso convém correr isto com frequência (de hora a hora).
É seguro repetir: cada guerra é atualizada no sítio, nunca duplicada.

Uso:
    python -m collectors.wars              # uma recolha (ideal para cron)
    python -m collectors.wars --every 1    # repete de 1 em 1 hora
"""
import argparse
import logging
import time
from datetime import datetime, timezone

import core.config as config
from api.client import CocApi, CocApiError
from core.db import connect

log = logging.getLogger("collect_wars")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_time(value: str | None) -> str | None:
    """'20261213T103800.000Z' -> '2026-12-13T10:38:00+00:00'."""
    if not value:
        return None
    dt = datetime.strptime(value, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)
    return dt.isoformat(timespec="seconds")


def _result(us: dict, them: dict) -> str:
    if us.get("stars", 0) != them.get("stars", 0):
        return "win" if us.get("stars", 0) > them.get("stars", 0) else "lose"
    a, b = us.get("destructionPercentage", 0), them.get("destructionPercentage", 0)
    if a != b:
        return "win" if a > b else "lose"
    return "tie"


def save_war(conn, clan_tag, war, kind, war_key, cwl_season=None, cwl_round=None, now=None):
    """Guarda (ou atualiza) uma guerra. Devolve o id, ou None se não for do nosso clã / não houver guerra."""
    now = now or _now()
    state = war.get("state")
    if state in (None, "notInWar"):
        return None

    clan_side, opp_side = war.get("clan") or {}, war.get("opponent") or {}
    if clan_side.get("tag") == clan_tag:
        us, them = clan_side, opp_side
    elif opp_side.get("tag") == clan_tag:  # na CWL podemos aparecer como "opponent"
        us, them = opp_side, clan_side
    else:
        return None

    final = 1 if state == "warEnded" else 0
    result = _result(us, them) if final else None
    values = (
        kind, cwl_season, cwl_round, state, final,
        war.get("teamSize"), war.get("attacksPerMember"),
        parse_time(war.get("preparationStartTime")), parse_time(war.get("startTime")),
        parse_time(war.get("endTime")),
        them.get("tag"), them.get("name"),
        us.get("stars"), us.get("destructionPercentage"), us.get("attacks"),
        them.get("stars"), them.get("destructionPercentage"), them.get("attacks"),
        result, now,
    )

    row = conn.execute("SELECT id FROM wars WHERE war_key=?", (war_key,)).fetchone()
    if row:
        war_id = row["id"]
        conn.execute(
            """UPDATE wars SET kind=?, cwl_season=?, cwl_round=?, state=?, final=?, team_size=?,
               attacks_per_member=?, preparation_start=?, start_time=?, end_time=?,
               opponent_tag=?, opponent_name=?, clan_stars=?, clan_destruction=?, clan_attacks=?,
               opp_stars=?, opp_destruction=?, opp_attacks=?, result=?, updated_at=?
               WHERE id=?""",
            values + (war_id,),
        )
    else:
        cur = conn.execute(
            """INSERT INTO wars (kind, cwl_season, cwl_round, state, final, team_size,
               attacks_per_member, preparation_start, start_time, end_time, opponent_tag,
               opponent_name, clan_stars, clan_destruction, clan_attacks, opp_stars,
               opp_destruction, opp_attacks, result, updated_at, war_key)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            values + (war_key,),
        )
        war_id = cur.lastrowid

    # Recria alinhamento e ataques (idempotente)
    conn.execute("DELETE FROM war_members WHERE war_id=?", (war_id,))
    conn.execute("DELETE FROM war_attacks WHERE war_id=?", (war_id,))
    for side, team in (("clan", us), ("opponent", them)):
        for m in team.get("members", []) or []:
            conn.execute(
                "INSERT INTO war_members (war_id, side, player_tag, name, th_level, map_position) VALUES (?,?,?,?,?,?)",
                (war_id, side, m["tag"], m.get("name"), m.get("townhallLevel"), m.get("mapPosition")),
            )
            for a in m.get("attacks", []) or []:
                conn.execute(
                    """INSERT OR REPLACE INTO war_attacks
                       (war_id, attack_order, side, attacker_tag, defender_tag, stars, destruction, duration)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (war_id, a["order"], side, a["attackerTag"], a["defenderTag"],
                     a.get("stars"), a.get("destructionPercentage"), a.get("duration")),
                )
    return war_id


def collect_wars(api, conn, clan_tag: str, now: str | None = None) -> dict:
    clan_tag = config.normalize_tag(clan_tag)
    now = now or _now()
    summary = {"war_state": None, "war_log_private": False, "cwl_wars": 0, "cwl_season": None}

    # --- Guerra normal ---
    try:
        war = api.current_war(clan_tag)
    except CocApiError as exc:
        if exc.status == 403:
            summary["war_log_private"] = True
            log.warning("War log privado: não consigo ler a guerra atual. Torna-o público no jogo.")
        else:
            log.error("Erro ao ler a guerra atual: %s", exc)
    else:
        summary["war_state"] = war.get("state")
        # Guerras normais têm sempre 2 ataques; 1 ataque = guerra de CWL (tratada abaixo).
        if war.get("state") not in (None, "notInWar") and war.get("attacksPerMember") != 1:
            key = f"war|{clan_tag}|{war.get('preparationStartTime') or war.get('startTime')}"
            save_war(conn, clan_tag, war, "war", key, now=now)

    # --- CWL ---
    try:
        group = api.cwl_group(clan_tag)
    except CocApiError as exc:
        if exc.status not in (403, 404):
            log.error("Erro ao ler a CWL: %s", exc)
        group = None

    if group:
        season = group.get("season")
        summary["cwl_season"] = season
        for round_no, rnd in enumerate(group.get("rounds", []), start=1):
            for war_tag in rnd.get("warTags", []):
                if war_tag == "#0":  # ronda ainda não definida
                    continue
                seen = conn.execute("SELECT is_ours, final FROM cwl_tags WHERE war_tag=?", (war_tag,)).fetchone()
                if seen and (not seen["is_ours"] or seen["final"]):
                    continue
                try:
                    cwl_war = api.cwl_war(war_tag)
                except CocApiError as exc:
                    log.warning("Falhou %s: %s", war_tag, exc)
                    continue
                war_id = save_war(
                    conn, clan_tag, cwl_war, "cwl", f"cwl|{war_tag}",
                    cwl_season=season, cwl_round=round_no, now=now,
                )
                is_ours = war_id is not None
                final = 1 if is_ours and cwl_war.get("state") == "warEnded" else 0
                conn.execute(
                    "INSERT OR REPLACE INTO cwl_tags (war_tag, is_ours, final) VALUES (?,?,?)",
                    (war_tag, int(is_ours), final),
                )
                if is_ours:
                    summary["cwl_wars"] += 1

    conn.commit()
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--every", type=float, default=0, help="Repetir a cada N horas (0 = uma vez)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not config.CLAN_TAG:
        raise SystemExit("CLAN_TAG em falta. Define-o no ficheiro .env.")

    api = CocApi(config.COC_TOKEN, config.API_BASE)
    conn = connect(config.DB_PATH)

    while True:
        try:
            s = collect_wars(api, conn, config.CLAN_TAG)
            log.info(
                "Guerra: %s | CWL %s: %s guerras nossas atualizadas%s",
                s["war_state"] or "-", s["cwl_season"] or "-", s["cwl_wars"],
                " | WAR LOG PRIVADO" if s["war_log_private"] else "",
            )
        except CocApiError as exc:
            log.error("Recolha falhou: %s", exc)
            if not args.every:
                raise SystemExit(1)
        if not args.every:
            break
        time.sleep(args.every * 3600)


if __name__ == "__main__":
    main()
