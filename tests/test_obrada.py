import logging
import unittest

from otpis_poreska.modeli import ServerRadnje, ZahtevBrisanja
from otpis_poreska.obrada import ObradaBrisanja


class OracleStub:
    def __init__(self) -> None:
        self.zahtevi = [
            ZahtevBrisanja(1, "PDA_1", "318"),
            ZahtevBrisanja(2, "PDA_2", "318"),
        ]
        self.azuriranja = []
        self.broj_lookup_poziva = 0

    def preuzmi_zahteve(self, _limit):
        return self.zahtevi

    def pronadji_server(self, _orgjed):
        self.broj_lookup_poziva += 1
        return ServerRadnje("10.111.118.10", "bo318")

    def oznaci_obrisano(self, zaglavlje, postgres_id):
        self.azuriranja.append((zaglavlje, postgres_id))


class PostgresStub:
    def pronadji_id_dokumenta(self, _server, eksterni_broj):
        if eksterni_broj == "PDA_2":
            raise RuntimeError("PostgreSQL nije dostupan")
        return 919132


class BrisanjeStub:
    def __init__(self) -> None:
        self.pozivi = []

    def obrisi(self, ip, postgres_id, orgjed):
        self.pozivi.append((ip, postgres_id, orgjed))


class ObradaBrisanjaTest(unittest.TestCase):
    def test_greska_jednog_reda_ne_prekida_ciklus(self) -> None:
        oracle = OracleStub()
        postgres = PostgresStub()
        brisanje = BrisanjeStub()
        obrada = ObradaBrisanja(
            oracle,
            postgres,
            brisanje,
            velicina_serije=100,
            logger=logging.getLogger("test"),
        )

        with self.assertLogs("test", level="ERROR"):
            ishod = obrada.obradi_ciklus()

        self.assertEqual(ishod.ukupno, 2)
        self.assertEqual(ishod.uspesno, 1)
        self.assertEqual(ishod.neuspesno, 1)
        self.assertEqual(oracle.azuriranja, [(1, 919132)])
        self.assertEqual(
            brisanje.pozivi, [("10.111.118.10", 919132, "318")]
        )
        self.assertEqual(oracle.broj_lookup_poziva, 1)

    def test_oracle_se_ne_azurira_ako_delete_ne_uspe(self) -> None:
        oracle = OracleStub()
        oracle.zahtevi = [ZahtevBrisanja(1, "PDA_1", "318")]

        class NeuspesnoBrisanje:
            def obrisi(self, *_args):
                raise RuntimeError("timeout")

        obrada = ObradaBrisanja(
            oracle,
            PostgresStub(),
            NeuspesnoBrisanje(),
            velicina_serije=100,
            logger=logging.getLogger("test-timeout"),
        )

        with self.assertLogs("test-timeout", level="ERROR"):
            ishod = obrada.obradi_ciklus()

        self.assertEqual(ishod.uspesno, 0)
        self.assertEqual(oracle.azuriranja, [])


if __name__ == "__main__":
    unittest.main()

