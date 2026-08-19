# Deploy na Ubuntu 22.04

Uputstvo je pripremljeno za sledeće produkciono okruženje:

| Stavka | Vrednost |
|---|---|
| Server | `10.3.0.201` |
| Operativni sistem | Ubuntu Server 22.04 LTS |
| Administrativni korisnik | `gomex-admin` |
| Python | 3.10.12 |
| Aplikacija | `/opt/otpis-poreska-api` |
| Konfiguracija | `/etc/otpis-poreska-api.env` |
| Aplikacioni log | `/var/log/otpis-poreska/servis.log` |
| Cron log | `/var/log/otpis-poreska/cron.log` |
| Raspored | svakog dana u `06:15` i `06:45` |

Python 3.10.12 koji je već instaliran je dovoljan. Oracle konekcija radi u
`python-oracledb` thin režimu, pa Oracle Instant Client nije potreban za
standardnu konekciju korisničkim imenom i lozinkom.

## 1. Provera vremenske zone

Cron koristi lokalno vreme servera. Pre instalacije proveriti:

```bash
timedatectl status
date
```

Termini `06:15` i `06:45` moraju odgovarati željenom poslovnom vremenu. Ako
server nije u vremenskoj zoni `Europe/Belgrade`, promenu vremenske zone uraditi
samo uz saglasnost infrastrukturnog tima jer utiče na sve procese na serveru.

## 2. Mrežni i bazni preduslovi

Server `10.3.0.201` mora imati pristup:

- Oracle serveru na portu `1521`;
- PostgreSQL serverima radnji na portu `5432`;
- DELETE servisima radnji na portu `9000`;
- GitHub-u tokom preuzimanja i ažuriranja koda.

Oracle korisnik mora imati:

- `SELECT` i `UPDATE` nad `PORTAL.OTPIS_ROBE_PORESKA_OBRISANE_REZ`;
- `SELECT` nad `ROUSER.Z_V_ORGJED`.

Zajednički PostgreSQL korisnik mora imati `CONNECT` na bazu iz kolone
`BOFFICE` i `SELECT` nad tabelom `MLPZAGLAVLJA`.

Instalirati potrebne pakete:

```bash
sudo apt update
sudo apt install -y git python3-venv netcat-openbsd cron util-linux
```

Primer mrežne provere bez slanja DELETE zahteva:

```bash
nc -vz ORACLE_IP 1521
nc -vz 10.111.118.10 5432
nc -vz 10.111.118.10 9000
```

`ORACLE_IP` zameniti stvarnom Oracle adresom. Mrežna pravila moraju pokriti sve
IP adrese radnji koje vraća `ROUSER.Z_V_ORGJED`.

## 3. Sistemski korisnik i direktorijumi

Cron proces radi pod namenskim korisnikom bez interaktivnog pristupa:

```bash
getent group otpis-poreska >/dev/null || sudo groupadd --system otpis-poreska
id -u otpis-poreska >/dev/null 2>&1 || sudo useradd --system \
  --gid otpis-poreska --no-create-home --shell /usr/sbin/nologin otpis-poreska
sudo install -d -o gomex-admin -g otpis-poreska -m 2750 /opt/otpis-poreska-api
sudo install -d -o otpis-poreska -g otpis-poreska -m 0750 /var/log/otpis-poreska
```

Komande proveravaju da li grupa i korisnik već postoje, pa se mogu ponoviti.

## 4. Preuzimanje aplikacije

Kao korisnik `gomex-admin` izvršiti:

```bash
git clone https://github.com/Nenadst023/otpis_poreska_api.git \
  /opt/otpis-poreska-api
cd /opt/otpis-poreska-api
```

Repozitorijum je privatan. Za HTTPS se koristi GitHub korisničko ime i Personal
Access Token umesto GitHub lozinke. Alternativa je SSH deploy key.

Obezbediti servisnom korisniku pravo čitanja aplikacije:

```bash
sudo chgrp -R otpis-poreska /opt/otpis-poreska-api
sudo chmod -R g+rX /opt/otpis-poreska-api
```

## 5. Virtuelno Python okruženje

```bash
cd /opt/otpis-poreska-api
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
sudo chgrp -R otpis-poreska .venv
sudo chmod -R g+rX .venv
```

## 6. Produkciona konfiguracija

Konfiguracija i lozinke ostaju van Git repozitorijuma:

```bash
cd /opt/otpis-poreska-api
sudo install -m 0640 -o root -g otpis-poreska \
  .env.example /etc/otpis-poreska-api.env
sudo nano /etc/otpis-poreska-api.env
```

Uneti stvarne vrednosti:

```dotenv
ORACLE_DSN=ORACLE_IP:1521/NAZIV_SERVISA
ORACLE_KORISNIK=portal
ORACLE_LOZINKA=STVARNA_ORACLE_LOZINKA

POSTGRES_KORISNIK=ZAJEDNICKI_POSTGRES_KORISNIK
POSTGRES_LOZINKA=STVARNA_POSTGRES_LOZINKA
POSTGRES_PORT=5432
POSTGRES_CONNECT_TIMEOUT=5

HTTP_PORT=9000
HTTP_CONNECT_TIMEOUT=5
HTTP_READ_TIMEOUT=30
HTTP_KORISNIK=adm

VELICINA_SERIJE=100
LOG_NIVO=INFO
LOG_DATOTEKA=/var/log/otpis-poreska/servis.log
```

`INTERVAL_SEKUNDI` nije bitan za produkciju jer cron koristi `--jednom`. Ako
lozinka sadrži razmak ili znak `#`, staviti celu vrednost između dvostrukih
navodnika. Stvarne lozinke ne upisivati u fajlove repozitorijuma.

