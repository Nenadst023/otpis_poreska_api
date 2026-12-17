# Otpis poreska API

Servis obrađuje zahteve za brisanje dokumenata evidentirane u Oracle tabeli
`PORTAL.OTPIS_ROBE_PORESKA_OBRISANE_REZ`.

## Tok obrade

1. Iz Oracle tabele uzima redove sa `OBRISAN = 'NE'`. Redovi kojima
   `EKSTERNI_BROJ_REZERVACIJE` ili `ORGJED` nedostaje (NULL ili samo razmaci)
   se preskaču: za svaki se u log upisuje upozorenje sa `ZAGLAVLJE` i opisom
   problema, a ostali redovi se normalno obrađuju. Takav red ostaje `NE` dok se
   podaci ne isprave.
2. Preko `ROUSER.Z_V_ORGJED` pronalazi IP servera radnje i naziv PostgreSQL baze (`BOFFICE`).
3. Na PostgreSQL serveru pronalazi `MLPZAGLAVLJA.ID` prema `EKSTERNIBROJ`.
   Ako je konekcija uspela i upit izvršen, a dokument ne postoji (0 redova),
   dokument se smatra već obrisanim u radnji: DELETE servis se ne poziva, a
   Oracle red se menja na `OBRISAN = 'DA'`, `VREME_BRISANJA = SYSDATE`,
   `MLPZAGLAVLJA_SERVER = NULL`. Greška konekcije ili upita i više pronađenih
   dokumenata ostaju greška i red ostaje `NE`.
4. Zatvara PostgreSQL konekciju.
5. Poziva `DELETE http://{ip}:9000/mlpzaglavlja/brisanje` sa parametrima:
   - `mlpzaglavlje`: PostgreSQL ID dokumenta
   - `korisnik`: uvek `adm`, osim ako je izričito promenjeno konfiguracijom
   - `skladiste`: Oracle `ORGJED`
6. Samo posle HTTP `2xx` odgovora čije je telo tačno `OK`, Oracle red menja na:
   - `MLPZAGLAVLJA_SERVER = PostgreSQL ID`
   - `OBRISAN = 'DA'`
   - `VREME_BRISANJA = SYSDATE`

Ako bilo koji korak ne uspe, red ostaje `NE`, greška se upisuje u log, a obrada
ostalih redova se nastavlja.

## Instalacija

Zahtevan je Python 3.10 ili noviji. Ubuntu 22.04 sa Python 3.10.12 je podržan.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

U `.env` uneti stvarne Oracle i PostgreSQL kredencijale. `.env` je isključen iz
Git repozitorijuma.

## Pokretanje

Jedan ciklus obrade:

```bash
python -m otpis_poreska.main --jednom
```

Produkcija koristi cron i pokreće jedan ciklus svakih 20 minuta između `06:00`
i `07:40` po lokalnom vremenu servera. Cron definicija je u `deploy/otpis-poreska.cron`.
Zaštita `flock` sprečava preklapanje izvršavanja.

Kompletno uputstvo za produkcioni server `10.3.0.201`, uključujući pripremu
Ubuntu servera, mrežne provere, konfiguraciju, cron raspored, prvi kontrolisani
start, logove i ažuriranje, nalazi se u
[`deploy/DEPLOY-UBUNTU-22.04.md`](deploy/DEPLOY-UBUNTU-22.04.md).

## Testovi

Testovi ne zahtevaju pristup stvarnim bazama ili HTTP servisu:

```bash
python -m unittest discover -s tests -v
```

Za potpunu produkcionu proveru potrebno je dodatno pokrenuti jedan kontrolisani
zapis prema testnoj radnji.
