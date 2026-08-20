from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .config import Podesavanja
from .modeli import ServerRadnje, ZahtevBrisanja


SQL_ZAHTEVI = """
SELECT t.zaglavlje,
       t.eksterni_broj_rezervacije,
       t.orgjed
  FROM portal.otpis_robe_poreska_obrisane_rez t
 WHERE t.obrisan = 'NE'
 ORDER BY t.zaglavlje
 FETCH FIRST :limit ROWS ONLY
"""

SQL_SERVER = """
SELECT z.ip,
       z.boffice
  FROM rouser.z_v_orgjed z
 WHERE z.sifra = :orgjed
"""

SQL_OZNACI_OBRISANO = """
UPDATE portal.otpis_robe_poreska_obrisane_rez
   SET mlpzaglavlja_server = :postgres_id,
       obrisan = 'DA',
       vreme_brisanja = SYSDATE
 WHERE zaglavlje = :zaglavlje
   AND obrisan = 'NE'
"""


class GreskaOracleBaze(RuntimeError):
    """Oracle operacija nije dala očekivani rezultat."""


class OracleBaza:
    def __init__(
        self,
        podesavanja: Podesavanja,
        connection_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._podesavanja = podesavanja
        self._connection_factory = connection_factory

    def _povezi(self) -> Any:
        if self._connection_factory is not None:
            return self._connection_factory()
        import oracledb

        return oracledb.connect(
            user=self._podesavanja.oracle_korisnik,
            password=self._podesavanja.oracle_lozinka,
            dsn=self._podesavanja.oracle_dsn,
        )

    def preuzmi_zahteve(self, limit: int) -> list[ZahtevBrisanja]:
        konekcija = self._povezi()
        kursor = None
        try:
            kursor = konekcija.cursor()
            kursor.execute(SQL_ZAHTEVI, limit=limit)
            zahtevi: list[ZahtevBrisanja] = []
            for zaglavlje, eksterni_broj, orgjed in kursor.fetchall():
                if eksterni_broj is None or orgjed is None:
                    raise GreskaOracleBaze(
                        f"Zahtev {zaglavlje!r} nema eksterni broj ili ORGJED."
                    )
                zahtevi.append(
                    ZahtevBrisanja(
                        zaglavlje=zaglavlje,
                        eksterni_broj_rezervacije=str(eksterni_broj).strip(),
                        orgjed=str(orgjed).strip(),
                    )
                )
            return zahtevi
        finally:
            if kursor is not None:
                kursor.close()
            konekcija.close()

    def pronadji_server(self, orgjed: str) -> ServerRadnje:
        konekcija = self._povezi()
        kursor = None
        try:
            kursor = konekcija.cursor()
            kursor.execute(SQL_SERVER, orgjed=orgjed)
            redovi = kursor.fetchmany(2)
            if len(redovi) != 1:
                raise GreskaOracleBaze(
                    f"Za ORGJED {orgjed} očekivan je jedan server, pronađeno: {len(redovi)}."
                )
            ip, boffice = redovi[0]
            if not ip or not boffice:
                raise GreskaOracleBaze(
                    f"Za ORGJED {orgjed} nedostaje IP ili BOFFICE."
                )
            return ServerRadnje(ip=str(ip).strip(), boffice=str(boffice).strip())
        finally:
            if kursor is not None:
                kursor.close()
            konekcija.close()

    def oznaci_obrisano(self, zaglavlje: Any, postgres_id: int) -> None:
        konekcija = self._povezi()
        kursor = None
        try:
            kursor = konekcija.cursor()
            kursor.execute(
                SQL_OZNACI_OBRISANO,
                postgres_id=postgres_id,
                zaglavlje=zaglavlje,
            )
            if kursor.rowcount != 1:
                raise GreskaOracleBaze(
                    "Oracle potvrda brisanja nije ažurirala tačno jedan red "
                    f"(ZAGLAVLJE={zaglavlje!r}, rowcount={kursor.rowcount})."
                )
            konekcija.commit()
        except Exception:
            konekcija.rollback()
            raise
        finally:
            if kursor is not None:
                kursor.close()
            konekcija.close()

