"""Файл даних JSON (SRS §6.2; REQ-F-017…F-019, REQ-NF-002).

Читаються версії формату 1 і 2, записується завжди версія 2 з історією станів (ADD-004, REQ-NF-012).
"""

import json
import os
from pathlib import Path

from .config import parse_date
from .errors import DomainError
from .lifecycle import STATUSES
from .model import CHANGE_KINDS, NAME_MAX, TITLE_MAX, Data, Discipline, Lab, StatusChange

FORMAT_VERSION = 2  # записується завжди (REQ-NF-012)
READABLE_VERSIONS = (1, 2)  # версія 1 — без історії станів
INVALID_MESSAGE = "Файл даних пошкоджено або він має невідомий формат. Дані не змінено."


class _FormatError(Exception):
    """Внутрішня причина, чому файл не відповідає формату (для журналу)."""


def _int(value, minimum: int, nullable: bool = False):
    if value is None and nullable:
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise _FormatError(f"очікується ціле ≥ {minimum}, отримано {value!r}")
    return value


def _text(value, limit: int | None = None, nullable: bool = False):
    if value is None and nullable:
        return None
    if not isinstance(value, str) or (limit is not None and not (0 < len(value.strip()) <= limit)):
        raise _FormatError(f"некоректний рядок {value!r}")
    return value


def _date(value, nullable: bool = True):
    if value is None:
        if not nullable:
            raise _FormatError("відсутня дата")
        return None
    try:
        return parse_date(value)
    except ValueError as e:
        raise _FormatError(str(e)) from e


def _status(value, nullable: bool = False):
    if value is None and nullable:
        return None
    if value not in STATUSES:
        raise _FormatError(f"невідомий стан {value!r}")
    return value


def _field(obj: dict, key: str):
    if key not in obj:
        raise _FormatError(f"відсутнє поле {key!r}")
    return obj[key]


def _history(raw) -> list[StatusChange]:
    if not isinstance(raw, list):
        raise _FormatError("history має бути масивом")
    out = []
    for r in raw:
        if not isinstance(r, dict):
            raise _FormatError("запис історії має бути об'єктом")
        kind = _field(r, "kind")
        if kind not in CHANGE_KINDS:
            raise _FormatError(f"невідомий вид запису історії {kind!r}")
        out.append(
            StatusChange(
                _date(_field(r, "at"), nullable=False),
                kind,
                _status(_field(r, "from")),
                _status(_field(r, "to")),
                _int(_field(r, "score"), 0, nullable=True),
            )
        )
    return out


def _parse_lab(obj, version: int) -> Lab:
    if not isinstance(obj, dict):
        raise _FormatError("робота має бути об'єктом")
    lab = Lab(
        number=_int(_field(obj, "number"), 1),
        title=_text(_field(obj, "title"), TITLE_MAX),
        deadline=_date(_field(obj, "deadline")),
        link=_text(_field(obj, "link"), nullable=True),
        notes=_text(_field(obj, "notes"), nullable=True),
        max_score=_int(_field(obj, "max_score"), 1, nullable=True),
        score=_int(_field(obj, "score"), 0, nullable=True),
        status=_status(_field(obj, "status")),
        previous_status=_status(_field(obj, "previous_status"), nullable=True),
        history=_history(_field(obj, "history")) if version >= 2 else [],
    )
    if (
        lab.status == "defended"
    ):  # SRS §3: бали обов'язкові в стані defended і не більші за максимум
        if lab.score is None or lab.max_score is None or lab.score > lab.max_score:
            raise _FormatError(f"робота №{lab.number}: некоректні бали захищеної роботи")
    elif lab.score is not None:
        raise _FormatError(f"робота №{lab.number}: бали в незахищеній роботі")
    return lab


def _parse(obj) -> Data:
    if not isinstance(obj, dict):
        raise _FormatError("корінь має бути об'єктом")
    version = _field(obj, "format_version")
    if isinstance(version, bool) or version not in READABLE_VERSIONS:
        raise _FormatError(f"непідтримувана версія формату {version!r}")
    disciplines_raw = _field(obj, "disciplines")
    if not isinstance(disciplines_raw, list):
        raise _FormatError("disciplines має бути масивом")
    disciplines, names = [], set()
    for d in disciplines_raw:
        if not isinstance(d, dict):
            raise _FormatError("дисципліна має бути об'єктом")
        name = _text(_field(d, "name"), NAME_MAX)
        key = name.strip().casefold()
        if key in names:
            raise _FormatError(f"дублікат дисципліни {name!r}")
        names.add(key)
        labs_raw = _field(d, "labs")
        if not isinstance(labs_raw, list):
            raise _FormatError("labs має бути масивом")
        labs = [_parse_lab(x, version) for x in labs_raw]
        if len({lab.number for lab in labs}) != len(labs):
            raise _FormatError(f"дублікат номера роботи в дисципліні {name!r}")
        disciplines.append(Discipline(name, labs))
    return Data(
        disciplines=disciplines,
        last_reminder=_date(_field(obj, "last_reminder")),
        format_version=version,
    )


def _lab_to_json(lab: Lab) -> dict:
    return {
        "number": lab.number,
        "title": lab.title,
        "deadline": lab.deadline.isoformat() if lab.deadline else None,
        "link": lab.link,
        "notes": lab.notes,
        "max_score": lab.max_score,
        "score": lab.score,
        "status": lab.status,
        "previous_status": lab.previous_status,
        "history": [r.as_dict() for r in lab.history],
    }


def _to_json(data: Data) -> dict:
    return {
        "format_version": FORMAT_VERSION,
        "last_reminder": data.last_reminder.isoformat() if data.last_reminder else None,
        "disciplines": [
            {"name": d.name, "labs": [_lab_to_json(x) for x in d.labs]} for d in data.disciplines
        ],
    }


class JsonStore:
    """Сховище всіх даних в одному файлі JSON; файл читається й записується цілком."""

    def __init__(self, path: Path):
        """Прив'язати сховище до файлу; файл і каталоги створюються лише під час першого save."""
        self.path = Path(path)

    def _invalid(self, reason: str) -> DomainError:
        return DomainError(
            "data_file_invalid",
            INVALID_MESSAGE,
            internal={"path": str(self.path), "reason": reason},
        )

    def load(self) -> Data:
        """Прочитати файл даних.

        Returns:
            Дані з файлу або порожні дані, якщо файлу немає (файл при цьому не створюється).

        Raises:
            DomainError: data_file_invalid - файл не JSON або не відповідає формату; причина й
                шлях - лише в `internal`, файл не змінюється.
        """
        if not self.path.exists():
            return Data()
        try:
            obj = json.loads(self.path.read_bytes().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise self._invalid(f"не JSON: {e}") from e
        try:
            return _parse(obj)
        except _FormatError as e:
            raise self._invalid(str(e)) from e

    def save(self, data: Data) -> None:
        """Записати всі дані атомарно у форматі 2.

        Запис іде в тимчасовий файл, який потім замінює основний, тож після збою файл містить
        або попередню, або нову версію повністю. Відсутні каталоги створюються.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_to_json(data), f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
