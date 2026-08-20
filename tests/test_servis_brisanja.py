import unittest

from otpis_poreska.servis_brisanja import GreskaServisaBrisanja, KlijentBrisanja
from tests.pomocni import podesavanja


class Odgovor:
    def __init__(self, status_code: int, text: str) -> None:
        self.status_code = status_code
        self.text = text


class HttpKlijent:
    def __init__(self, odgovor: Odgovor) -> None:
        self.odgovor = odgovor
        self.poziv = None

    def delete(self, url, **kwargs):
        self.poziv = (url, kwargs)
        return self.odgovor


class KlijentBrisanjaTest(unittest.TestCase):
    def test_ok_salje_tacne_parametre(self) -> None:
        http = HttpKlijent(Odgovor(200, " OK\n"))
        klijent = KlijentBrisanja(podesavanja(), http)

        rezultat = klijent.obrisi("10.111.118.10", 919132, "318")

        self.assertEqual(rezultat.telo, "OK")
        self.assertEqual(
            http.poziv[0],
            "http://10.111.118.10:9000/mlpzaglavlja/brisanje",
        )
        self.assertEqual(
            http.poziv[1]["params"],
            {"mlpzaglavlje": 919132, "korisnik": "adm", "skladiste": "318"},
        )
        self.assertFalse(http.poziv[1]["allow_redirects"])

    def test_json_string_ok_je_uspeh(self) -> None:
        klijent = KlijentBrisanja(
            podesavanja(), HttpKlijent(Odgovor(200, '"OK"'))
        )

        rezultat = klijent.obrisi("10.111.118.10", 919132, "318")

        self.assertEqual(rezultat.telo, "OK")

    def test_http_greska_nije_uspeh(self) -> None:
        klijent = KlijentBrisanja(
            podesavanja(), HttpKlijent(Odgovor(500, "OK"))
        )
        with self.assertRaises(GreskaServisaBrisanja):
            klijent.obrisi("10.111.118.10", 919132, "318")

    def test_telo_razlicito_od_ok_nije_uspeh(self) -> None:
        klijent = KlijentBrisanja(
            podesavanja(), HttpKlijent(Odgovor(200, "Nije obrisano"))
        )
        with self.assertRaisesRegex(GreskaServisaBrisanja, "mlpzaglavlje=919132"):
            klijent.obrisi("10.111.118.10", 919132, "318")

    def test_neispravna_ip_adresa_se_ne_poziva(self) -> None:
        http = HttpKlijent(Odgovor(200, "OK"))
        klijent = KlijentBrisanja(podesavanja(), http)
        with self.assertRaises(GreskaServisaBrisanja):
            klijent.obrisi("http://napadac", 919132, "318")
        self.assertIsNone(http.poziv)


if __name__ == "__main__":
    unittest.main()
