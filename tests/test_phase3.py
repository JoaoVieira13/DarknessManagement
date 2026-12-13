"""Testes da Fase 3 (Capital, Jogos, score) com uma API simulada."""
import sqlite3

import pytest

import core.score as score
from collectors.clan import collect, collect_capital
from core.db import connect
from tests.test_phase1 import FakeApi, member, player


def with_games(points):
    return {**player(), "achievements": [{"name": "Games Champion", "value": points}]}


def raid(state, start, end, members):
    return {"state": state, "startTime": start, "endTime": end, "capitalTotalLoot": 1000,
            "members": [{"tag": t, "name": t, "attacks": a, "attackLimit": 5, "bonusAttackLimit": 1,
                         "capitalResourcesLooted": a * 100} for t, a in members]}


class Api(FakeApi):
    raids = []

    def capital_raids(self, tag):
        return {"items": self.raids}


def setup():
    api, conn = Api(), connect(":memory:")
    api.members = [member("#A", "Ana", donations=500), member("#R", "Rui", donations=0, rank=2)]
    api.players = {"#A": with_games(10000), "#R": with_games(2000)}
    collect(api, conn, "#CLAN", now="2026-11-20T00:00:00+00:00")
    api.players = {"#A": with_games(14000), "#R": with_games(2000)}
    collect(api, conn, "#CLAN", now="2026-11-29T00:00:00+00:00")
    api.raids = [
        raid("ended", "20261127T070000.000Z", "20261130T070000.000Z", [("#A", 6)]),
        raid("ended", "20261106T070000.000Z", "20261109T070000.000Z", [("#A", 3)]),
    ]
    collect_capital(api, conn, "#CLAN")
    collect_capital(api, conn, "#CLAN")  # repetir é seguro
    return api, conn


def test_capital_counts_absences_only_since_tracked():
    _, conn = setup()
    stats = score.capital_stats(conn).set_index("player_tag")
    assert stats.loc["#A", "weekends"] == 2 and stats.loc["#A", "capital"] == 0.75
    # Rui: o weekend de 6/nov é anterior ao histórico, só conta o de 27/nov
    assert stats.loc["#R", "weekends"] == 1 and stats.loc["#R", "capital"] == 0


def test_games_and_score():
    _, conn = setup()
    scores = score.contribution_scores(conn, donation_target=100).set_index("name")
    assert scores.loc["Ana", "games"] == 1 and scores.loc["Rui", "games"] == 0
    # Sem guerras: os 40 pontos de peso são redistribuídos
    assert scores.loc["Ana", "coverage"] == pytest.approx(0.6)
    assert scores.loc["Ana", "score"] == pytest.approx((25 * 0.75 + 15 + 20) / 60 * 100)
    assert scores.loc["Rui", "score"] == 0

    # Ana tem 9 dias seguidos (20-nov a 29-nov), Rui igual
    assert scores.loc["Ana", "days_tracked"] == pytest.approx(9, abs=1)

    promote, review = score.candidates(scores.reset_index(), min_days=7)
    assert list(promote["name"]) == ["Ana"] and list(review["name"]) == ["Rui"]
    promote, review = score.candidates(scores.reset_index(), min_days=60)
    assert promote.empty and review.empty


def test_old_database_is_migrated(tmp_path):
    path = tmp_path / "old.db"
    connect(path).close()
    raw = sqlite3.connect(path)
    raw.execute("ALTER TABLE member_snapshots DROP COLUMN games_points")
    raw.close()
    cols = [r["name"] for r in connect(path).execute("PRAGMA table_info(member_snapshots)")]
    assert "games_points" in cols
