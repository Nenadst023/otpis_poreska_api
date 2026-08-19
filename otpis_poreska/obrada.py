from __future__ import annotations

import logging
from typing import Protocol

from .modeli import IshodCiklusa, ServerRadnje, ZahtevBrisanja


class OracleProtokol(Protocol):
    def preuzmi_zahteve(self, limit: int) -> list[ZahtevBrisanja]: ...

    def pronadji_server(self, orgjed: str) -> ServerRadnje: ...

    def oznaci_obrisano(self, zaglavlje: object, postgres_id: int) -> None: ...


class PostgresProtokol(Protocol):
    def pronadji_id_dokumenta(
        self, server: ServerRadnje, eksterni_broj_rezervacije: str
    ) -> int: ...


class BrisanjeProtokol(Protocol):
    def obrisi(self, ip: str, postgres_id: int, orgjed: str) -> object: ...


class ObradaBrisanja:
    def __init__(
        self,
        oracle: OracleProtokol,
        postgres: PostgresProtokol,
        klijent_brisanja: BrisanjeProtokol,
        velicina_serije: int,
        logger: logging.Logger | None = None,
    ) -> None:
        self._oracle = oracle
        self._postgres = postgres
        self._klijent_brisanja = klijent_brisanja
        self._velicina_serije = velicina_serije
        self._logger = logger or logging.getLogger(__name__)

    def obradi_jedan(
        self, zahtev: ZahtevBrisanja, server: ServerRadnje | None = None
    ) -> int:
        server = server or self._oracle.pronadji_server(zahtev.orgjed)
        postgres_id = self._postgres.pronadji_id_dokumenta(
            server, zahtev.eksterni_broj_rezervacije
        )
        # Postgres metoda je do ovog trenutka već zatvorila konekciju.
        self._klijent_brisanja.obrisi(server.ip, postgres_id, zahtev.orgjed)
        self._oracle.oznaci_obrisano(zahtev.zaglavlje, postgres_id)
        return postgres_id

    def obradi_ciklus(self) -> IshodCiklusa:
        zahtevi = self._oracle.preuzmi_zahteve(self._velicina_serije)
        uspesno = 0
        neuspesno = 0
        serveri: dict[str, ServerRadnje] = {}

        for zahtev in zahtevi:
            try:
                server = serveri.get(zahtev.orgjed)
                if server is None:
                    server = self._oracle.pronadji_server(zahtev.orgjed)
                    serveri[zahtev.orgjed] = server
                postgres_id = self.obradi_jedan(zahtev, server)
                uspesno += 1
                self._logger.info(
                    "Dokument obrisan: zaglavlje=%r eksterni_broj=%r "
                    "orgjed=%s ip=%s postgres_id=%s",
                    zahtev.zaglavlje,
                    zahtev.eksterni_broj_rezervacije,
                    zahtev.orgjed,
                    server.ip,
                    postgres_id,
                )
            except Exception:
                neuspesno += 1
                self._logger.exception(
                    "Neuspešna obrada: zaglavlje=%r eksterni_broj=%r orgjed=%s",
                    zahtev.zaglavlje,
                    zahtev.eksterni_broj_rezervacije,
                    zahtev.orgjed,
                )

        return IshodCiklusa(
            ukupno=len(zahtevi), uspesno=uspesno, neuspesno=neuspesno
        )

