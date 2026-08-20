from __future__ import annotations

import ipaddress
import json
from typing import Any

from .config import Podesavanja
from .modeli import RezultatBrisanja


class GreskaServisaBrisanja(RuntimeError):
    """Udaljeni servis nije potvrdio brisanje."""


class KlijentBrisanja:
    def __init__(self, podesavanja: Podesavanja, http_klijent: Any | None = None) -> None:
        self._podesavanja = podesavanja
        self._http_klijent = http_klijent

    def _klijent(self) -> Any:
        if self._http_klijent is not None:
            return self._http_klijent
        import requests

        return requests

    @staticmethod
    def _host_za_url(ip: str) -> str:
        try:
            adresa = ipaddress.ip_address(ip)
        except ValueError as exc:
            raise GreskaServisaBrisanja(f"Neispravna IP adresa servera: {ip!r}.") from exc
        return f"[{adresa}]" if adresa.version == 6 else str(adresa)

    @staticmethod
    def _normalizuj_telo(tekst: str) -> str:
        sirovo = tekst.strip()
        try:
            json_vrednost = json.loads(sirovo)
        except (json.JSONDecodeError, TypeError):
            return sirovo
        return json_vrednost.strip() if isinstance(json_vrednost, str) else sirovo

    def obrisi(self, ip: str, postgres_id: int, orgjed: str) -> RezultatBrisanja:
        host = self._host_za_url(ip)
        url = (
            f"http://{host}:{self._podesavanja.http_port}"
            "/mlpzaglavlja/brisanje"
        )
        odgovor = self._klijent().delete(
            url,
            params={
                "mlpzaglavlje": postgres_id,
                "korisnik": self._podesavanja.http_korisnik,
                "skladiste": orgjed,
            },
            timeout=(
                self._podesavanja.http_connect_timeout,
                self._podesavanja.http_read_timeout,
            ),
            allow_redirects=False,
        )
        sirovo_telo = odgovor.text.strip()
        telo = self._normalizuj_telo(odgovor.text)
        if not 200 <= odgovor.status_code < 300:
            raise GreskaServisaBrisanja(
                f"DELETE servis je vratio HTTP {odgovor.status_code} "
                f"(mlpzaglavlje={postgres_id}, skladiste={orgjed}): "
                f"{sirovo_telo[:300]!r}."
            )
        if telo != "OK":
            raise GreskaServisaBrisanja(
                "DELETE servis nije vratio očekivano 'OK' "
                f"(mlpzaglavlje={postgres_id}, skladiste={orgjed}): "
                f"{sirovo_telo[:300]!r}."
            )
        return RezultatBrisanja(status_kod=odgovor.status_code, telo=telo)
