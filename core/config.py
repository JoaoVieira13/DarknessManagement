"""Configuração lida do ambiente / ficheiro .env."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv é opcional
    pass

COC_TOKEN = os.getenv("COC_TOKEN", "")
CLAN_TAG = os.getenv("CLAN_TAG", "")
API_BASE = os.getenv("COC_API_BASE", "https://api.clashofclans.com/v1").rstrip("/")
DB_PATH = Path(os.getenv("DB_PATH", "data/clan.db"))
TURSO_URL = os.getenv("TURSO_URL", "")
TURSO_TOKEN = os.getenv("TURSO_TOKEN", "")


def normalize_tag(tag: str) -> str:
    """Devolve a tag em maiúsculas e com # à frente."""
    tag = tag.strip().upper().replace("O", "0")
    return tag if tag.startswith("#") else f"#{tag}"
