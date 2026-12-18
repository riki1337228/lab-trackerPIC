"""Налаштування зі змінних середовища (REQ-NF-008, REQ-NF-009, REQ-NF-010)."""

import os
import re
from datetime import date
from pathlib import Path

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _home() -> Path:
    return Path.home() / ".labtracker"


def data_path() -> Path:
    """Файл даних: LABTRACKER_DATA або ~/.labtracker/data.json (SRS §6.2)."""
    value = os.environ.get("LABTRACKER_DATA")
    return Path(value) if value else _home() / "data.json"


def log_path() -> Path:
    """Файл журналу: LABTRACKER_LOG або ~/.labtracker/labtracker.log (ADD-002)."""
    value = os.environ.get("LABTRACKER_LOG")
    return Path(value) if value else _home() / "labtracker.log"


def port() -> int:
    """Порт API: LABTRACKER_PORT або 8765 (ADD-001, REQ-NF-009)."""
    value = os.environ.get("LABTRACKER_PORT")
    return int(value) if value else 8765


def parse_date(value: str) -> date:
    """Строга дата РРРР-ММ-ДД. Некоректне значення — ValueError."""
    if not isinstance(value, str) or not _ISO_DATE.match(value):
        raise ValueError(f"очікується дата РРРР-ММ-ДД, отримано {value!r}")
    return date.fromisoformat(value)


def today() -> date:
    """Сьогоднішня дата: LABTRACKER_TODAY (РРРР-ММ-ДД) або системна.

    Raises:
        ValueError: некоректне значення LABTRACKER_TODAY.
    """
    value = os.environ.get("LABTRACKER_TODAY")
    return parse_date(value) if value else date.today()
