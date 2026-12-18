"""Журнал дій системи у форматі JSON Lines (ADD-002, REQ-NF-010)."""

import json
import logging
from datetime import datetime
from pathlib import Path

from . import config

_LOGGER = logging.getLogger("labtracker")


class _JsonLinesFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        row = {
            "ts": datetime.fromtimestamp(record.created)
            .astimezone()
            .isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        row.update(getattr(record, "fields", {}))
        return json.dumps(row, ensure_ascii=False, default=str)


def configure(path: Path | None = None) -> Path:
    """Налаштувати журнал (за замовчуванням config.log_path()). Повертає шлях до файлу."""
    path = Path(path) if path else config.log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    for handler in list(_LOGGER.handlers):
        handler.close()
        _LOGGER.removeHandler(handler)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(_JsonLinesFormatter())
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)
    _LOGGER.propagate = False
    return path


def log_event(event: str, level: str = "INFO", **fields) -> None:
    """Записати подію: рядок JSON з полями ts, level, event і переданими полями.

    Якщо журнал ще не налаштовано, перший виклик налаштовує його на config.log_path().

    Args:
        event: назва події, наприклад lab.created.
        level: INFO, WARNING або ERROR.
        **fields: додаткові поля запису; лише ідентифікатори, без нотаток і посилань.
    """
    if not _LOGGER.handlers:
        configure()
    _LOGGER.log(getattr(logging, level), event, extra={"fields": fields})
