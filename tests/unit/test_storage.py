"""Файл даних: SRS §6.2, REQ-F-017, F-018, F-019, REQ-NF-002; BDD SC-22."""

import json
from datetime import date
from unittest import mock

from labtracker.model import Data, Discipline, Lab
from labtracker.storage import JsonStore
from tests.support import IsolatedTestCase

LAB_KEYS = {
    "number",
    "title",
    "deadline",
    "link",
    "notes",
    "max_score",
    "score",
    "status",
    "previous_status",
    "history",
}  # ADD-004, REQ-NF-012: поле history у форматі версії 2


def sample() -> Data:
    return Data(
        disciplines=[
            Discipline(
                "ООП",
                [
                    Lab(
                        1,
                        "Класи та об'єкти",
                        date(2026, 11, 25),
                        "https://moodle/1",
                        "нотатка",
                        10,
                        8,
                        "defended",
                        "submitted",
                    ),
                    Lab(2, "Наслідування", None, None, None, None, None, "not_started", None),
                ],
            )
        ]
    )


class FirstRunAndRoundTrip(IsolatedTestCase):
    def test_missing_file_gives_empty_data_without_creating_it(self):  # AC-F-018
        data = JsonStore(self.data_file).load()
        self.assertEqual(data.disciplines, [])
        self.assertFalse(self.data_file.exists())

    def test_save_creates_missing_directories(self):  # AC-F-018
        path = self.tmp / "nested" / "dir" / "data.json"
        JsonStore(path).save(Data())
        self.assertTrue(path.exists())

    def test_round_trip_keeps_everything(self):  # AC-F-017
        store = JsonStore(self.data_file)
        store.save(sample())
        self.assertEqual(JsonStore(self.data_file).load(), sample())

    def test_file_format(self):  # SRS §6.2
        JsonStore(self.data_file).save(sample())
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(raw["format_version"], 2)  # ADD-004, REQ-NF-012
        self.assertIn("last_reminder", raw)
        self.assertIsNone(raw["last_reminder"])
        self.assertEqual(raw["disciplines"][0]["name"], "ООП")
        lab = raw["disciplines"][0]["labs"][0]
        self.assertEqual(set(lab), LAB_KEYS)
        self.assertEqual(lab["deadline"], "2026-11-25")
        self.assertIsNone(raw["disciplines"][0]["labs"][1]["deadline"])
        self.assertIn("ООП", self.data_file.read_text(encoding="utf-8"))  # UTF-8, не \uXXXX


class CorruptedFile(IsolatedTestCase):
    """SC-22, AC-F-019: код data_file_invalid, файл побайтово не змінюється."""

    def _valid(self):
        return {
            "format_version": 1,
            "last_reminder": None,
            "disciplines": [
                {
                    "name": "ООП",
                    "labs": [
                        {
                            "number": 1,
                            "title": "Т",
                            "deadline": None,
                            "link": None,
                            "notes": None,
                            "max_score": 10,
                            "score": None,
                            "status": "in_progress",
                            "previous_status": None,
                        }
                    ],
                }
            ],
        }

    def _assert_invalid(self, content: bytes):
        self.data_file.write_bytes(content)
        err = self.assertDomainError("data_file_invalid", JsonStore(self.data_file).load)
        self.assertEqual(self.data_file.read_bytes(), content)
        self.assertNotIn(str(self.tmp), err.message)  # шлях лише у службових полях
        self.assertEqual(err.internal.get("path"), str(self.data_file))

    def _variant(self, change):
        d = self._valid()
        change(d)
        return json.dumps(d, ensure_ascii=False).encode("utf-8")

    def test_valid_sample_loads(self):  # контроль: базовий приклад коректний
        self.data_file.write_bytes(self._variant(lambda d: None))
        self.assertEqual(
            JsonStore(self.data_file).load().disciplines[0].labs[0].status, "in_progress"
        )

    def test_not_json(self):
        self._assert_invalid(b"{not json")

    def test_empty_file(self):
        self._assert_invalid(b"")

    def test_unknown_format_version(self):
        self._assert_invalid(
            self._variant(lambda d: d.update(format_version=3))
        )  # ADD-004: версія 2 стала підтримуваною

    def test_unknown_status(self):  # стан «graded» з ЛР № 1
        self._assert_invalid(
            self._variant(lambda d: d["disciplines"][0]["labs"][0].update(status="graded"))
        )

    def test_missing_field(self):
        self._assert_invalid(self._variant(lambda d: d["disciplines"][0]["labs"][0].pop("title")))

    def test_wrong_type(self):
        self._assert_invalid(
            self._variant(lambda d: d["disciplines"][0]["labs"][0].update(number="1"))
        )

    def test_bad_date(self):
        self._assert_invalid(
            self._variant(lambda d: d["disciplines"][0]["labs"][0].update(deadline="2026-13-01"))
        )

    def test_duplicate_discipline_ignoring_case(self):
        self._assert_invalid(
            self._variant(lambda d: d["disciplines"].append({"name": "ооп", "labs": []}))
        )

    def test_duplicate_lab_number(self):
        self._assert_invalid(
            self._variant(
                lambda d: d["disciplines"][0]["labs"].append(dict(d["disciplines"][0]["labs"][0]))
            )
        )

    def test_score_outside_defended_or_range(self):
        self._assert_invalid(
            self._variant(lambda d: d["disciplines"][0]["labs"][0].update(score=5))
        )
        self._assert_invalid(
            self._variant(
                lambda d: d["disciplines"][0]["labs"][0].update(status="defended", score=11)
            )
        )

    def test_root_not_object(self):
        self._assert_invalid(b"[]")


class AtomicWrite(IsolatedTestCase):
    def test_crash_during_save_keeps_previous_version(self):  # AC-NF-002
        store = JsonStore(self.data_file)
        store.save(sample())
        before = self.data_file.read_bytes()
        with mock.patch("os.replace", side_effect=OSError("збій під час запису")):
            with self.assertRaises(OSError):
                store.save(Data())
        self.assertEqual(self.data_file.read_bytes(), before)
        self.assertEqual(JsonStore(self.data_file).load(), sample())
        leftovers = [p.name for p in self.tmp.iterdir() if p.name != "data.json"]
        self.assertEqual(leftovers, [], "тимчасові файли мають бути прибрані")
