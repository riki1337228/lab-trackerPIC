"""Сценарії використання (REQ-F-001…F-015, F-021…F-024): спільне ядро для API і CLI (ADD-001).

Методи повертають подання для API (ADD-001 §4): дати ISO, коди станів, null для відсутніх значень.
Порушення правил — DomainError з кодом єдиної моделі помилок. Кожна зміна даних записується в журнал (ADD-002).
"""
from datetime import date
from typing import Callable

from . import config
from .storage import JsonStore


class Service:
    def __init__(self, store: JsonStore, today: Callable[[], date] = config.today):
        self.store = store
        self.today = today

    # --- дисципліни ---
    def list_disciplines(self) -> list[dict]:
        raise NotImplementedError

    def create_discipline(self, name) -> dict:
        raise NotImplementedError

    def rename_discipline(self, name: str, new_name) -> dict:
        raise NotImplementedError

    def delete_discipline(self, name: str, confirm: bool = False) -> None:
        raise NotImplementedError

    # --- роботи ---
    def list_labs(self, discipline: str | None = None) -> list[dict]:
        raise NotImplementedError

    def create_lab(self, discipline: str, payload: dict) -> dict:
        raise NotImplementedError

    def get_lab(self, discipline: str, number: int) -> dict:
        raise NotImplementedError

    def update_lab(self, discipline: str, number: int, payload: dict) -> dict:
        raise NotImplementedError

    def delete_lab(self, discipline: str, number: int) -> None:
        raise NotImplementedError

    # --- життєвий цикл ---
    def change_status(self, discipline: str, number: int, status, score=None) -> dict:
        raise NotImplementedError

    def undo(self, discipline: str, number: int) -> dict:
        raise NotImplementedError

    # --- огляд ---
    def overview(self) -> dict:
        raise NotImplementedError

    def summary(self, discipline: str | None = None):
        raise NotImplementedError
