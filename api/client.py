"""Cliente mínimo da API oficial do Clash of Clans."""
import time
from urllib.parse import quote

import requests

from core.config import normalize_tag


class CocApiError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, reason: str | None = None):
        super().__init__(message)
        self.status = status
        self.reason = reason


def _q(tag: str) -> str:
    return quote(normalize_tag(tag), safe="")


class CocApi:
    def __init__(self, token: str, base_url: str = "https://api.clashofclans.com/v1"):
        if not token:
            raise CocApiError("COC_TOKEN em falta. Define-o no ficheiro .env.")
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        )

    def _get(self, path: str, retries: int = 3) -> dict:
        url = f"{self.base_url}{path}"
        for attempt in range(retries):
            try:
                resp = self.session.get(url, timeout=20)
            except requests.RequestException as exc:
                if attempt == retries - 1:
                    raise CocApiError(f"Erro de rede: {exc}") from exc
                time.sleep(2 ** attempt)
                continue

            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue

            try:
                reason = resp.json().get("reason")
            except ValueError:
                reason = None

            if resp.status_code == 403:
                if reason and ("invalidIp" in reason or "invalidAuth" in reason):
                    msg = (
                        "403: chave inválida ou IP não autorizado para esta chave. "
                        "Gera uma chave nova para o IP atual em developer.clashofclans.com."
                    )
                else:
                    msg = f"403: acesso negado em {path} (o war log do clã é privado?)"
                raise CocApiError(msg, status=403, reason=reason)
            if resp.status_code == 404:
                raise CocApiError(f"404: não encontrado ({path}).", status=404, reason=reason)
            raise CocApiError(
                f"Erro {resp.status_code} em {path}: {resp.text[:200]}",
                status=resp.status_code,
                reason=reason,
            )
        raise CocApiError(f"Falhou após {retries} tentativas: {path}")

    def clan(self, tag: str) -> dict:
        return self._get(f"/clans/{_q(tag)}")

    def player(self, tag: str) -> dict:
        return self._get(f"/players/{_q(tag)}")

    def capital_raids(self, tag: str, limit: int = 10) -> dict:
        return self._get(f"/clans/{_q(tag)}/capitalraidseasons?limit={limit}")

    def current_war(self, tag: str) -> dict:
        return self._get(f"/clans/{_q(tag)}/currentwar")

    def cwl_group(self, tag: str) -> dict:
        return self._get(f"/clans/{_q(tag)}/currentwar/leaguegroup")

    def cwl_war(self, war_tag: str) -> dict:
        return self._get(f"/clanwarleagues/wars/{_q(war_tag)}")

    def locations(self) -> list:
        return self._get("/locations?limit=200").get("items", [])

    def search_clans(self, location_id: int, limit: int = 50,
                     min_points: int = 0, max_points: int = 0) -> list:
        params = f"locationId={location_id}&limit={limit}"
        if min_points > 0:
            params += f"&minClanPoints={min_points}"
        clans = self._get(f"/clans?{params}").get("items", [])
        if max_points > 0:
            clans = [c for c in clans if c.get("clanPoints", 0) <= max_points]
        return clans
