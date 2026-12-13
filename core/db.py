"""Base de dados SQLite: schema e ligação."""
import sqlite3
from pathlib import Path

import pandas as pd
import requests

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    taken_at TEXT NOT NULL,
    clan_tag TEXT NOT NULL,
    clan_level INTEGER,
    clan_points INTEGER,
    member_count INTEGER,
    war_wins INTEGER,
    war_ties INTEGER,
    war_losses INTEGER,
    war_win_streak INTEGER
);

CREATE TABLE IF NOT EXISTS member_snapshots (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    player_tag TEXT NOT NULL,
    name TEXT,
    role TEXT,
    th_level INTEGER,
    trophies INTEGER,
    best_trophies INTEGER,
    clan_rank INTEGER,
    donations INTEGER,
    donations_received INTEGER,
    war_stars INTEGER,
    attack_wins INTEGER,
    defense_wins INTEGER,
    capital_contributions INTEGER,
    games_points INTEGER,
    last_online TEXT,
    PRIMARY KEY (snapshot_id, player_tag)
);

CREATE TABLE IF NOT EXISTS members (
    player_tag TEXT PRIMARY KEY,
    name TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    in_clan INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS member_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_tag TEXT NOT NULL,
    name TEXT,
    event TEXT NOT NULL CHECK (event IN ('join', 'leave')),
    at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ms_player ON member_snapshots(player_tag);

CREATE TABLE IF NOT EXISTS wars (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    war_key TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('war', 'cwl')),
    cwl_season TEXT,
    cwl_round INTEGER,
    state TEXT NOT NULL,
    final INTEGER NOT NULL DEFAULT 0,
    team_size INTEGER,
    attacks_per_member INTEGER,
    preparation_start TEXT,
    start_time TEXT,
    end_time TEXT,
    opponent_tag TEXT,
    opponent_name TEXT,
    clan_stars INTEGER,
    clan_destruction REAL,
    clan_attacks INTEGER,
    opp_stars INTEGER,
    opp_destruction REAL,
    opp_attacks INTEGER,
    result TEXT CHECK (result IN ('win', 'lose', 'tie')),
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS war_members (
    war_id INTEGER NOT NULL REFERENCES wars(id),
    side TEXT NOT NULL CHECK (side IN ('clan', 'opponent')),
    player_tag TEXT NOT NULL,
    name TEXT,
    th_level INTEGER,
    map_position INTEGER,
    PRIMARY KEY (war_id, side, player_tag)
);

CREATE TABLE IF NOT EXISTS war_attacks (
    war_id INTEGER NOT NULL REFERENCES wars(id),
    attack_order INTEGER NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('clan', 'opponent')),
    attacker_tag TEXT NOT NULL,
    defender_tag TEXT NOT NULL,
    stars INTEGER,
    destruction REAL,
    duration INTEGER,
    PRIMARY KEY (war_id, attack_order)
);

