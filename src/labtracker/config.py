"""Налаштування зі змінних середовища (REQ-NF-008, REQ-NF-009, REQ-NF-010)."""
import os
from datetime import date
from pathlib import Path


def data_path() -> Path:
    """Файл даних: LABTRACKER_DATA або ~/.labtracker/data.json (SRS §6.2)."""
    raise NotImplementedError


def log_path() -> Path:
    """Файл журналу: LABTRACKER_LOG або ~/.labtracker/labtracker.log (ADD-002)."""
    raise NotImplementedError


def port() -> int:
    """Порт API: LABTRACKER_PORT або 8765 (ADD-001, REQ-NF-009)."""
    raise NotImplementedError


def today() -> date:
    """Сьогоднішня дата: LABTRACKER_TODAY (РРРР-ММ-ДД) або системна. Некоректне значення — ValueError."""
    raise NotImplementedError
