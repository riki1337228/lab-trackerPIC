"""Звіт по журналу дій (ADD-002, REQ-NF-011). Запуск: python -m labtracker.logreport <файл>."""
import sys
from pathlib import Path


def summarize(path: Path) -> dict:
    """Повертає {'events': {...}, 'levels': {...}, 'http_status': {...}, 'rejected_codes': {...}, 'errors': [...], 'corrupted': n, 'total': n}."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
