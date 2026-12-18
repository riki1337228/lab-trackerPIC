"""Журнал дій і звіт по ньому: ADD-002, REQ-NF-010, REQ-NF-011 (рівень компонентів)."""

import io
import json
from contextlib import redirect_stdout
from datetime import datetime

from labtracker import journal, logreport
from tests.support import IsolatedTestCase


class JournalFormat(IsolatedTestCase):
    def _lines(self):
        return [
            json.loads(line)
            for line in self.log_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_default_location_from_env(self):  # REQ-NF-010: LABTRACKER_LOG
        self.assertEqual(journal.configure(), self.log_file)

    def test_creates_missing_directories(self):
        path = self.tmp / "a" / "b" / "j.log"
        journal.configure(path)
        journal.log_event("test.event")
        self.assertTrue(path.exists())

    def test_event_is_one_json_line_with_required_fields(self):  # AC-NF-010
        journal.configure()
        journal.log_event(
            "lab.status_changed",
            discipline="ООП",
            number=1,
            **{"from": "submitted", "to": "defended"},
        )
        journal.log_event("request.rejected", level="WARNING", code="not_found")
        rows = self._lines()
        self.assertEqual(len(rows), 2)
        first = rows[0]
        self.assertEqual(first["event"], "lab.status_changed")
        self.assertEqual(first["level"], "INFO")
        self.assertEqual(
            (first["from"], first["to"], first["discipline"], first["number"]),
            ("submitted", "defended", "ООП", 1),
        )
        datetime.fromisoformat(first["ts"])
        self.assertEqual(rows[1]["level"], "WARNING")
        self.assertIn("ООП", self.log_file.read_text(encoding="utf-8"))  # UTF-8, не \uXXXX

    def test_reconfigure_does_not_duplicate_lines(self):
        journal.configure()
        journal.configure()
        journal.log_event("x")
        self.assertEqual(len(self._lines()), 1)


SAMPLE = [
    {
        "ts": "2026-11-20T10:00:00",
        "level": "INFO",
        "event": "discipline.created",
        "discipline": "ООП",
    },
    {
        "ts": "2026-11-20T10:00:00",
        "level": "INFO",
        "event": "http.request",
        "method": "POST",
        "path": "/disciplines",
        "status": 201,
        "ms": 3,
    },
    {
        "ts": "2026-11-20T10:00:01",
        "level": "WARNING",
        "event": "request.rejected",
        "code": "transition_not_allowed",
    },
    {
        "ts": "2026-11-20T10:00:01",
        "level": "INFO",
        "event": "http.request",
        "method": "POST",
        "path": "/x",
        "status": 409,
        "ms": 2,
    },
    {
        "ts": "2026-11-20T10:00:02",
        "level": "WARNING",
        "event": "request.rejected",
        "code": "not_found",
    },
    {
        "ts": "2026-11-20T10:00:02",
        "level": "INFO",
        "event": "http.request",
        "method": "GET",
        "path": "/y",
        "status": 404,
        "ms": 1,
    },
]


class LogReport(IsolatedTestCase):
    def _write(self, extra=""):
        self.log_file.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in SAMPLE) + "\n" + extra,
            encoding="utf-8",
        )

    def test_summary_counts(self):  # AC-NF-011
        self._write()
        s = logreport.summarize(self.log_file)
        self.assertEqual(s["total"], 6)
        self.assertEqual(s["events"]["http.request"], 3)
        self.assertEqual(s["events"]["request.rejected"], 2)
        self.assertEqual(s["levels"], {"INFO": 4, "WARNING": 2})
        self.assertEqual(s["http_status"], {201: 1, 409: 1, 404: 1})
        self.assertEqual(s["rejected_codes"], {"transition_not_allowed": 1, "not_found": 1})
        self.assertEqual(s["errors"], [])
        self.assertEqual(s["corrupted"], 0)

    def test_corrupted_line_is_counted_not_fatal(self):  # AC-NF-011
        self._write("{зламаний рядок\n")
        s = logreport.summarize(self.log_file)
        self.assertEqual((s["total"], s["corrupted"]), (6, 1))

    def test_errors_listed(self):
        self._write(json.dumps({"ts": "t", "level": "ERROR", "event": "storage.invalid"}) + "\n")
        self.assertEqual(
            [e["event"] for e in logreport.summarize(self.log_file)["errors"]], ["storage.invalid"]
        )

    def test_cli_output(self):  # AC-NF-011: python -m labtracker.logreport <файл>
        self._write("{зламаний рядок\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = logreport.main([str(self.log_file)])
        text = out.getvalue()
        self.assertEqual(code, 0)
        for expected in (
            "discipline.created",
            "201",
            "409",
            "404",
            "Подій рівня ERROR немає",
            "Пошкоджених рядків: 1",
        ):
            self.assertIn(expected, text)
