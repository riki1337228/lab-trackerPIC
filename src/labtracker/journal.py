"""Журнал дій системи у форматі JSON Lines (ADD-002, REQ-NF-010)."""
from pathlib import Path


def configure(path: Path | None = None) -> Path:
    """Налаштувати журнал (за замовчуванням config.log_path()). Повертає шлях до файлу."""
    raise NotImplementedError


def log_event(event: str, level: str = "INFO", **fields) -> None:
    """Записати подію: рядок JSON з полями ts, level, event і переданими полями."""
    raise NotImplementedError
