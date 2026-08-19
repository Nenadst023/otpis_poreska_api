# Otpis poreska API

Servis obrađuje zahteve za brisanje dokumenata evidentirane u Oracle tabeli
`PORTAL.OTPIS_ROBE_PORESKA_OBRISANE_REZ`.

## Tok obrade

1. Iz Oracle tabele uzima redove sa `OBRISAN = 'NE'`.
2. Preko `ROUSER.Z_V_ORGJED` pronalazi IP servera radnje i naziv PostgreSQL baze (`BOFFICE`).
3. Na PostgreSQL serveru pronalazi `MLPZAGLAVLJA.ID` prema `EKSTERNIBROJ`.
4. Zatvara PostgreSQL konekciju.
5. Poziva `DELETE http://{ip}:9000/mlpzaglavlja/brisanje` sa parametrima:
   - `mlpzaglavlje`: PostgreSQL ID dokumenta
   - `korisnik`: uvek `adm`, osim ako je izričito promenjeno konfiguracijom
   - `skladiste`: Oracle `ORGJED`
6. Samo posle HTTP `2xx` odgovora čije je telo tačno `OK`, Oracle red menja na:
   - `MLPZAGLAVLJE = PostgreSQL ID`
   - `OBRISAN = 'DA'`
   - `VREME_BRISANJA = SYSDATE`

Ako bilo koji korak ne uspe, red ostaje `NE`, greška se upisuje u log, a obrada
ostalih redova se nastavlja.

## Instalacija

Zahtevan je Python 3.11 ili noviji.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

U `.env` uneti stvarne Oracle i PostgreSQL kredencijale. `.env` je isključen iz
Git repozitorijuma.

## Pokretanje

Jedan ciklus, pogodan za proveru:

```bash
python -m otpis_poreska.main --jednom
```

Kontinuiran rad sa intervalom iz konfiguracije:

```bash
python -m otpis_poreska.main
```

Primer `systemd` jedinice nalazi se u `deploy/otpis-poreska.service`.

## Testovi

Testovi ne zahtevaju pristup stvarnim bazama ili HTTP servisu:

```bash
python -m unittest discover -s tests -v
```

Za potpunu produkcionu proveru potrebno je dodatno pokrenuti jedan kontrolisani
zapis prema testnoj radnji.

