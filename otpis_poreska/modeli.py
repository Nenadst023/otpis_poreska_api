from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ZahtevBrisanja:
    zaglavlje: Any
    eksterni_broj_rezervacije: str
    orgjed: str


@dataclass(frozen=True, slots=True)
class NeispravanZahtev:
    zaglavlje: Any
    problemi: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ServerRadnje:
    ip: str
    boffice: str


@dataclass(frozen=True, slots=True)
class RezultatBrisanja:
    status_kod: int
    telo: str


@dataclass(frozen=True, slots=True)
class IshodCiklusa:
    ukupno: int
    uspesno: int
    neuspesno: int
    neispravno: int = 0
    nije_pronadjeno: int = 0

