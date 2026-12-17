import unittest

from otpis_poreska.modeli import ServerRadnje
from otpis_poreska.postgres_baza import (
    DokumentNijePronadjen,
    GreskaPostgresBaze,
    PostgresBaza,
)
from tests.pomocni import LaznaKonekcija, LazniKursor, podesavanja


class KursorKojiPuca(LazniKursor):
    def execute(self, sql, *args, **kwargs):
        raise RuntimeError('relation "mlpzaglavlja" does not exist')


class PostgresBazaTest(unittest.TestCase):
    def test_pronalazi_id_parametrizovanim_upitom_i_zatvara_konekciju(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[(919132,)])
        konekcija = LaznaKonekcija(kursor)
        primljeni_parametri = {}

        def factory(**kwargs):
            primljeni_parametri.update(kwargs)
            return konekcija

        baza = PostgresBaza(podesavanja(), factory)
        rezultat = baza.pronadji_id_dokumenta(
            ServerRadnje("10.111.118.10", "bo318"), "PDA_91004111"
        )

        self.assertEqual(rezultat, 919132)
        self.assertEqual(kursor.parametri, ("PDA_91004111",))
        self.assertEqual(primljeni_parametri["host"], "10.111.118.10")
        self.assertEqual(primljeni_parametri["dbname"], "bo318")
        self.assertTrue(konekcija.zatvorena)

    def test_nula_redova_je_dokument_nije_pronadjen_i_zatvara_konekciju(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[])
        konekcija = LaznaKonekcija(kursor)
        baza = PostgresBaza(podesavanja(), lambda **_: konekcija)

        with self.assertRaises(DokumentNijePronadjen):
            baza.pronadji_id_dokumenta(
                ServerRadnje("10.111.118.10", "bo318"), "PDA_NEPOSTOJI"
            )

        self.assertTrue(konekcija.zatvorena)

    def test_dupliran_eksterni_broj_je_greska_a_ne_nije_pronadjen(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[(1,), (2,)])
        baza = PostgresBaza(
            podesavanja(), lambda **_: LaznaKonekcija(kursor)
        )

        with self.assertRaises(GreskaPostgresBaze) as kontekst:
            baza.pronadji_id_dokumenta(
                ServerRadnje("10.111.118.10", "bo318"), "PDA_DUPLIKAT"
            )

        self.assertNotIsInstance(kontekst.exception, DokumentNijePronadjen)

    def test_neuspela_konekcija_nije_dokument_nije_pronadjen(self) -> None:
        def factory(**_):
            raise ConnectionError("connection timeout expired")

        baza = PostgresBaza(podesavanja(), factory)

        with self.assertRaises(Exception) as kontekst:
            baza.pronadji_id_dokumenta(
                ServerRadnje("10.111.118.10", "bo318"), "PDA_1"
            )

        self.assertNotIsInstance(kontekst.exception, DokumentNijePronadjen)

    def test_neuspeo_upit_nije_dokument_nije_pronadjen(self) -> None:
        konekcija = LaznaKonekcija(KursorKojiPuca())
        baza = PostgresBaza(podesavanja(), lambda **_: konekcija)

        with self.assertRaises(Exception) as kontekst:
            baza.pronadji_id_dokumenta(
                ServerRadnje("10.111.118.10", "bo318"), "PDA_1"
            )

        self.assertNotIsInstance(kontekst.exception, DokumentNijePronadjen)
        self.assertTrue(konekcija.zatvorena)


if __name__ == "__main__":
    unittest.main()

