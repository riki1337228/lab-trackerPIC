"""Сценарії використання Lab Tracker - спільне ядро для API і CLI (ADD-001).

Покриває REQ-F-001…F-015, F-021…F-024 і F-026…F-027 (ADD-004). Методи повертають подання
для API (ADD-001 §4): дати ISO, коди станів, null для відсутніх значень. Порушення правил -
DomainError з кодом єдиної моделі помилок. Кожна зміна даних записується в журнал (ADD-002);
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
    """Операції над дисциплінами й роботами поверх файлу даних.

    Кожен метод читає файл заново і, якщо змінює дані, зберігає його повністю до повернення
    результату; відхилена дія (DomainError) файл не змінює. Об'єкт не зберігає стану між
    викликами, тому послідовність запитів забезпечує той, хто викликає (сервер API - блокуванням).

    Подання роботи (далі «подання роботи») - словник з полями discipline, number, title,
    deadline, link, notes, max_score, score, status, previous_status, overdue (схема Lab
    контракту).
    """

    def __init__(self, store: JsonStore, today: Callable[[], date] = config.today):
        """Створити сервіс.

        Args:
            store: сховище файлу даних.
            today: джерело «сьогоднішньої» дати; підміняється в тестах і через LABTRACKER_TODAY.
        """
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
        """Назви дисциплін унікальні без урахування регістру (REQ-F-001, F-021, F-022).

        Власна назва дисципліни `owner` конфліктом не вважається (перейменування зі зміною
        регістру).
        """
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
        """Список дисциплін за українським алфавітом (REQ-F-002, F-023).

        Returns:
            Словники {name, lab_count}.
        """
        return [{"name": d.name, "lab_count": len(d.labs)} for d in self._sorted(self._load())]

    def create_discipline(self, name) -> dict:
        """Створити дисципліну без робіт (REQ-F-001).

        Args:
            name: назва; крайні пробіли обрізаються, довжина 1…100 символів.

        Returns:
            {name, lab_count: 0}.

        Raises:
            DomainError: invalid_value / missing_field - некоректна назва; already_exists -
                назва вже зайнята (без урахування регістру).
        """
        name = clean_name(name)
        data = self._load()
        self._ensure_name_free(data, name)
        data.disciplines.append(Discipline(name))
        self._save(data)
        journal.log_event("discipline.created", discipline=name)
        return {"name": name, "lab_count": 0}

    def rename_discipline(self, name: str, new_name) -> dict:
        """Перейменувати дисципліну; роботи й історія станів зберігаються (REQ-F-021).

        Args:
            name: поточна назва (без урахування регістру).
            new_name: нова назва за тими самими правилами, що й при створенні.

        Returns:
            {name, lab_count} з новою назвою.

        Raises:
            DomainError: not_found - дисципліни немає; already_exists - нова назва зайнята іншою
                дисципліною; invalid_value / missing_field - некоректна нова назва.
        """
        new_name = clean_name(new_name)
        data = self._load()
        d = self._discipline(data, name)
        self._ensure_name_free(data, new_name, owner=d)
        old, d.name = d.name, new_name
        self._save(data)
        journal.log_event("discipline.renamed", **{"from": old, "to": new_name})
        return {"name": d.name, "lab_count": len(d.labs)}

    def delete_discipline(self, name: str, confirm: bool = False) -> None:
        """Видалити дисципліну разом із її роботами (REQ-F-003).

        Args:
            name: назва дисципліни (без урахування регістру).
            confirm: підтвердження; обов'язкове, якщо в дисципліні є роботи.

        Raises:
            DomainError: not_found - дисципліни немає; confirmation_required - є роботи, а
                confirm не передано (details.lab_count - їх кількість).
        """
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
        """Список робіт: дисципліни за алфавітом, роботи за номером (REQ-F-007, F-023).

        Args:
            discipline: якщо задано - лише роботи цієї дисципліни.

        Returns:
            Подання робіт; поле overdue обчислюється на поточну дату.

        Raises:
            DomainError: not_found - указаної дисципліни немає.
        """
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
        """Додати роботу до дисципліни в стані not_started (REQ-F-004).

        Args:
            discipline: назва дисципліни.
            payload: поля схеми LabCreate; обов'язкові number (≥ 1) і title (1…200 символів),
                необов'язкові deadline (РРРР-ММ-ДД або null), link, notes, max_score (≥ 1 або
                null). Поля status і score не приймаються - стан змінюється лише переходами.

        Returns:
            Подання створеної роботи.

        Raises:
            DomainError: invalid_value / missing_field - некоректне тіло; not_found - дисципліни
                немає; already_exists - номер уже зайнятий у цій дисципліні.
        """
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
        """Подання однієї роботи (REQ-F-008).

        Raises:
            DomainError: not_found - немає дисципліни або роботи з таким номером.
        """
        d, lab = self._locate(self._load(), discipline, number)
        return self._view(d, lab, self.today())

    def update_lab(self, discipline: str, number: int, payload: dict) -> dict:
        """Змінити атрибути роботи; стан, бали та історія не змінюються (REQ-F-005).

        Args:
            discipline: назва дисципліни.
            number: номер роботи.
            payload: непорожня підмножина полів LabCreate (схема LabUpdate). Значення null
                очищує необов'язкове поле.

        Returns:
            Подання зміненої роботи.

        Raises:
            DomainError: invalid_value / missing_field - некоректне або порожнє тіло; not_found;
                already_exists - новий номер зайнятий; max_score_below_score - у захищеної роботи
                новий максимальний бал менший за отримані бали або порожній.
        """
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
        """Видалити роботу разом з її історією станів (REQ-F-006).

        Raises:
            DomainError: not_found - немає дисципліни або роботи.
        """
        data = self._load()
        d, lab = self._locate(data, discipline, number)
        d.labs.remove(lab)
        self._save(data)
        journal.log_event("lab.deleted", discipline=d.name, number=number)

    # --- життєвий цикл ---
    def change_status(self, discipline: str, number: int, status, score=None) -> dict:
        """Перевести роботу в новий стан за діаграмою SRS §4 (REQ-F-009…F-011).

        Успішний перехід запам'ятовує попередній стан для скасування і додає запис історії.

        Args:
            discipline: назва дисципліни.
            number: номер роботи.
            status: код цільового стану.
            score: отримані бали; обов'язкові лише для переходу в defended (0…max_score).

        Returns:
            Подання роботи після переходу.

        Raises:
            DomainError: missing_field / invalid_value - некоректний запит; not_found;
                transition_not_allowed - перехід не дозволено (details.allowed - дозволені стани);
                max_score_required - для defended не задано max_score; score_out_of_range -
                бали більші за максимальний бал.
        """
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
        """Скасувати останній перехід: повернути попередній стан і очистити бали (REQ-F-012).

        Скасування доступне один раз після кожного переходу і теж записується в історію.

        Returns:
            Подання роботи після скасування (previous_status = null).

        Raises:
            DomainError: not_found; undo_unavailable - немає переходу, який можна скасувати.
        """
        return self._apply(
            discipline,
            number,
            "undo",
            lambda lab: lifecycle.apply_undo(lab.status, lab.previous_status, lab.score),
        )

    _EVENTS = {"transition": "lab.status_changed", "undo": "lab.undone"}

    def _apply(self, discipline: str, number: int, kind: str, step) -> dict:
        """Спільний хід зміни стану для переходу й скасування.

        Правило з lifecycle дає (status, previous_status, score); далі - запис історії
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
        """Історія станів роботи в порядку додавання (ADD-004, REQ-F-027).

        Returns:
            Записи {at, kind, from, to, score}; kind - transition або undo.

        Raises:
            DomainError: not_found - немає дисципліни або роботи.
        """
        _, lab = self._locate(self._load(), discipline, number)
        return [r.as_dict() for r in lab.history]

    # --- огляд ---
    def overview(self) -> dict:
        """Огляд на сьогодні: прострочені, повернуті й найближчі роботи (REQ-F-013, F-014).

        Кожен список упорядковано за дедлайном (без дедлайну - в кінці), далі за назвою
        дисципліни й номером. Найближчі - стани not_started, in_progress, submitted із
        дедлайном від сьогодні до сьогодні + 7 днів включно.

        Returns:
            {today, overdue, returned, upcoming}; списки містять подання робіт.
        """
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
        """Підсумок балів за захищеними роботами (REQ-F-015).

        Args:
            discipline: якщо задано - підсумок однієї дисципліни, інакше - усіх за алфавітом.

        Returns:
            Словник {discipline, defended, total, score_sum, max_score_sum} або список таких.

        Raises:
            DomainError: not_found - указаної дисципліни немає.
        """
        data = self._load()
        if discipline is not None:
            return self._summary(self._discipline(data, discipline))
        return [self._summary(d) for d in self._sorted(data)]
