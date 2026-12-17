"""Сутності предметної області (SRS §3)."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Lab:
    number: int
    title: str
    deadline: date | None = None
    link: str | None = None
    notes: str | None = None
    max_score: int | None = None
    score: int | None = None
    status: str = "not_started"
    previous_status: str | None = None


@dataclass
class Discipline:
    name: str
    labs: list[Lab] = field(default_factory=list)


@dataclass
class Data:
    disciplines: list[Discipline] = field(default_factory=list)
    last_reminder: date | None = None
    format_version: int = 1


def clean_name(value) -> str:
    """Назва дисципліни: рядок, обрізаний від крайніх пробілів, 1…100 символів. Інакше — DomainError."""
    raise NotImplementedError


def clean_title(value) -> str:
    """Назва роботи: рядок, обрізаний, 1…200 символів. Інакше — DomainError."""
    raise NotImplementedError


def same_name(a: str, b: str) -> bool:
    """Порівняння назв без урахування регістру й крайніх пробілів (REQ-F-022)."""
    raise NotImplementedError
