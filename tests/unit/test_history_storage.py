"""ADD-004: файл даних версії 2 з історією станів (REQ-F-026, REQ-NF-012; AC-NF-012)."""

import json
from datetime import date

from labtracker.model import Data, Discipline, Lab, StatusChange
from labtracker.storage import JsonStore
from tests.support import IsolatedTestCase


def lab_json(**over) -> dict:
    base = {
        "number": 1,
        "title": "Класи",
        "deadline": None,
        "link": None,
        "notes": None,
        "max_score": 10,
        "score": None,
        "status": "submitted",
        "previous_status": "in_progress",
    }
    base.update(over)
    return base


def file_bytes(version: int, lab: dict) -> bytes:
    return json.dumps(
        {
            "format_version": version,
            "last_reminder": None,
            "disciplines": [{"name": "ООП", "labs": [lab]}],
        },
        ensure_ascii=False,
    ).encode("utf-8")


def with_history() -> Data:
    return Data(
        disciplines=[
            Discipline(
                "ООП",
                [
                    Lab(
                        1,
                        "Класи",
                        max_score=10,
                        score=8,
                        status="defended",
                        previous_status="submitted",
                        history=[
                            StatusChange(
                                date(2026, 11, 18), "transition", "not_started", "submitted", None
                            ),
                            StatusChange(
                                date(2026, 11, 20), "transition", "submitted", "defended", 8
                            ),
                        ],
                    ),
                ],
            )
        ]
    )


class Version1Compatibility(IsolatedTestCase):
    """REQ-NF-012: файли версії 1 читаються, історія порожня; записується лише версія 2."""

    def test_v1_file_reads_with_empty_history(self):  # AC-NF-012
        self.data_file.write_bytes(file_bytes(1, lab_json()))
        lab = JsonStore(self.data_file).load().disciplines[0].labs[0]
        self.assertEqual(
            (lab.status, lab.previous_status, lab.max_score), ("submitted", "in_progress", 10)
        )
        self.assertEqual(lab.history, [])

    def test_v1_file_is_saved_as_v2(self):
        self.data_file.write_bytes(file_bytes(1, lab_json()))
        store = JsonStore(self.data_file)
        store.save(store.load())
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(raw["format_version"], 2)
        self.assertEqual(raw["disciplines"][0]["labs"][0]["history"], [])


class Version2Format(IsolatedTestCase):
    def test_new_lab_has_empty_history(self):  # REQ-F-026: нова робота має порожню історію
        self.assertEqual(Lab(1, "Т").history, [])

    def test_round_trip_keeps_history(self):  # REQ-F-026: історія зберігається у файлі даних
        JsonStore(self.data_file).save(with_history())
        self.assertEqual(JsonStore(self.data_file).load(), with_history())

    def test_history_record_format(
        self,
    ):  # REQ-F-026: поля at, kind, from, to, score; порядок збережено
        JsonStore(self.data_file).save(with_history())
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(raw["format_version"], 2)
        self.assertEqual(
            raw["disciplines"][0]["labs"][0]["history"],
            [
                {
                    "at": "2026-11-18",
                    "kind": "transition",
                    "from": "not_started",
                    "to": "submitted",
                    "score": None,
                },
                {
                    "at": "2026-11-20",
                    "kind": "transition",
                    "from": "submitted",
                    "to": "defended",
                    "score": 8,
                },
            ],
        )


class CorruptedHistory(IsolatedTestCase):
    """REQ-NF-012: некоректний запис історії — data_file_invalid, файл не змінюється.

    Поки версію 2 не підтримано, ці перевірки проходять і через непідтримувану версію;
    що відмову спричиняє саме запис історії, гарантує контрольний тест
    test_valid_v2_sample_loads.
    """

    RECORD = {
        "at": "2026-11-20",
        "kind": "transition",
        "from": "in_progress",
        "to": "submitted",
        "score": None,
    }

    def _variant(self, change=None, lab_change=None) -> bytes:
        record = dict(self.RECORD)
        if change:
            change(record)
        lab = lab_json(history=[record])
        if lab_change:
            lab_change(lab)
        return file_bytes(2, lab)

    def _assert_invalid(self, content: bytes):
        self.data_file.write_bytes(content)
        self.assertDomainError("data_file_invalid", JsonStore(self.data_file).load)
        self.assertEqual(self.data_file.read_bytes(), content)

    def test_valid_v2_sample_loads(self):  # контроль: базовий приклад версії 2 коректний
        self.data_file.write_bytes(self._variant())
        history = JsonStore(self.data_file).load().disciplines[0].labs[0].history
        self.assertEqual(
            history,
            [StatusChange(date(2026, 11, 20), "transition", "in_progress", "submitted", None)],
        )

    def test_unknown_status(self):  # AC-NF-012: to = finished
        self._assert_invalid(self._variant(lambda r: r.update(to="finished")))
        self._assert_invalid(self._variant(lambda r: r.update({"from": "graded"})))

    def test_unknown_kind(self):
        self._assert_invalid(self._variant(lambda r: r.update(kind="redo")))

    def test_bad_date(self):
        self._assert_invalid(self._variant(lambda r: r.update(at="2026-13-01")))
        self._assert_invalid(self._variant(lambda r: r.update(at=None)))

    def test_bad_score(self):
        for bad in (-1, "8", 1.5, True):
            with self.subTest(score=bad):
                self._assert_invalid(self._variant(lambda r, bad=bad: r.update(score=bad)))

    def test_missing_field(self):
        for key in RECORD_KEYS:
            with self.subTest(field=key):
                self._assert_invalid(self._variant(lambda r, key=key: r.pop(key)))

    def test_missing_history_in_v2(self):
        self._assert_invalid(self._variant(lab_change=lambda lab: lab.pop("history")))

    def test_history_not_list_or_record_not_object(self):
        self._assert_invalid(self._variant(lab_change=lambda lab: lab.update(history={"x": 1})))
        self._assert_invalid(self._variant(lab_change=lambda lab: lab.update(history=["x"])))

    def test_unknown_format_version(self):
        self._assert_invalid(file_bytes(3, lab_json(history=[])))


RECORD_KEYS = ("at", "kind", "from", "to", "score")
