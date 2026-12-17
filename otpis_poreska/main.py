from __future__ import annotations

import argparse
import logging
import signal
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from threading import Event

from .config import GreskaKonfiguracije, Podesavanja, ucitaj_podesavanja
from .obrada import ObradaBrisanja
from .oracle_baza import OracleBaza
from .postgres_baza import PostgresBaza
from .servis_brisanja import KlijentBrisanja


def podesi_logovanje(podesavanja: Podesavanja) -> None:
    nivo = getattr(logging, podesavanja.log_nivo, None)
    if not isinstance(nivo, int):
        raise GreskaKonfiguracije(
            f"Nepoznat LOG_NIVO: {podesavanja.log_nivo!r}."
        )

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    konzola = logging.StreamHandler()
    konzola.setFormatter(formatter)
    handleri: list[logging.Handler] = [konzola]

    if podesavanja.log_datoteka:
        log_putanja = Path(podesavanja.log_datoteka)
        log_putanja.parent.mkdir(parents=True, exist_ok=True)
        datoteka = RotatingFileHandler(
            log_putanja, maxBytes=10 * 1024 * 1024, backupCount=10, encoding="utf-8"
        )
        datoteka.setFormatter(formatter)
        handleri.append(datoteka)

    logging.basicConfig(level=nivo, handlers=handleri, force=True)


def napravi_obradu(podesavanja: Podesavanja) -> ObradaBrisanja:
    return ObradaBrisanja(
        oracle=OracleBaza(podesavanja),
        postgres=PostgresBaza(podesavanja),
        klijent_brisanja=KlijentBrisanja(podesavanja),
        velicina_serije=podesavanja.velicina_serije,
    )


def _argumenti(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Brisanje poreskih otpisa na serverima radnji."
    )
    parser.add_argument(
        "--jednom",
        action="store_true",
        help="Obradi jedan ciklus i završi proces.",
    )
    parser.add_argument(
        "--env",
        default=".env",
        help="Putanja do konfiguracione .env datoteke.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    argumenti = _argumenti(argv)
    try:
        podesavanja = ucitaj_podesavanja(argumenti.env)
        podesi_logovanje(podesavanja)
    except GreskaKonfiguracije as exc:
        print(f"Greška konfiguracije: {exc}", file=sys.stderr)
        return 2

    logger = logging.getLogger(__name__)
    obrada = napravi_obradu(podesavanja)
    zaustavljanje = Event()

    def zaustavi(_signal: int, _okvir: object) -> None:
        logger.info("Primljen signal za zaustavljanje servisa.")
        zaustavljanje.set()

    signal.signal(signal.SIGTERM, zaustavi)
    signal.signal(signal.SIGINT, zaustavi)

    while not zaustavljanje.is_set():
        try:
            ishod = obrada.obradi_ciklus()
            logger.info(
                "Ciklus završen: ukupno=%s uspešno=%s nije_pronađeno=%s "
                "neuspešno=%s preskočeno_neispravnih=%s",
                ishod.ukupno,
                ishod.uspesno,
                ishod.nije_pronadjeno,
                ishod.neuspesno,
                ishod.neispravno,
            )
        except Exception:
            logger.exception("Ceo ciklus obrade nije mogao da se izvrši.")
            if argumenti.jednom:
                return 1

        if argumenti.jednom:
            break
        zaustavljanje.wait(podesavanja.interval_sekundi)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

