import unittest

from otpis_poreska.modeli import ServerRadnje
from otpis_poreska.postgres_baza import GreskaPostgresBaze, PostgresBaza
from tests.pomocni import LaznaKonekcija, LazniKursor, podesavanja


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

    def test_nedostajuci_dokument_je_greska_i_zatvara_konekciju(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[])
        konekcija = LaznaKonekcija(kursor)
        baza = PostgresBaza(podesavanja(), lambda **_: konekcija)

        with self.assertRaises(GreskaPostgresBaze):
            baza.pronadji_id_dokumenta(
                ServerRadnje("10.111.118.10", "bo318"), "PDA_NEPOSTOJI"
            )

        self.assertTrue(konekcija.zatvorena)

    def test_dupliran_eksterni_broj_je_greska(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[(1,), (2,)])
        baza = PostgresBaza(
            podesavanja(), lambda **_: LaznaKonekcija(kursor)
        )

        with self.assertRaises(GreskaPostgresBaze):
            baza.pronadji_id_dokumenta(
                ServerRadnje("10.111.118.10", "bo318"), "PDA_DUPLIKAT"
            )


if __name__ == "__main__":
    unittest.main()

