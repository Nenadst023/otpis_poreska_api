import logging
import unittest

from otpis_poreska.modeli import NeispravanZahtev, ServerRadnje, ZahtevBrisanja
from otpis_poreska.obrada import ObradaBrisanja
from otpis_poreska.postgres_baza import DokumentNijePronadjen, GreskaPostgresBaze


class OracleStub:
    def __init__(self) -> None:
        self.zahtevi = [
            ZahtevBrisanja(1, "PDA_1", "318"),
            ZahtevBrisanja(2, "PDA_2", "318"),
        ]
        self.neispravni = []
        self.azuriranja = []
        self.broj_lookup_poziva = 0

    def preuzmi_zahteve(self, _limit):
        return self.zahtevi

    def preuzmi_neispravne_zahteve(self, _limit):
        if isinstance(self.neispravni, Exception):
            raise self.neispravni
        return self.neispravni

    def pronadji_server(self, _orgjed):
        self.broj_lookup_poziva += 1
        return ServerRadnje("10.111.118.10", "bo318")

    def oznaci_obrisano(self, zaglavlje, postgres_id):
        self.azuriranja.append((zaglavlje, postgres_id))


class PostgresStub:
    def pronadji_id_dokumenta(self, _server, eksterni_broj):
        if eksterni_broj == "PDA_2":
            raise RuntimeError("PostgreSQL nije dostupan")
        if eksterni_broj == "PDA_NEMA":
            raise DokumentNijePronadjen("nema ga")
        if eksterni_broj == "PDA_DUPLIKAT":
            raise GreskaPostgresBaze("pronađeno: 2")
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

    def _obrada(self, oracle, brisanje, logger_naziv):
        return ObradaBrisanja(
            oracle,
            PostgresStub(),
            brisanje,
            velicina_serije=100,
            logger=logging.getLogger(logger_naziv),
        )

    def test_nepronadjen_dokument_se_oznacava_obrisanim_bez_delete_poziva(self) -> None:
        oracle = OracleStub()
        oracle.zahtevi = [
            ZahtevBrisanja(1, "PDA_NEMA", "119"),
            ZahtevBrisanja(2, "PDA_1", "318"),
        ]
        brisanje = BrisanjeStub()
        obrada = self._obrada(oracle, brisanje, "test-nema")

        with self.assertLogs("test-nema", level="INFO") as logovi:
            ishod = obrada.obradi_ciklus()

        self.assertEqual(oracle.azuriranja, [(1, None), (2, 919132)])
        self.assertEqual(brisanje.pozivi, [("10.111.118.10", 919132, "318")])
        self.assertEqual(ishod.ukupno, 2)
        self.assertEqual(ishod.uspesno, 1)
        self.assertEqual(ishod.nije_pronadjeno, 1)
        self.assertEqual(ishod.neuspesno, 0)
        self.assertFalse(any(z.levelname == "ERROR" for z in logovi.records))
        self.assertTrue(
            any("smatra se obrisanim" in z.getMessage() for z in logovi.records)
        )

    def test_greska_konekcije_ne_oznacava_obrisanim(self) -> None:
        oracle = OracleStub()
        oracle.zahtevi = [ZahtevBrisanja(1, "PDA_2", "318")]
        brisanje = BrisanjeStub()
        obrada = self._obrada(oracle, brisanje, "test-konekcija")

        with self.assertLogs("test-konekcija", level="ERROR"):
            ishod = obrada.obradi_ciklus()

        self.assertEqual(oracle.azuriranja, [])
        self.assertEqual(brisanje.pozivi, [])
        self.assertEqual(ishod.neuspesno, 1)
        self.assertEqual(ishod.nije_pronadjeno, 0)

    def test_duplikat_ne_oznacava_obrisanim(self) -> None:
        oracle = OracleStub()
        oracle.zahtevi = [ZahtevBrisanja(1, "PDA_DUPLIKAT", "318")]
        brisanje = BrisanjeStub()
        obrada = self._obrada(oracle, brisanje, "test-duplikat")

        with self.assertLogs("test-duplikat", level="ERROR"):
            ishod = obrada.obradi_ciklus()

        self.assertEqual(oracle.azuriranja, [])
        self.assertEqual(brisanje.pozivi, [])
        self.assertEqual(ishod.neuspesno, 1)
        self.assertEqual(ishod.nije_pronadjeno, 0)

    def test_neispravni_zahtevi_se_upisuju_u_log_a_ispravni_obradjuju(self) -> None:
        oracle = OracleStub()
        oracle.zahtevi = [ZahtevBrisanja(1, "PDA_1", "318")]
        oracle.neispravni = [
            NeispravanZahtev(
                102, ("EKSTERNI_BROJ_REZERVACIJE je NULL", "ORGJED je NULL")
            )
        ]
        obrada = ObradaBrisanja(
            oracle,
            PostgresStub(),
            BrisanjeStub(),
            velicina_serije=100,
            logger=logging.getLogger("test-neispravni"),
        )

        with self.assertLogs("test-neispravni", level="WARNING") as logovi:
            ishod = obrada.obradi_ciklus()

        upozorenja = [z.getMessage() for z in logovi.records if z.levelname == "WARNING"]
        self.assertEqual(len(upozorenja), 1)
        self.assertIn("zaglavlje=102", upozorenja[0])
        self.assertIn(
            "EKSTERNI_BROJ_REZERVACIJE je NULL; ORGJED je NULL", upozorenja[0]
        )
        self.assertEqual(ishod.uspesno, 1)
        self.assertEqual(ishod.neispravno, 1)
        self.assertEqual(oracle.azuriranja, [(1, 919132)])

    def test_greska_provere_neispravnih_ne_prekida_obradu(self) -> None:
        oracle = OracleStub()
        oracle.zahtevi = [ZahtevBrisanja(1, "PDA_1", "318")]
        oracle.neispravni = RuntimeError("ORA-00942")
        obrada = ObradaBrisanja(
            oracle,
            PostgresStub(),
            BrisanjeStub(),
            velicina_serije=100,
            logger=logging.getLogger("test-provera"),
        )

        with self.assertLogs("test-provera", level="ERROR"):
            ishod = obrada.obradi_ciklus()

        self.assertEqual(ishod.uspesno, 1)
        self.assertEqual(ishod.neispravno, 0)
        self.assertEqual(oracle.azuriranja, [(1, 919132)])


if __name__ == "__main__":
    unittest.main()

