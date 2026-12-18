"""Сценарії використання (REQ-F-001…F-015, F-021…F-024): спільне ядро для API і CLI (ADD-001).

Методи повертають подання для API (ADD-001 §4): дати ISO, коди станів, null для відсутніх значень.
Порушення правил — DomainError з кодом єдиної моделі помилок. Кожна зміна даних записується в журнал (ADD-002);
у журнал потрапляють лише ідентифікатори, без тексту нотаток і посилань.
"""

from collections.abc import Callable
from datetime import date, timedelta

from . import config, journal, lifecycle
from .errors import DomainError
from .model import Data, Discipline, Lab, StatusChange, clean_name, clean_title, same_name
from .ordering import ukr_key
from .storage import JsonStore

LAB_FIELDS = ("number", "title", "deadline", "link", "notes", "max_score")
UPCOMING_DAYS = 7  # REQ-F-014: вікно «сьогодні … сьогодні + 7» включно
UPCOMING_STATES = {"not_started", "in_progress", "submitted"}


def _is_int(value, minimum: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def _check_int(value, name: str, minimum: int, nullable: bool = False):
    if value is None and nullable:
        return None
    if not _is_int(value, minimum):
        raise DomainError(
            "invalid_value",
            f"Поле {name} має бути цілим числом ≥ {minimum}, отримано «{value}».",
            {"field": name, "expected": f"integer >= {minimum}"},
        )
    return value


def _check_text(value, name: str):
    if value is not None and not isinstance(value, str):
        raise DomainError(
            "invalid_value",
            f"Поле {name} має бути рядком або null.",
            {"field": name, "expected": "string"},
        )
    return value


def _check_date(value):
    if value is None:
        return None
    try:
        return config.parse_date(value)
    except ValueError:
        raise DomainError(
            "invalid_value",
            f"Поле deadline має бути датою у форматі РРРР-ММ-ДД, отримано «{value}».",
            {"field": "deadline", "expected": "YYYY-MM-DD"},
        ) from None


def _lab_payload(payload, required: bool) -> dict:
    """Перевірка тіла запиту для роботи (схеми LabCreate / LabUpdate)."""
    if not isinstance(payload, dict):
        raise DomainError(
            "invalid_value", "Тіло запиту має бути JSON-об'єктом.", {"expected": "object"}
        )
    unknown = [k for k in payload if k not in LAB_FIELDS]
    if unknown:
        raise DomainError(
            "invalid_value",
            f"Поле «{unknown[0]}» не підтримується (стан змінюється лише через transitions).",
            {"field": unknown[0]},
        )
    if required:
        for key in ("number", "title"):
            if key not in payload:
                raise DomainError("missing_field", f"Вкажіть поле {key}.", {"field": key})
    elif not payload:
        raise DomainError("missing_field", "Вкажіть хоча б одне поле для зміни.", {"field": None})
    out = {}
    if "number" in payload:
        out["number"] = _check_int(payload["number"], "number", 1)
    if "title" in payload:
        out["title"] = clean_title(payload["title"])
    if "deadline" in payload:
        out["deadline"] = _check_date(payload["deadline"])
    for key in ("link", "notes"):
        if key in payload:
            out[key] = _check_text(payload[key], key)
    if "max_score" in payload:
        out["max_score"] = _check_int(payload["max_score"], "max_score", 1, nullable=True)
    return out


def _lab_order(item: tuple[Discipline, Lab]):
    d, lab = item
    return (lab.deadline is None, lab.deadline or date.max, ukr_key(d.name), lab.number)


class Service:
    def __init__(self, store: JsonStore, today: Callable[[], date] = config.today):
        self.store = store
        self.today = today

    # --- службові ---
    def _load(self) -> Data:
        try:
            return self.store.load()
        except DomainError as e:
            if e.code == "data_file_invalid":
                journal.log_event("storage.invalid", level="ERROR", **e.internal)
            raise

    def _save(self, data: Data) -> None:
        self.store.save(data)

    @staticmethod
    def _discipline(data: Data, name) -> Discipline:
        if isinstance(name, str):
            found = next((d for d in data.disciplines if same_name(d.name, name)), None)
            if found:
                return found
            name = name.strip()
        raise DomainError("not_found", f"Дисципліну «{name}» не знайдено.", {"discipline": name})

    @staticmethod
    def _lab(d: Discipline, number: int) -> Lab:
        for lab in d.labs:
            if lab.number == number:
                return lab
        raise DomainError(
            "not_found",
            f"Роботу №{number} у дисципліні «{d.name}» не знайдено.",
            {"discipline": d.name, "number": number},
        )

    def _locate(self, data: Data, discipline: str, number: int) -> tuple[Discipline, Lab]:
        d = self._discipline(data, discipline)
        return d, self._lab(d, number)

    @staticmethod
    def _ensure_name_free(data: Data, name: str, owner: Discipline | None = None) -> None:
        """REQ-F-001/F-002: назви дисциплін унікальні без урахування регістру (власна назва — не конфлікт)."""
        for other in data.disciplines:
            if other is not owner and same_name(other.name, name):
                raise DomainError(
                    "already_exists",
                    f"Дисципліна «{other.name}» вже існує.",
                    {"field": "name", "value": name},
                )

    @staticmethod
    def _ensure_number_free(d: Discipline, number: int, owner: Lab | None = None) -> None:
        """REQ-F-004/F-005: номер роботи унікальний у межах дисципліни."""
        if any(lab is not owner and lab.number == number for lab in d.labs):
            raise DomainError(
                "already_exists",
                f"Робота №{number} у дисципліні «{d.name}» вже існує.",
                {"field": "number", "value": number},
            )

    def _view(self, d: Discipline, lab: Lab, today: date) -> dict:
        return {
            "discipline": d.name,
            "number": lab.number,
            "title": lab.title,
            "deadline": lab.deadline.isoformat() if lab.deadline else None,
            "link": lab.link,
            "notes": lab.notes,
            "max_score": lab.max_score,
            "score": lab.score,
            "status": lab.status,
            "previous_status": lab.previous_status,
            "overdue": lifecycle.is_overdue(lab.status, lab.deadline, today),
        }

    @staticmethod
    def _sorted(data: Data) -> list[Discipline]:
        return sorted(data.disciplines, key=lambda d: ukr_key(d.name))

    # --- дисципліни ---
    def list_disciplines(self) -> list[dict]:
        return [{"name": d.name, "lab_count": len(d.labs)} for d in self._sorted(self._load())]

    def create_discipline(self, name) -> dict:
        name = clean_name(name)
        data = self._load()
        self._ensure_name_free(data, name)
        data.disciplines.append(Discipline(name))
        self._save(data)
        journal.log_event("discipline.created", discipline=name)
        return {"name": name, "lab_count": 0}

    def rename_discipline(self, name: str, new_name) -> dict:
        new_name = clean_name(new_name)
        data = self._load()
        d = self._discipline(data, name)
        self._ensure_name_free(data, new_name, owner=d)
        old, d.name = d.name, new_name
        self._save(data)
        journal.log_event("discipline.renamed", **{"from": old, "to": new_name})
        return {"name": d.name, "lab_count": len(d.labs)}

    def delete_discipline(self, name: str, confirm: bool = False) -> None:
        data = self._load()
        d = self._discipline(data, name)
        if d.labs and not confirm:
            raise DomainError(
                "confirmation_required",
                f"Дисципліна «{d.name}» містить робіт: {len(d.labs)}. "
                "Щоб видалити її разом із роботами, повторіть запит з confirm=true.",
                {"lab_count": len(d.labs)},
            )
        data.disciplines.remove(d)
        self._save(data)
        journal.log_event("discipline.deleted", discipline=d.name, lab_count=len(d.labs))

    # --- роботи ---
    def list_labs(self, discipline: str | None = None) -> list[dict]:
        data, today = self._load(), self.today()
        disciplines = (
            [self._discipline(data, discipline)] if discipline is not None else self._sorted(data)
        )
        return [
            self._view(d, lab, today)
            for d in disciplines
            for lab in sorted(d.labs, key=lambda x: x.number)
        ]

    def create_lab(self, discipline: str, payload: dict) -> dict:
        fields = _lab_payload(payload, required=True)
        data = self._load()
        d = self._discipline(data, discipline)
        self._ensure_number_free(d, fields["number"])
        lab = Lab(**fields)
        d.labs.append(lab)
        self._save(data)
        journal.log_event("lab.created", discipline=d.name, number=lab.number)
        return self._view(d, lab, self.today())

    def get_lab(self, discipline: str, number: int) -> dict:
        d, lab = self._locate(self._load(), discipline, number)
        return self._view(d, lab, self.today())

    def update_lab(self, discipline: str, number: int, payload: dict) -> dict:
        fields = _lab_payload(payload, required=False)
        data = self._load()
        d, lab = self._locate(data, discipline, number)
        if "number" in fields:
            self._ensure_number_free(d, fields["number"], owner=lab)
        if "max_score" in fields and lab.score is not None:  # REQ-F-005: не менше за отримані бали
            new_max = fields["max_score"]
            if new_max is None or new_max < lab.score:
                shown = "порожній" if new_max is None else str(new_max)
                raise DomainError(
                    "max_score_below_score",
                    f"Максимальний бал {shown} менший за отримані бали {lab.score}.",
                    {"field": "max_score", "score": lab.score},
                )
        for key, value in fields.items():
            setattr(lab, key, value)
        self._save(data)
        journal.log_event(
            "lab.updated", discipline=d.name, number=lab.number, fields=sorted(fields)
        )
        return self._view(d, lab, self.today())

    def delete_lab(self, discipline: str, number: int) -> None:
        data = self._load()
        d, lab = self._locate(data, discipline, number)
        d.labs.remove(lab)
        self._save(data)
        journal.log_event("lab.deleted", discipline=d.name, number=number)

    # --- життєвий цикл ---
    def change_status(self, discipline: str, number: int, status, score=None) -> dict:
        if status is None:
            raise DomainError(
                "missing_field", "Вкажіть новий стан (поле status).", {"field": "status"}
            )
        return self._apply(
            discipline,
            number,
            "transition",
            lambda lab: lifecycle.apply_transition(lab.status, lab.max_score, status, score),
        )

    def undo(self, discipline: str, number: int) -> dict:
        return self._apply(
            discipline,
            number,
            "undo",
            lambda lab: lifecycle.apply_undo(lab.status, lab.previous_status, lab.score),
        )

    _EVENTS = {"transition": "lab.status_changed", "undo": "lab.undone"}

    def _apply(self, discipline: str, number: int, kind: str, step) -> dict:
        """Спільний хід зміни стану: правило з lifecycle -> (status, previous_status, score), запис історії
        (ADD-004, REQ-F-026), збереження, журнал. Відхилений крок (DomainError) нічого не змінює.
        """
        data, today = self._load(), self.today()
        d, lab = self._locate(data, discipline, number)
        old = lab.status
        lab.status, lab.previous_status, lab.score = step(lab)
        lab.history.append(StatusChange(today, kind, old, lab.status, lab.score))
        self._save(data)
        journal.log_event(
            self._EVENTS[kind],
            discipline=d.name,
            number=lab.number,
            **{"from": old, "to": lab.status},
        )
        return self._view(d, lab, today)

    def lab_history(self, discipline: str, number: int) -> list[dict]:
        """ADD-004, REQ-F-027: історія станів роботи в порядку додавання."""
        _, lab = self._locate(self._load(), discipline, number)
        return [r.as_dict() for r in lab.history]

    # --- огляд ---
    def overview(self) -> dict:
        data, today = self._load(), self.today()
        end = today + timedelta(days=UPCOMING_DAYS)
        pairs = [(d, lab) for d in data.disciplines for lab in d.labs]

        def pick(cond):
            return [
                self._view(d, lab, today) for d, lab in sorted(filter(cond, pairs), key=_lab_order)
            ]

        return {
            "today": today.isoformat(),
            "overdue": pick(lambda p: lifecycle.is_overdue(p[1].status, p[1].deadline, today)),
            "returned": pick(lambda p: p[1].status == "returned"),
            "upcoming": pick(
                lambda p: p[1].status in UPCOMING_STATES
                and p[1].deadline is not None
                and today <= p[1].deadline <= end
            ),
        }

    @staticmethod
    def _summary(d: Discipline) -> dict:
        defended = [lab for lab in d.labs if lab.status == "defended"]
        return {
            "discipline": d.name,
            "defended": len(defended),
            "total": len(d.labs),
            "score_sum": sum(lab.score for lab in defended),
            "max_score_sum": sum(lab.max_score for lab in defended),
        }

    def summary(self, discipline: str | None = None):
        data = self._load()
        if discipline is not None:
            return self._summary(self._discipline(data, discipline))
        return [self._summary(d) for d in self._sorted(data)]
