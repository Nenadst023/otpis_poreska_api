from __future__ import annotations

import ipaddress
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
        telo = odgovor.text.strip()
        if not 200 <= odgovor.status_code < 300:
            raise GreskaServisaBrisanja(
                f"DELETE servis je vratio HTTP {odgovor.status_code}: {telo[:300]!r}."
            )
        if telo != "OK":
            raise GreskaServisaBrisanja(
                f"DELETE servis nije vratio očekivano 'OK': {telo[:300]!r}."
            )
        return RezultatBrisanja(status_kod=odgovor.status_code, telo=telo)

