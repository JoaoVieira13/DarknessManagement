"""Testes da Fase 2 (guerras e CWL) com uma API simulada."""
import pytest

import core.analytics as analytics
from api.client import CocApiError
from collectors.wars import collect_wars, parse_time
from core.db import connect

OURS = "#CLAN"
OPP = "#OPP"


def war_payload(state, attacks_ours=(), attacks_opp=(), ours_as_opponent=False,
                prep="20261209T100000.000Z", start="20261210T100000.000Z", end="20261211T100000.000Z"):
    """Alinhamento fixo: A(TH15) B(TH14) C(TH13) contra X(TH16) Y(TH14) Z(TH13). 2 ataques por membro."""
    def team(tag, name, roster, attacks, stars, destruction):
        members = []
        for i, (ptag, pname, th) in enumerate(roster, start=1):
            mine = [a for a in attacks if a["attackerTag"] == ptag]
            members.append({"tag": ptag, "name": pname, "townhallLevel": th, "mapPosition": i,
                            "attacks": mine or None})
        return {"tag": tag, "name": name, "stars": stars, "destructionPercentage": destruction,
                "attacks": len(attacks), "members": members}

    ours = team(OURS, "Nós", [("#A", "Ana", 15), ("#B", "Bia", 14), ("#C", "Cris", 13)], attacks_ours, 5, 80.0)
    opp = team(OPP, "Eles", [("#X", "Xavi", 16), ("#Y", "Yuri", 14), ("#Z", "Zeca", 13)], attacks_opp, 3, 60.0)
    clan, opponent = (opp, ours) if ours_as_opponent else (ours, opp)
    return {"state": state, "teamSize": 3, "attacksPerMember": 2, "preparationStartTime": prep,
            "startTime": start, "endTime": end, "clan": clan, "opponent": opponent}


def atk(order, attacker, defender, stars, destruction):
    return {"order": order, "attackerTag": attacker, "defenderTag": defender, "stars": stars,
            "destructionPercentage": destruction, "duration": 100}


OUR_ATTACKS = [
    atk(1, "#A", "#X", 2, 70.0),   # TH15 -> TH16: a subir
    atk(2, "#A", "#Y", 3, 100.0),  # TH15 -> TH14: a descer
    atk(3, "#B", "#Y", 3, 100.0),  # TH14 -> TH14: igual
]
OPP_ATTACKS = [atk(4, "#X", "#A", 1, 40.0)]


class FakeApi:
    def __init__(self):
        self.war = {"state": "notInWar"}
        self.group = None
        self.cwl_wars = {}
        self.cwl_calls = []
        self.private = False

    def current_war(self, tag):
        if self.private:
            raise CocApiError("403", status=403, reason="accessDenied")
        return self.war

    def cwl_group(self, tag):
        if self.group is None:
            raise CocApiError("404", status=404, reason="notFound")
        return self.group

    def cwl_war(self, war_tag):
        self.cwl_calls.append(war_tag)
        return self.cwl_wars[war_tag]


def test_parse_time():
    assert parse_time("20261213T103800.000Z") == "2026-12-13T10:38:00+00:00"
    assert parse_time(None) is None


def test_war_lifecycle_is_idempotent_and_stats_are_right():
    api, conn = FakeApi(), connect(":memory:")

    # Guerra a decorrer
    api.war = war_payload("inWar", OUR_ATTACKS, OPP_ATTACKS)
    s = collect_wars(api, conn, OURS, now="2026-12-10T20:00:00+00:00")
    assert s["war_state"] == "inWar"
    war, lineup = analytics.live_war(conn)
    assert war["state"] == "inWar" and war["final"] == 0
    pending = lineup[lineup["left"] > 0].set_index("name")["left"].to_dict()
    assert pending == {"Ana": 0, "Bia": 1, "Cris": 2} or pending == {"Bia": 1, "Cris": 2}

    # Mesma guerra, agora terminada: atualiza no sítio, não duplica
    api.war = war_payload("warEnded", OUR_ATTACKS, OPP_ATTACKS)
    collect_wars(api, conn, OURS, now="2026-12-11T11:00:00+00:00")
    collect_wars(api, conn, OURS, now="2026-12-11T12:00:00+00:00")  # repetir é seguro
    wars = analytics.wars_df(conn)
    assert len(wars) == 1
    assert wars.iloc[0]["final"] == 1 and wars.iloc[0]["result"] == "win"
    assert conn.execute("SELECT COUNT(*) FROM war_attacks").fetchone()[0] == 4  # 3 nossos + 1 deles
    assert analytics.live_war(conn) == (None, None)

    stats = analytics.player_war_stats(conn, last_n=10).set_index("name")
    ana, bia, cris = stats.loc["Ana"], stats.loc["Bia"], stats.loc["Cris"]
    assert (ana["available"], ana["used"], ana["missed"]) == (2, 2, 0)
    assert (ana["up"], ana["same"], ana["down"]) == (1, 0, 1)
    assert ana["avg_stars"] == 2.5 and ana["three_stars"] == 1
    assert (bia["used"], bia["missed"], bia["same"]) == (1, 1, 1)
    assert (cris["used"], cris["missed"]) == (0, 2)
    assert cris["avg_stars"] != cris["avg_stars"]  # NaN: nunca atacou
    # Quem mais falha aparece primeiro
    assert stats.index[0] == "Cris"


def test_cwl_swaps_sides_and_skips_known_wars():
    api, conn = FakeApi(), connect(":memory:")
    api.group = {"season": "2026-12", "state": "inWar",
                 "rounds": [{"warTags": ["#W1", "#W2"]}, {"warTags": ["#0", "#0"]}]}
    other = war_payload("warEnded", [], [])
    other["clan"]["tag"], other["opponent"]["tag"] = "#E1", "#E2"  # guerra entre outros clãs
    api.cwl_wars = {
        "#W1": other,
        "#W2": war_payload("warEnded", OUR_ATTACKS, OPP_ATTACKS, ours_as_opponent=True),
    }
    s = collect_wars(api, conn, OURS, now="2026-12-05T10:00:00+00:00")
    assert s["cwl_wars"] == 1 and s["cwl_season"] == "2026-12"

    wars = analytics.wars_df(conn)
    assert len(wars) == 1 and wars.iloc[0]["kind"] == "cwl" and wars.iloc[0]["cwl_round"] == 1
    # Mesmo aparecendo como "opponent" na API, os nossos ataques ficam do lado 'clan'
    assert len(analytics.attacks_df(conn)) == 3

    calls = len(api.cwl_calls)
    collect_wars(api, conn, OURS, now="2026-12-05T11:00:00+00:00")
    assert len(api.cwl_calls) == calls  # W1 (alheia) e W2 (final) não são pedidas outra vez


def test_cwl_war_is_not_stored_twice_via_currentwar():
    """Se currentwar devolver a guerra de CWL (1 ataque por membro), não a duplicamos como guerra normal."""
    api, conn = FakeApi(), connect(":memory:")
    cwl_like = war_payload("inWar", [], [])
    cwl_like["attacksPerMember"] = 1
    api.war = cwl_like
    collect_wars(api, conn, OURS)
    assert analytics.wars_df(conn).empty


def test_private_war_log_does_not_crash():
    api, conn = FakeApi(), connect(":memory:")
    api.private = True
    s = collect_wars(api, conn, OURS)
    assert s["war_log_private"] is True
    assert analytics.wars_df(conn).empty


def test_stats_empty_without_finished_wars():
    conn = connect(":memory:")
    assert analytics.player_war_stats(conn).empty
