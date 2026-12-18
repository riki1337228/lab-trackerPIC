"""Пошкоджений файл, локальність, журнал дій.

REQ-F-019, REQ-NF-005, NF-009, NF-010, NF-011; BDD SC-22.
"""

import io
import json
from contextlib import redirect_stdout

from labtracker import logreport
from tests.api.support_api import ApiTestCase, q

OOP = "/disciplines/" + q("ООП")


class CorruptedDataFile(ApiTestCase):
    def test_every_operation_reports_500_without_path(self):  # SC-22, AC-F-019, ADD-001 §4
        for content in (
            b"{not json",
            b"",
            json.dumps({"format_version": 3, "last_reminder": None, "disciplines": []}).encode(),
        ):  # ADD-004: 2 підтримується
            with self.subTest(content=content[:20]):
                self.data_file.write_bytes(content)
                for method, path, body in (
                    ("GET", "/disciplines", None),
                    ("POST", "/disciplines", {"name": "Фізика"}),
                    ("GET", "/overview", None),
                    ("GET", "/labs", None),
                ):
                    err = self.error(method, path, body, status=500, code="data_file_invalid")
                    text = json.dumps(err, ensure_ascii=False)
                    self.assertNotIn(str(self.tmp), text)
                    self.assertNotIn("data.json", text)
                self.assertEqual(self.data_file.read_bytes(), content, "файл не змінюється")


class LocalOnly(ApiTestCase):
    def test_bound_to_loopback(self):  # AC-NF-009
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_unknown_route_is_error_json(self):
        status, _, body = self.call("GET", "/nope")
        self.assertEqual(status, 404)
        self.assertEqual(body["code"], "not_found")


class ActionJournal(ApiTestCase):
    def _rows(self):
        return [
            json.loads(line)
            for line in self.log_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def _scenario(self):  # послідовність з AC-NF-010
        self.ok("POST", "/disciplines", {"name": "ООП"}, expect=201)
        self.ok(
            "POST",
            OOP + "/labs",
            {
                "number": 1,
                "title": "Класи",
                "notes": "секретна нотатка",
                "link": "https://moodle/x",
                "max_score": 10,
            },
            expect=201,
        )
        self.ok("POST", OOP + "/labs/1/transitions", {"status": "submitted"})
        self.error(
            "POST",
            OOP + "/labs/1/transitions",
            {"status": "in_progress"},
            status=409,
            code="transition_not_allowed",
        )
        self.error("GET", "/disciplines/" + q("Фізика") + "/summary", status=404, code="not_found")

    def test_events_logged(self):  # AC-NF-010
        self._scenario()
        rows = self._rows()
        for r in rows:
            self.assertTrue({"ts", "level", "event"} <= set(r), r)
        events = [r["event"] for r in rows]
        for e in ("discipline.created", "lab.created", "lab.status_changed"):
            self.assertIn(e, events)
        changed = next(r for r in rows if r["event"] == "lab.status_changed")
        self.assertEqual(
            (changed["from"], changed["to"], changed["discipline"], changed["number"]),
            ("not_started", "submitted", "ООП", 1),
        )
        self.assertEqual(
            sorted(r["code"] for r in rows if r["event"] == "request.rejected"),
            ["not_found", "transition_not_allowed"],
        )
        self.assertEqual(
            [r["status"] for r in rows if r["event"] == "http.request"], [201, 201, 200, 409, 404]
        )
        text = self.log_file.read_text(encoding="utf-8")
        self.assertNotIn("секретна нотатка", text)
        self.assertNotIn("moodle/x", text)

    def test_data_file_error_logged_with_path_for_operator(self):  # REQ-NF-010: помилка файлу даних
        self.data_file.write_bytes(b"{not json")
        self.error("GET", "/disciplines", status=500, code="data_file_invalid")
        err = [r for r in self._rows() if r["level"] == "ERROR"]
        self.assertEqual(err[0]["event"], "storage.invalid")
        self.assertEqual(
            err[0]["path"], str(self.data_file)
        )  # шлях — лише в журналі, не у відповіді

    def test_report_on_real_journal(self):  # AC-NF-011
        self._scenario()
        s = logreport.summarize(self.log_file)
        self.assertEqual(s["http_status"], {201: 2, 200: 1, 409: 1, 404: 1})
        self.assertEqual(s["errors"], [])
        out = io.StringIO()
        with redirect_stdout(out):
            logreport.main([str(self.log_file)])
        self.assertIn("Подій рівня ERROR немає", out.getvalue())
