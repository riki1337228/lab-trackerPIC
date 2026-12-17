"""Файл даних JSON (SRS §6.2; REQ-F-017…F-019, REQ-NF-002)."""
from pathlib import Path

from .model import Data


class JsonStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> Data:
        """Немає файлу — порожні дані без створення файлу. Файл не відповідає формату — DomainError data_file_invalid."""
        raise NotImplementedError

    def save(self, data: Data) -> None:
        """Атомарний запис: файл містить або попередню, або нову версію повністю; відсутні каталоги створюються."""
        raise NotImplementedError
