from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .config import Podesavanja
from .modeli import ServerRadnje


SQL_DOKUMENT = """
SELECT m.id
  FROM mlpzaglavlja m
 WHERE m.eksternibroj = %s
"""


class GreskaPostgresBaze(RuntimeError):
    """PostgreSQL lookup nije dao očekivani rezultat."""


class DokumentNijePronadjen(GreskaPostgresBaze):
    """Konekcija i upit su uspeli, ali dokument ne postoji u back office bazi.

    Podiže se samo kada je upit uspešno izvršen i vratio nula redova; greška
    konekcije ili upita nikad ne dolazi kao ovaj izuzetak.
    """


class PostgresBaza:
    def __init__(
        self,
        podesavanja: Podesavanja,
        connection_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._podesavanja = podesavanja
        self._connection_factory = connection_factory

    def _povezi(self, server: ServerRadnje) -> Any:
        parametri = {
            "host": server.ip,
            "port": self._podesavanja.postgres_port,
            "dbname": server.boffice,
            "user": self._podesavanja.postgres_korisnik,
            "password": self._podesavanja.postgres_lozinka,
            "connect_timeout": self._podesavanja.postgres_connect_timeout,
        }
        if self._connection_factory is not None:
            return self._connection_factory(**parametri)
        import psycopg

        return psycopg.connect(**parametri)

    def pronadji_id_dokumenta(
        self, server: ServerRadnje, eksterni_broj_rezervacije: str
    ) -> int:
        konekcija = self._povezi(server)
        kursor = None
        try:
            kursor = konekcija.cursor()
            kursor.execute(SQL_DOKUMENT, (eksterni_broj_rezervacije,))
            redovi = kursor.fetchmany(2)
            if not redovi:
                raise DokumentNijePronadjen(
                    f"Dokument sa eksternim brojem {eksterni_broj_rezervacije!r} "
                    f"ne postoji u bazi {server.boffice} ({server.ip})."
                )
            if len(redovi) != 1:
                raise GreskaPostgresBaze(
                    "Za eksterni broj "
                    f"{eksterni_broj_rezervacije!r} očekivan je jedan dokument, "
                    f"pronađeno: {len(redovi)}."
                )
            if redovi[0][0] is None:
                raise GreskaPostgresBaze(
                    f"Dokument {eksterni_broj_rezervacije!r} ima NULL ID."
                )
            return int(redovi[0][0])
        finally:
            if kursor is not None:
                kursor.close()
            # Konekcija mora biti zatvorena pre poziva DELETE servisa.
            konekcija.close()

