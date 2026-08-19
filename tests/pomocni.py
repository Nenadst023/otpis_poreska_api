from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from otpis_poreska.config import Podesavanja


def podesavanja(**izmene: Any) -> Podesavanja:
    vrednosti = {
        "oracle_dsn": "oracle:1521/test",
        "oracle_korisnik": "portal",
        "oracle_lozinka": "tajna",
        "postgres_korisnik": "postgres",
        "postgres_lozinka": "tajna",
    }
    vrednosti.update(izmene)
    return Podesavanja(**vrednosti)


class LazniKursor:
    def __init__(
        self,
        *,
        fetchall_redovi: Iterable[tuple[Any, ...]] = (),
        fetchmany_redovi: Iterable[tuple[Any, ...]] = (),
        rowcount: int = 0,
    ) -> None:
        self.fetchall_redovi = list(fetchall_redovi)
        self.fetchmany_redovi = list(fetchmany_redovi)
        self.rowcount = rowcount
        self.sql: str | None = None
        self.parametri: Any = None
        self.zatvoren = False

    def execute(self, sql: str, *args: Any, **kwargs: Any) -> None:
        self.sql = sql
        self.parametri = kwargs if kwargs else (args[0] if args else None)

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.fetchall_redovi

    def fetchmany(self, _velicina: int) -> list[tuple[Any, ...]]:
        return self.fetchmany_redovi

    def close(self) -> None:
        self.zatvoren = True


class LaznaKonekcija:
    def __init__(self, kursor: LazniKursor) -> None:
        self._kursor = kursor
        self.commit_pozvan = False
        self.rollback_pozvan = False
        self.zatvorena = False

    def cursor(self) -> LazniKursor:
        return self._kursor

    def commit(self) -> None:
        self.commit_pozvan = True

    def rollback(self) -> None:
        self.rollback_pozvan = True

    def close(self) -> None:
        self.zatvorena = True

