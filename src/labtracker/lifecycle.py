"""Життєвий цикл лабораторної роботи (SRS §4; REQ-F-009…F-013, REQ-NF-007). Без вводу-виводу."""

from datetime import date

from .errors import DomainError

STATUSES = ("not_started", "in_progress", "submitted", "returned", "defended")
DISPLAY = {  # REQ-F-024: назви для показу
    "not_started": "Не розпочата",
    "in_progress": "Виконується",
    "submitted": "Здана",
    "returned": "Повернута на доопрацювання",
    "defended": "Захищена",
}
_TRANSITIONS = {  # SRS §4: «повернута» лише зі «здана»; «захищена» — кінцевий
    "not_started": {"in_progress", "submitted", "defended"},
    "in_progress": {"submitted", "defended"},
    "submitted": {"returned", "defended"},
    "returned": {"submitted", "defended"},
    "defended": set(),
}
_OVERDUE_STATES = {"not_started", "in_progress"}


def allowed_targets(current: str) -> list[str]:
    """Стани, у які дозволено перехід із `current`, у порядку STATUSES."""
    return [s for s in STATUSES if s in _TRANSITIONS.get(current, set())]


def can_transition(current: str, target: str) -> bool:
    """Чи дозволено перехід current -> target за діаграмою SRS §4 (невідомий стан - ні)."""
    return target in _TRANSITIONS.get(current, set())


def _is_score(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def apply_transition(
    status: str, max_score: int | None, target: str, score: int | None
) -> tuple[str, str, int | None]:
    """Перевірити й виконати перехід стану.

    Спершу перевіряється сам запит (коди invalid_value / missing_field, 400), потім
    відповідність поточним даним (transition_not_allowed, max_score_required,
    score_out_of_range, 409).

    Args:
        status: поточний стан.
        max_score: максимальний бал роботи.
        target: цільовий стан.
        score: бали; обов'язкові лише для defended.

    Returns:
        (новий стан, попередній стан, бали або None).

    Raises:
        DomainError: порушення будь-якого з правил вище.
    """
    if target not in STATUSES:
        raise DomainError(
            "invalid_value",
            f"Невідомий стан «{target}». Допустимі стани: {', '.join(STATUSES)}.",
            {"field": "status", "expected": list(STATUSES)},
        )
    if score is not None and not _is_score(score):
        raise DomainError(
            "invalid_value",
            f"Поле score має бути цілим числом ≥ 0, отримано «{score}».",
            {"field": "score", "expected": "integer >= 0"},
        )
    if target != "defended" and score is not None:
        raise DomainError(
            "invalid_value",
            "Бали вказуються лише при переході в стан defended.",
            {"field": "score"},
        )
    if target == "defended" and score is None:
        raise DomainError(
            "missing_field",
            "Для переходу в стан defended вкажіть отримані бали (поле score).",
            {"field": "score"},
        )
    if not can_transition(status, target):
        allowed = allowed_targets(status)
        hint = ", ".join(allowed) if allowed else "немає (можливе лише скасування)"
        raise DomainError(
            "transition_not_allowed",
            f"Перехід «{DISPLAY[status]}» → «{DISPLAY[target]}» не дозволено. "
            f"Дозволені переходи — {hint}.",
            {"current_status": status, "allowed": allowed},
        )
    if target == "defended":
        if max_score is None:
            raise DomainError(
                "max_score_required",
                "Спочатку задайте максимальний бал роботи (поле max_score).",
                {"field": "max_score"},
            )
        if score > max_score:
            raise DomainError(
                "score_out_of_range",
                f"Бали {score} перевищують максимальний бал {max_score}.",
                {"field": "score", "max_score": max_score},
            )
    return target, status, score if target == "defended" else None


def apply_undo(
    status: str, previous: str | None, score: int | None
) -> tuple[str, None, int | None]:
    """Скасування останнього переходу.

    Повернутися можна лише в незахищений стан («захищена» - кінцевий), тому бали завжди
    очищуються (REQ-F-012).

    Returns:
        (попередній стан, None, None).

    Raises:
        DomainError: undo_unavailable - previous дорівнює None.
    """
    if previous is None:
        raise DomainError(
            "undo_unavailable", "Немає переходу, який можна скасувати.", {"current_status": status}
        )
    return previous, None, None


def is_overdue(status: str, deadline: date | None, today: date) -> bool:
    """REQ-F-013: дедлайн задано, він раніше за сьогодні, стан not_started або in_progress."""
    return deadline is not None and deadline < today and status in _OVERDUE_STATES
