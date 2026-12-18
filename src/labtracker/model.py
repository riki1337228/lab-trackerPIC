"""Сутності предметної області (SRS §3)."""

from dataclasses import dataclass, field
from datetime import date

from .errors import DomainError

NAME_MAX, TITLE_MAX = 100, 200
CHANGE_KINDS = ("transition", "undo")  # ADD-004: види записів історії


@dataclass
class StatusChange:
    """Запис історії станів роботи (ADD-004, REQ-F-026): успішний перехід або скасування."""

    at: date
    kind: str  # "transition" | "undo"
    from_status: str
    to_status: str
    score: int | None = None

    def as_dict(self) -> dict:
        """Подання запису і у файлі даних, і в API (однакові поля: ADD-004, REQ-F-026)."""
        return {
            "at": self.at.isoformat(),
            "kind": self.kind,
            "from": self.from_status,
            "to": self.to_status,
            "score": self.score,
        }


@dataclass
class Lab:
    """Лабораторна робота дисципліни (SRS §3).

    Інваріанти (перевіряються сервісом і під час читання файлу): number ≥ 1 і унікальний у
    дисципліні; score заданий лише в стані defended і не більший за max_score;
    previous_status - стан до останнього переходу, None, якщо скасовувати нічого.
    """

    number: int
    title: str
    deadline: date | None = None
    link: str | None = None
    notes: str | None = None
    max_score: int | None = None
    score: int | None = None
    status: str = "not_started"
    previous_status: str | None = None
    history: list[StatusChange] = field(default_factory=list)  # ADD-004


@dataclass
class Discipline:
    """Навчальна дисципліна з її роботами; назва унікальна без урахування регістру."""

    name: str
    labs: list[Lab] = field(default_factory=list)


@dataclass
class Data:
    """Увесь вміст файлу даних.

    Attributes:
        disciplines: дисципліни в порядку збереження.
        last_reminder: дата останнього нагадування (поле формату файлу; через API не надається).
        format_version: версія формату, з якої прочитано файл; записується завжди версія 2.
    """

    disciplines: list[Discipline] = field(default_factory=list)
    last_reminder: date | None = None
    format_version: int = 2  # ADD-004, REQ-NF-012


def _clean_text(value, field_name: str, limit: int, what: str) -> str:
    if not isinstance(value, str):
        raise DomainError(
            "invalid_value", f"{what} має бути рядком.", {"field": field_name, "expected": "string"}
        )
    text = value.strip()
    if not text:
        raise DomainError("missing_field", f"{what} не може бути порожньою.", {"field": field_name})
    if len(text) > limit:
        raise DomainError(
            "invalid_value",
            f"{what} довша за {limit} символів ({len(text)}).",
            {"field": field_name, "expected": f"1..{limit} символів"},
        )
    return text


def clean_name(value) -> str:
    """Перевірити й нормалізувати назву дисципліни.

    Returns:
        Рядок без крайніх пробілів довжиною 1…100 символів.

    Raises:
        DomainError: invalid_value - не рядок або задовгий; missing_field - порожній.
    """
    return _clean_text(value, "name", NAME_MAX, "Назва дисципліни")


def clean_title(value) -> str:
    """Перевірити й нормалізувати назву роботи (як clean_name, але 1…200 символів)."""
    return _clean_text(value, "title", TITLE_MAX, "Назва роботи")


def same_name(a: str, b: str) -> bool:
    """Порівняння назв без урахування регістру й крайніх пробілів (REQ-F-022)."""
    return a.strip().casefold() == b.strip().casefold()
