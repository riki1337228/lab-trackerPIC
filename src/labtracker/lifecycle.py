"""Життєвий цикл лабораторної роботи (SRS §4; REQ-F-009…F-013, REQ-NF-007). Без вводу-виводу."""
from datetime import date

STATUSES = ("not_started", "in_progress", "submitted", "returned", "defended")


def allowed_targets(current: str) -> list[str]:
    """Стани, у які дозволено перехід із `current`, у порядку STATUSES."""
    raise NotImplementedError


def can_transition(current: str, target: str) -> bool:
    raise NotImplementedError


def apply_transition(status: str, max_score: int | None, target: str, score: int | None) -> tuple[str, str, int | None]:
    """Перехід. Повертає (новий стан, попередній стан, бали). Порушення — DomainError."""
    raise NotImplementedError


def apply_undo(status: str, previous: str | None, score: int | None) -> tuple[str, None, int | None]:
    """Скасування останнього переходу. Повертає (стан, попередній=None, бали). Немає що скасувати — DomainError."""
    raise NotImplementedError


def is_overdue(status: str, deadline: date | None, today: date) -> bool:
    raise NotImplementedError