## 7. Bezbedne tehničke provere

Sledeće komande ne pristupaju stvarnim bazama i ne brišu dokumente:

```bash
cd /opt/otpis-poreska-api
.venv/bin/python -m compileall -q otpis_poreska tests
.venv/bin/python -m unittest discover -s tests -v
```

Pre prvog izvršavanja proveriti sve redove koji čekaju obradu:

```sql
SELECT t.zaglavlje,
       t.eksterni_broj_rezervacije,
       t.mlpzaglavlje,
       t.obrisan,
       t.orgjed,
       t.vreme_brisanja
  FROM portal.otpis_robe_poreska_obrisane_rez t
 WHERE t.obrisan = 'NE'
 ORDER BY t.zaglavlje;
```

> **Važno:** svaki cron start obrađuje do `VELICINA_SERIJE` redova sa
> `OBRISAN='NE'`. Opcija `--jednom` izvršava stvarno brisanje i nije connection
> test. Za prvi start ostaviti samo odobren kontrolni zahtev ili obezbediti
> produkcioni termin.

## 8. Instalacija cron rasporeda

Instalirati cron i rotaciju izlaznog loga:

```bash
cd /opt/otpis-poreska-api
sudo install -m 0644 -o root -g root \
  deploy/otpis-poreska.cron /etc/cron.d/otpis-poreska
sudo install -m 0644 -o root -g root \
  deploy/otpis-poreska.logrotate /etc/logrotate.d/otpis-poreska
sudo systemctl enable --now cron
sudo systemctl status cron --no-pager
```

Instalirana cron definicija sadrži:

```cron
15,45 6 * * * otpis-poreska /usr/bin/flock -n /run/lock/otpis-poreska.lock ...
```

To znači svakog dana u `06:15` i `06:45`, prema vremenskoj zoni servera.
`flock -n` sprečava da drugi ciklus počne ako prethodni još radi. U tom slučaju
drugi ciklus se preskače, umesto da dva procesa obrade isti Oracle red.

Proveriti instaliranu definiciju:

```bash
sudo cat /etc/cron.d/otpis-poreska
sudo journalctl -u cron --since today --no-pager
```

## 9. Prvi kontrolisani ciklus

Tek kada je kontrolni Oracle zahtev spreman, istu komandu koju koristi cron
možeš jednom pokrenuti ručno:

```bash
sudo -u otpis-poreska /usr/bin/flock -n \
  /run/lock/otpis-poreska.lock /bin/sh -c \
  'cd /opt/otpis-poreska-api && exec .venv/bin/python -m otpis_poreska.main --jednom --env /etc/otpis-poreska-api.env'
```

Pratiti aplikacioni log:

```bash
sudo tail -F /var/log/otpis-poreska/servis.log
```

Posle poruke `Dokument obrisan` proveriti Oracle rezultat:

```sql
SELECT t.zaglavlje,
       t.eksterni_broj_rezervacije,
       t.mlpzaglavlje,
       t.obrisan,
       t.vreme_brisanja
  FROM portal.otpis_robe_poreska_obrisane_rez t
 WHERE t.zaglavlje = :kontrolno_zaglavlje;
```

Očekivano je da `MLPZAGLAVLJE` sadrži PostgreSQL ID, `OBRISAN` bude `DA`, a
`VREME_BRISANJA` bude popunjeno.

## 10. Logovi i nadzor

```bash
sudo tail -F /var/log/otpis-poreska/servis.log
sudo tail -F /var/log/otpis-poreska/cron.log
sudo journalctl -u cron --since today --no-pager
```

`servis.log` se rotira unutar aplikacije na 10 MB i čuva deset prethodnih
datoteka. `cron.log` se rotira nedeljno pomoću instalirane logrotate definicije.

## 11. Ažuriranje aplikacije

Ažuriranje raditi van termina `06:15–06:45`. Ako to nije moguće, privremeno
isključiti cron pre izmene:

```bash
sudo install -d -m 0755 /etc/cron.disabled
sudo mv /etc/cron.d/otpis-poreska /etc/cron.disabled/otpis-poreska
```

Zatim, kao `gomex-admin`:

```bash
cd /opt/otpis-poreska-api
git status --short
git pull --ff-only
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m compileall -q otpis_poreska tests
.venv/bin/python -m unittest discover -s tests -v
sudo chgrp -R otpis-poreska /opt/otpis-poreska-api
sudo chmod -R g+rX /opt/otpis-poreska-api
```

Ako `git status --short` prikaže lokalne izmene, ne raditi `git pull` dok se ne
utvrdi kome pripadaju i da li ih treba sačuvati.

Ako je cron bio isključen, vratiti ga:

```bash
sudo mv /etc/cron.disabled/otpis-poreska /etc/cron.d/otpis-poreska
sudo chown root:root /etc/cron.d/otpis-poreska
sudo chmod 0644 /etc/cron.d/otpis-poreska
```

## 12. Povratak na prethodnu verziju

Prvo privremeno isključiti cron kao u prethodnom koraku, pa izabrati prethodni
provereni commit bez brisanja lokalnih fajlova:

```bash
cd /opt/otpis-poreska-api
git log --oneline -10
git switch --detach PRETHODNI_COMMIT
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Posle provere vratiti cron fajl. Povratak na aktuelni `main`:

```bash
cd /opt/otpis-poreska-api
git switch main
git pull --ff-only
.venv/bin/python -m pip install -r requirements.txt
```