CREATE TABLE IF NOT EXISTS cwl_tags (
    war_tag TEXT PRIMARY KEY,
    is_ours INTEGER NOT NULL,
    final INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS raids (
    start_time TEXT PRIMARY KEY,
    end_time TEXT NOT NULL,
    state TEXT NOT NULL,
    total_loot INTEGER
);

CREATE TABLE IF NOT EXISTS raid_members (
    start_time TEXT NOT NULL REFERENCES raids(start_time),
    player_tag TEXT NOT NULL,
    name TEXT,
    attacks INTEGER,
    attack_limit INTEGER,
    loot INTEGER,
    PRIMARY KEY (start_time, player_tag)
);
"""

# ── Turso HTTP wrapper ────────────────────────────────────────────────────────

class _TursoRow(dict):
    """Imita sqlite3.Row: acesso por nome e por índice."""
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

    def keys(self):
        return list(super().keys())


class _TursoCursor:
    def __init__(self, conn: "TursoConnection"):
        self._conn = conn
        self._rows: list = []
        self._pos: int = 0
        self.lastrowid: int | None = None
        self.rowcount: int = -1

    def execute(self, sql: str, params=()):
        result = self._conn._execute(sql, list(params))
        self._rows = result.get("rows", [])
        self._pos = 0
        self.lastrowid = result.get("last_insert_rowid")
        self.rowcount = result.get("affected_row_count", -1)
        return self

    def executemany(self, sql: str, seq):
        for params in seq:
            self.execute(sql, params)

    def fetchone(self):
        if self._pos >= len(self._rows):
            return None
        row = self._rows[self._pos]
        self._pos += 1
        return row

    def fetchall(self):
        rows = self._rows[self._pos:]
        self._pos = len(self._rows)
        return rows

    def __iter__(self):
        return iter(self._rows[self._pos:])


class TursoConnection:
    """Ligação à Turso via HTTP pipeline. Interface compatível com sqlite3.Connection."""

    def __init__(self, url: str, token: str):
        # Normaliza URL para https://
        self._url = url.replace("libsql://", "https://") + "/v2/pipeline"
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        self._queue: list[dict] = []   # statements pendentes (antes do commit)
        self.row_factory = None

    def _execute(self, sql: str, params: list) -> dict:
        """Envia um único statement imediatamente e devolve o resultado."""
        # Converte params para o formato Turso [{type, value}]
        turso_args = [_to_turso_value(p) for p in params]
        payload = {"requests": [
            {"type": "execute", "stmt": {"sql": sql, "args": turso_args}},
            {"type": "close"},
        ]}
        resp = requests.post(self._url, json=payload, headers=self._headers, timeout=30)
        if not resp.ok:
            import streamlit as st
            st.error(f"Turso HTTP {resp.status_code}: {resp.text[:500]}")
            raise sqlite3.OperationalError(
                f"Turso HTTP {resp.status_code}: {resp.text[:200]}"
            )
        data = resp.json()
        result = data["results"][0]
        if result["type"] == "error":
            raise sqlite3.OperationalError(result["error"]["message"])
        rs = result["response"]["result"]
        cols = [c["name"] for c in rs.get("cols", [])]
        rows = [_TursoRow(zip(cols, [_from_turso_value(v) for v in r])) for r in rs.get("rows", [])]
        return {
            "rows": rows,
            "last_insert_rowid": rs.get("last_insert_rowid"),
            "affected_row_count": rs.get("affected_row_count", -1),
        }

    def cursor(self):
        return _TursoCursor(self)

    def execute(self, sql: str, params=()):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def executescript(self, script: str):
        """Executa um bloco de SQL separado por ';', statement a statement."""
        for stmt in _split_script(script):
            try:
                self._execute(stmt, [])
            except sqlite3.OperationalError as e:
                # Ignora erros de "already exists" — idempotente
                if "already exists" not in str(e):
                    raise

    def executemany(self, sql: str, seq):
        for params in seq:
            self.execute(sql, params)

    def commit(self):
        pass  # Turso auto-commita cada statement via HTTP

    def close(self):
        pass


# ── Helpers de conversão de tipos ────────────────────────────────────────────

def _to_turso_value(v) -> dict:
    if v is None:
        return {"type": "null", "value": None}
    if isinstance(v, bool):
        return {"type": "integer", "value": str(int(v))}
    if isinstance(v, int):
        return {"type": "integer", "value": str(v)}
    if isinstance(v, float):
        return {"type": "float", "value": v}
    return {"type": "text", "value": str(v)}


def _from_turso_value(v: dict):
    t = v.get("type")
    val = v.get("value")
    if t == "null" or val is None:
        return None
    if t == "integer":
        return int(val)
    if t == "float":
        return float(val)
    return val  # text / blob


def _split_script(script: str) -> list[str]:
    """Divide um script SQL em statements individuais, ignorando vazios."""
    return [s.strip() for s in script.split(";") if s.strip()]


# ── Ponto de entrada público ──────────────────────────────────────────────────

def connect(path=None) -> sqlite3.Connection | "TursoConnection":
    """
    Liga à Turso se TURSO_URL e TURSO_TOKEN estiverem definidos e path não for especificado.
    Se path for passado explicitamente (incluindo ':memory:'), usa sempre SQLite local.
    """
    from core.config import get_turso_url, get_turso_token, get_db_path

    turso_url   = get_turso_url()
    turso_token = get_turso_token()

    if path is None and turso_url and turso_token:
        conn = TursoConnection(turso_url, turso_token)
    else:
        p = Path(path) if path else get_db_path()
        if str(p) != ":memory:":
            p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(p), check_same_thread=False)
        conn.row_factory = sqlite3.Row

    conn.executescript(SCHEMA)

    # Migrações para bases existentes
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(member_snapshots)")}
    if "games_points" not in cols:
        conn.execute("ALTER TABLE member_snapshots ADD COLUMN games_points INTEGER")
        conn.commit()
    if "last_online" not in cols:
        conn.execute("ALTER TABLE member_snapshots ADD COLUMN last_online TEXT")
        conn.commit()
    return conn


def read_sql(sql: str, conn, params=()) -> pd.DataFrame:
    """Substituto de pd.read_sql_query compatível com sqlite3 e TursoConnection."""
    if isinstance(conn, TursoConnection):
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame([dict(r) for r in rows])
    else:
        return pd.read_sql_query(sql, conn, params=params if params else None)
