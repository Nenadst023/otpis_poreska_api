import unittest

from otpis_poreska.oracle_baza import GreskaOracleBaze, OracleBaza
from tests.pomocni import LaznaKonekcija, LazniKursor, podesavanja


class OracleBazaTest(unittest.TestCase):
    def test_preuzima_samo_potrebna_polja_i_zatvara_konekciju(self) -> None:
        kursor = LazniKursor(fetchall_redovi=[(11, "PDA_91004111", 318)])
        konekcija = LaznaKonekcija(kursor)
        baza = OracleBaza(podesavanja(), lambda: konekcija)

        rezultat = baza.preuzmi_zahteve(100)

        self.assertEqual(rezultat[0].zaglavlje, 11)
        self.assertEqual(rezultat[0].eksterni_broj_rezervacije, "PDA_91004111")
        self.assertEqual(rezultat[0].orgjed, "318")
        self.assertIn("t.obrisan = 'NE'", kursor.sql or "")
        self.assertIn(
            "TRIM(t.eksterni_broj_rezervacije) IS NOT NULL", kursor.sql or ""
        )
        self.assertIn("TRIM(t.orgjed) IS NOT NULL", kursor.sql or "")
        self.assertEqual(kursor.parametri, {"limit": 100})
        self.assertTrue(kursor.zatvoren)
        self.assertTrue(konekcija.zatvorena)

    def test_neispravni_zahtevi_imaju_opis_problema(self) -> None:
        kursor = LazniKursor(
            fetchall_redovi=[
                (102, None, 318),
                (103, "PDA_3", "   "),
                (104, None, None),
            ]
        )
        konekcija = LaznaKonekcija(kursor)
        baza = OracleBaza(podesavanja(), lambda: konekcija)

        rezultat = baza.preuzmi_neispravne_zahteve(100)

        self.assertIn("TRIM(t.orgjed) IS NULL", kursor.sql or "")
        self.assertEqual(kursor.parametri, {"limit": 100})
        self.assertEqual(
            [(n.zaglavlje, n.problemi) for n in rezultat],
            [
                (102, ("EKSTERNI_BROJ_REZERVACIJE je NULL",)),
                (103, ("ORGJED je prazan (sadrži samo razmake: '   ')",)),
                (
                    104,
                    (
                        "EKSTERNI_BROJ_REZERVACIJE je NULL",
                        "ORGJED je NULL",
                    ),
                ),
            ],
        )
        self.assertTrue(kursor.zatvoren)
        self.assertTrue(konekcija.zatvorena)

    def test_pronalazi_jedan_server(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[("10.111.118.10", "bo318")])
        konekcija = LaznaKonekcija(kursor)
        baza = OracleBaza(podesavanja(), lambda: konekcija)

        server = baza.pronadji_server("318")

        self.assertEqual(server.ip, "10.111.118.10")
        self.assertEqual(server.boffice, "bo318")
        self.assertEqual(kursor.parametri, {"orgjed": "318"})

    def test_odbijanje_dupliranog_servera(self) -> None:
        kursor = LazniKursor(fetchmany_redovi=[("10.0.0.1", "a"), ("10.0.0.2", "b")])
        baza = OracleBaza(podesavanja(), lambda: LaznaKonekcija(kursor))

        with self.assertRaises(GreskaOracleBaze):
            baza.pronadji_server("318")

    def test_update_postavlja_sva_tri_polja_i_radi_commit(self) -> None:
        kursor = LazniKursor(rowcount=1)
        konekcija = LaznaKonekcija(kursor)
        baza = OracleBaza(podesavanja(), lambda: konekcija)

        baza.oznaci_obrisano(11, 919132)

        self.assertIn("mlpzaglavlja_server = :postgres_id", kursor.sql or "")
        self.assertIn("obrisan = 'DA'", kursor.sql or "")
        self.assertIn("vreme_brisanja = SYSDATE", kursor.sql or "")
        self.assertEqual(
            kursor.parametri, {"postgres_id": 919132, "zaglavlje": 11}
        )
        self.assertTrue(konekcija.commit_pozvan)
        self.assertFalse(konekcija.rollback_pozvan)

    def test_update_bez_postgres_id_upisuje_null(self) -> None:
        kursor = LazniKursor(rowcount=1)
        konekcija = LaznaKonekcija(kursor)
        baza = OracleBaza(podesavanja(), lambda: konekcija)

        baza.oznaci_obrisano(1280, None)

        self.assertEqual(kursor.parametri, {"postgres_id": None, "zaglavlje": 1280})
        self.assertTrue(konekcija.commit_pozvan)

    def test_update_nula_redova_radi_rollback(self) -> None:
        kursor = LazniKursor(rowcount=0)
        konekcija = LaznaKonekcija(kursor)
        baza = OracleBaza(podesavanja(), lambda: konekcija)

        with self.assertRaises(GreskaOracleBaze):
            baza.oznaci_obrisano(11, 919132)

        self.assertTrue(konekcija.rollback_pozvan)
        self.assertFalse(konekcija.commit_pozvan)


if __name__ == "__main__":
    unittest.main()

