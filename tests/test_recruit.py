import core.recruit as recruit
from core.db import connect


class Api:
    def player(self, tag):
        return {"name": "Novo", "townHallLevel": 15, "warStars": 500,
                "heroes": [{"level": 80, "village": "home"}, {"level": 30, "village": "builderBase"}]}


def test_evaluate_keeps_status():
    conn = connect(":memory:")
    recruit.evaluate(Api(), conn, "abc")
    recruit.set_status(conn, "#ABC", "convidado")
    recruit.evaluate(Api(), conn, "#ABC")
    row = recruit.recruits(conn).iloc[0]
    assert len(recruit.recruits(conn)) == 1 and row["status"] == "convidado" and row["heroes"] == 80


class ScanApi:
    def locations(self):
        return [{"id": 1, "isCountry": True, "countryCode": "PT"}]

    def search_clans(self, location_id, limit):
        return [{"tag": "#X", "name": "Outro"}, {"tag": "#MEU", "name": "Meu"}]

    def clan(self, tag):
        assert tag == "#X"
        base = {"role": "member", "trophies": 3000, "townHallLevel": 15}
        return {"memberList": [{**base, "tag": "#1", "name": "Bom", "donations": 900},
                               {**base, "tag": "#2", "name": "Pouco", "donations": 5}]}


def test_scan_filters():
    df = recruit.scan(ScanApi(), "pt", "#MEU", min_th=13, min_donations=200)
    assert list(df["name"]) == ["Bom"]
