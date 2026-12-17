from __future__ import annotations

import logging
from typing import Protocol

from .modeli import IshodCiklusa, NeispravanZahtev, ServerRadnje, ZahtevBrisanja
from .postgres_baza import DokumentNijePronadjen


class OracleProtokol(Protocol):
    def preuzmi_zahteve(self, limit: int) -> list[ZahtevBrisanja]: ...

    def preuzmi_neispravne_zahteve(self, limit: int) -> list[NeispravanZahtev]: ...

    def pronadji_server(self, orgjed: str) -> ServerRadnje: ...

    def oznaci_obrisano(self, zaglavlje: object, postgres_id: int | None) -> None: ...


class PostgresProtokol(Protocol):
    def pronadji_id_dokumenta(
        self, server: ServerRadnje, eksterni_broj_rezervacije: str
    ) -> int:
        """Podiže DokumentNijePronadjen samo ako je upit uspeo i vratio 0 redova."""
        ...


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
    ) -> int | None:
        """Vraća Postgres ID obrisanog dokumenta, ili None ako dokument
        nije pronađen u radnji i zato je označen kao već obrisan."""
        server = server or self._oracle.pronadji_server(zahtev.orgjed)
        try:
            postgres_id = self._postgres.pronadji_id_dokumenta(
                server, zahtev.eksterni_broj_rezervacije
            )
        except DokumentNijePronadjen:
            # Konekcija na back office radnje je uspela i upit je vratio
            # 0 redova: dokument je već obrisan u radnji, pa nema šta da se
            # briše preko DELETE servisa. Oracle red se zatvara bez ID-a.
            self._oracle.oznaci_obrisano(zahtev.zaglavlje, None)
            return None
        # Postgres metoda je do ovog trenutka već zatvorila konekciju.
        self._klijent_brisanja.obrisi(server.ip, postgres_id, zahtev.orgjed)
        self._oracle.oznaci_obrisano(zahtev.zaglavlje, postgres_id)
        return postgres_id

    def prijavi_neispravne(self) -> int:
        """Upisuje u log zahteve koji se preskaču zbog neispravnih podataka."""
        try:
            neispravni = self._oracle.preuzmi_neispravne_zahteve(
                self._velicina_serije
            )
        except Exception:
            self._logger.exception(
                "Provera neispravnih zahteva nije uspela; obrada se nastavlja."
            )
            return 0

        for neispravan in neispravni:
            self._logger.warning(
                "Zahtev preskočen zbog neispravnih podataka u "
                "portal.otpis_robe_poreska_obrisane_rez: zaglavlje=%r problem: %s",
                neispravan.zaglavlje,
                "; ".join(neispravan.problemi),
            )
        return len(neispravni)

    def obradi_ciklus(self) -> IshodCiklusa:
        neispravno = self.prijavi_neispravne()
        zahtevi = self._oracle.preuzmi_zahteve(self._velicina_serije)
        uspesno = 0
        nije_pronadjeno = 0
        neuspesno = 0
        serveri: dict[str, ServerRadnje] = {}

        for zahtev in zahtevi:
            try:
                server = serveri.get(zahtev.orgjed)
                if server is None:
                    server = self._oracle.pronadji_server(zahtev.orgjed)
                    serveri[zahtev.orgjed] = server
                postgres_id = self.obradi_jedan(zahtev, server)
                if postgres_id is None:
                    nije_pronadjeno += 1
                    self._logger.info(
                        "Dokument nije pronađen u radnji, smatra se obrisanim: "
                        "zaglavlje=%r eksterni_broj=%r orgjed=%s ip=%s",
                        zahtev.zaglavlje,
                        zahtev.eksterni_broj_rezervacije,
                        zahtev.orgjed,
                        server.ip,
                    )
                    continue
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
            ukupno=len(zahtevi),
            uspesno=uspesno,
            neuspesno=neuspesno,
            neispravno=neispravno,
            nije_pronadjeno=nije_pronadjeno,
        )

