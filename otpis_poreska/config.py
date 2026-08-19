from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class GreskaKonfiguracije(ValueError):
    """Konfiguracija nedostaje ili ima neispravnu vrednost."""


@dataclass(frozen=True, slots=True)
class Podesavanja:
    oracle_dsn: str
    oracle_korisnik: str
    oracle_lozinka: str
    postgres_korisnik: str
    postgres_lozinka: str
    postgres_port: int = 5432
    postgres_connect_timeout: int = 5
    http_port: int = 9000
    http_connect_timeout: float = 5.0
    http_read_timeout: float = 30.0
    http_korisnik: str = "adm"
    interval_sekundi: int = 30
    velicina_serije: int = 100
    log_nivo: str = "INFO"
    log_datoteka: str = "logovi/otpis-poreska.log"


def _ucitaj_env_datoteku(putanja: str | Path = ".env") -> None:
    env_putanja = Path(putanja)
    if not env_putanja.is_file():
        return

    for broj_linia, sirova_linija in enumerate(
        env_putanja.read_text(encoding="utf-8").splitlines(), start=1
    ):
        linija = sirova_linija.strip()
        if not linija or linija.startswith("#"):
            continue
        if "=" not in linija:
            raise GreskaKonfiguracije(
                f"Neispravna .env linija {broj_linia}: očekuje se NAZIV=VREDNOST."
            )
        naziv, vrednost = linija.split("=", 1)
        naziv = naziv.strip()
        vrednost = vrednost.strip()
        if len(vrednost) >= 2 and vrednost[0] == vrednost[-1] and vrednost[0] in "\"'":
            vrednost = vrednost[1:-1]
        os.environ.setdefault(naziv, vrednost)


def _obavezno(naziv: str) -> str:
    vrednost = os.getenv(naziv, "").strip()
    if not vrednost:
        raise GreskaKonfiguracije(f"Nedostaje obavezna konfiguracija {naziv}.")
    return vrednost


def _ceo_broj(naziv: str, podrazumevano: int, minimum: int = 1) -> int:
    tekst = os.getenv(naziv, str(podrazumevano)).strip()
    try:
        vrednost = int(tekst)
    except ValueError as exc:
        raise GreskaKonfiguracije(f"{naziv} mora biti ceo broj.") from exc
    if vrednost < minimum:
        raise GreskaKonfiguracije(f"{naziv} mora biti najmanje {minimum}.")
    return vrednost


def _decimalni_broj(naziv: str, podrazumevano: float) -> float:
    tekst = os.getenv(naziv, str(podrazumevano)).strip()
    try:
        vrednost = float(tekst)
    except ValueError as exc:
        raise GreskaKonfiguracije(f"{naziv} mora biti broj.") from exc
    if vrednost <= 0:
        raise GreskaKonfiguracije(f"{naziv} mora biti veće od nule.")
    return vrednost


def ucitaj_podesavanja(env_putanja: str | Path = ".env") -> Podesavanja:
    _ucitaj_env_datoteku(env_putanja)
    return Podesavanja(
        oracle_dsn=_obavezno("ORACLE_DSN"),
        oracle_korisnik=_obavezno("ORACLE_KORISNIK"),
        oracle_lozinka=_obavezno("ORACLE_LOZINKA"),
        postgres_korisnik=_obavezno("POSTGRES_KORISNIK"),
        postgres_lozinka=_obavezno("POSTGRES_LOZINKA"),
        postgres_port=_ceo_broj("POSTGRES_PORT", 5432),
        postgres_connect_timeout=_ceo_broj("POSTGRES_CONNECT_TIMEOUT", 5),
        http_port=_ceo_broj("HTTP_PORT", 9000),
        http_connect_timeout=_decimalni_broj("HTTP_CONNECT_TIMEOUT", 5.0),
        http_read_timeout=_decimalni_broj("HTTP_READ_TIMEOUT", 30.0),
        http_korisnik=os.getenv("HTTP_KORISNIK", "adm").strip() or "adm",
        interval_sekundi=_ceo_broj("INTERVAL_SEKUNDI", 30),
        velicina_serije=_ceo_broj("VELICINA_SERIJE", 100),
        log_nivo=os.getenv("LOG_NIVO", "INFO").strip().upper() or "INFO",
        log_datoteka=os.getenv(
            "LOG_DATOTEKA", "logovi/otpis-poreska.log"
        ).strip(),
    )

