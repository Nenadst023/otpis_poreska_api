# Changelog

## [Neobjavljeno]

### Izmenjeno
- Zahtevi kojima `EKSTERNI_BROJ_REZERVACIJE` ili `ORGJED` nedostaje (NULL ili
  samo razmaci) više ne prekidaju ceo ciklus obrade. Preskaču se, a za svaki se
  u log upisuje upozorenje sa `ZAGLAVLJE` i opisom problema. Ostali zahtevi se
  normalno obrađuju.
- Dokument koji ne postoji u back office bazi radnje (konekcija i upit uspeli,
  0 redova) smatra se već obrisanim: Oracle red dobija `OBRISAN = 'DA'` i
  `MLPZAGLAVLJA_SERVER = NULL`, bez poziva DELETE servisa. Ranije je takav red
  zauvek ostajao `NE` i zauzimao mesto u svakom ciklusu.
- Zbirni red na kraju ciklusa sadrži i broj nepronađenih dokumenata
  (`nije_pronađeno`) i preskočenih neispravnih zahteva
  (`preskočeno_neispravnih`).

- Cron raspored: umesto `06:15` i `06:45`, ciklus se pokreće svakih 20 minuta
  od `06:00` do `07:40`.

### Ispravljeno
- Test za potvrdu brisanja u Oracle bazi usklađen sa nazivom kolone
  `MLPZAGLAVLJA_SERVER` (isto i u README-u i uputstvu za deploy).
