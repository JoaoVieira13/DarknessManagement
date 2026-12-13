"""Configuração lida do ambiente / ficheiro .env ou st.secrets (Streamlit Cloud)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _get(key: str, default: str = "") -> str:
    """Lê de st.secrets (Streamlit Cloud) com fallback para variáveis de ambiente."""
    try:
        import streamlit as st
        if hasattr(st, "secrets") and key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.getenv(key, default)


def get_coc_token()   -> str: return _get("COC_TOKEN")
def get_clan_tag()    -> str: return _get("CLAN_TAG")
def get_api_base()    -> str: return _get("COC_API_BASE", "https://api.clashofclans.com/v1").rstrip("/")
def get_db_path()     -> Path: return Path(_get("DB_PATH", "data/clan.db"))
def get_turso_url()   -> str: return _get("TURSO_URL")
def get_turso_token() -> str: return _get("TURSO_TOKEN")

# Aliases estáticos para compatibilidade com código que importa diretamente
# (collectors, testes) — lidos uma vez no arranque do processo
COC_TOKEN   = os.getenv("COC_TOKEN", "")
CLAN_TAG    = os.getenv("CLAN_TAG", "")
API_BASE    = os.getenv("COC_API_BASE", "https://api.clashofclans.com/v1").rstrip("/")
DB_PATH     = Path(os.getenv("DB_PATH", "data/clan.db"))
TURSO_URL   = os.getenv("TURSO_URL", "")
TURSO_TOKEN = os.getenv("TURSO_TOKEN", "")


def normalize_tag(tag: str) -> str:
    """Devolve a tag em maiúsculas e com # à frente."""
    tag = tag.strip().upper().replace("O", "0")
    return tag if tag.startswith("#") else f"#{tag}"
