"""Testes da Fase 1 com uma API simulada (sem rede nem chave)."""
import pandas as pd

import core.analytics as analytics
from collectors.clan import collect
from core.db import connect


class FakeApi:
    def __init__(self):
        self.members = []
        self.players = {}

    def clan(self, tag):
        return {
            "clanLevel": 12,
            "clanPoints": 40000,
            "warWins": 100,
            "warTies": 1,
            "warLosses": 20,
            "warWinStreak": 3,
            "memberList": self.members,
        }

    def player(self, tag):
        return self.players[tag]


def member(tag, name, role="member", donations=0, received=0, rank=1):
    return {
        "tag": tag, "name": name, "role": role, "trophies": 2000, "clanRank": rank,
        "donations": donations, "donationsReceived": received,
    }


def player(th=15, stars=100, attacks=50, capital=1000):
    return {
        "townHallLevel": th, "bestTrophies": 5000, "warStars": stars,
        "attackWins": attacks, "defenseWins": 10, "clanCapitalContributions": capital,
    }


def test_snapshots_events_and_members():
    api = FakeApi()
    conn = connect(":memory:")

    # Snapshot 1: Ana e Rui
    api.members = [member("#A", "Ana", "leader", 300, 50, 1), member("#R", "Rui", "member", 10, 400, 2)]
    api.players = {"#A": player(), "#R": player(th=13)}
    r1 = collect(api, conn, "#CLAN", now="2026-12-01T00:00:00+00:00")
    assert r1["members"] == 2
    assert r1["joined"] == [] and r1["left"] == []  # primeira recolha não gera eventos

    # Snapshot 2 (7 dias depois): Ana doou mais; Rui parado; Zé entrou
    api.members = [
        member("#A", "Ana", "leader", 500, 60, 1),
        member("#R", "Rui", "member", 10, 400, 2),
        member("#Z", "Zé", "member", 0, 0, 3),
    ]
    api.players["#Z"] = player(th=10)
    r2 = collect(api, conn, "#CLAN", now="2026-12-08T00:00:00+00:00")
    assert r2["joined"] == ["Zé"]

    # Snapshot 3: Rui saiu
    api.members = [member("#A", "Ana", "leader", 520, 60, 1), member("#Z", "Zé", "member", 0, 0, 2)]
    r3 = collect(api, conn, "#CLAN", now="2026-12-09T00:00:00+00:00")
    assert r3["left"] == ["Rui"]

    events = analytics.member_events(conn)
    assert set(events["event"]) == {"join", "leave"}

    # Rui já não está no último snapshot, logo não aparece na tabela atual
    df = analytics.current_members(conn)
    assert set(df["name"]) == {"Ana", "Zé"}

    ana = df[df["name"] == "Ana"].iloc[0]
    assert ana["role_label"] == "Líder"
    assert ana["th_level"] == 15
    assert ana["donation_ratio"] == 520 / 60

    ze = df[df["name"] == "Zé"].iloc[0]
    assert pd.isna(ze["donation_ratio"])  # sem doações recebidas não há rácio
