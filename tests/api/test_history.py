"""Історія станів через API (ADD-004).

REQ-F-026, REQ-F-027, REQ-NF-012; AC-F-026, AC-F-027, AC-NF-012. «Сьогодні» = 2026-11-20.
"""

import json
import threading

from tests.api.support_api import ApiTestCase, q

OOP = "/disciplines/" + q("ООП")
TODAY = "2026-11-20"


def rec(kind: str, frm: str, to: str, score=None) -> dict:
    return {"at": TODAY, "kind": kind, "from": frm, "to": to, "score": score}


class LabHistory(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ok("POST", "/disciplines", {"name": "ООП"}, expect=201)
        self.ok(
            "POST",
            OOP + "/labs",
            {
                "number": 1,
                "title": "Класи",
                "max_score": 10,
                "notes": "секретна нотатка",
                "link": "https://moodle/x",
            },
            expect=201,
        )

    def _restart(self):
        """Новий процес сервера над тим самим файлом даних (AC-F-026: «після перезапуску»)."""
        from labtracker.api.server import make_server
        from labtracker.service import Service
        from labtracker.storage import JsonStore

        self.server.shutdown()
        self.server.server_close()
        self.server = make_server(Service(JsonStore(self.data_file)), 0)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        )
        self.thread.start()

    def test_new_lab_has_empty_history(self):  # AC-F-027
        self.assertEqual(self.ok("GET", OOP + "/labs/1/history"), [])

    def test_ac_f026_sequence(self):  # AC-F-026
        t = OOP + "/labs/1/transitions"
        self.ok("POST", t, {"status": "in_progress"})
        self.ok("POST", t, {"status": "submitted"})
        self.error("POST", t, {"status": "not_started"}, status=409, code="transition_not_allowed")
        self.ok("POST", t, {"status": "defended", "score": 8})
        self.ok("POST", OOP + "/labs/1/undo")
        self.ok("PATCH", OOP + "/labs/1", {"title": "Класи та об'єкти"})
        self.ok("PATCH", OOP, {"name": "ООП-2"})
        expected = [
            rec("transition", "not_started", "in_progress"),
            rec("transition", "in_progress", "submitted"),
            rec("transition", "submitted", "defended", 8),
            rec("undo", "defended", "submitted"),
        ]
        path = "/disciplines/" + q("ООП-2") + "/labs/1/history"
        self.assertEqual(self.ok("GET", path), expected)
        self._restart()
        self.assertEqual(self.ok("GET", path), expected)

    def test_rejected_actions_and_edits_add_nothing(self):  # REQ-F-026
        self.error("POST", OOP + "/labs/1/undo", status=409, code="undo_unavailable")
        self.error(
            "POST",
            OOP + "/labs/1/transitions",
            {"status": "returned"},
            status=409,
            code="transition_not_allowed",
        )
        self.error(
            "POST",
            OOP + "/labs/1/transitions",
            {"status": "defended", "score": 11},
            status=409,
            code="score_out_of_range",
        )
        self.ok("PATCH", OOP + "/labs/1", {"deadline": "2026-12-01", "notes": "інша"})
        self.assertEqual(self.ok("GET", OOP + "/labs/1/history"), [])

    def test_history_follows_number_change_and_is_deleted_with_lab(self):  # REQ-F-026
        self.ok("POST", OOP + "/labs/1/transitions", {"status": "submitted"})
        self.ok("PATCH", OOP + "/labs/1", {"number": 5})
        self.assertEqual(
            self.ok("GET", OOP + "/labs/5/history"), [rec("transition", "not_started", "submitted")]
        )
        self.ok("DELETE", OOP + "/labs/5", expect=204)
        self.ok("POST", OOP + "/labs", {"number": 5, "title": "Нова"}, expect=201)
        self.assertEqual(self.ok("GET", OOP + "/labs/5/history"), [])

    def test_errors(self):  # AC-F-027
        self.error("GET", OOP + "/labs/9/history", status=404, code="not_found")
        self.error(
            "GET", "/disciplines/" + q("Фізика") + "/labs/1/history", status=404, code="not_found"
        )
        self.error("GET", OOP + "/labs/abc/history", status=400, code="invalid_value")
        status, _, body = self.call(
            "POST", OOP + "/labs/1/history", {}
        )  # лише GET; операції POST у контракті немає,
        self.assertEqual(
            (status, body["code"]), (400, "invalid_value")
        )  # тому без звірки з ним (як невідомий маршрут)

    def test_no_notes_or_links_in_history_and_file(self):  # REQ-F-026, ADD-002
        self.ok("POST", OOP + "/labs/1/transitions", {"status": "submitted"})
        history = self.ok("GET", OOP + "/labs/1/history")
        self.assertEqual([set(r) for r in history], [{"at", "kind", "from", "to", "score"}])
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(
            raw["disciplines"][0]["labs"][0]["history"],
            [rec("transition", "not_started", "submitted")],
        )

    def test_journal(
        self,
    ):  # ADD-002 без нових подій: перехід журналюється як раніше, перегляд — як http.request
        self.ok("POST", OOP + "/labs/1/transitions", {"status": "submitted"})
        self.ok("GET", OOP + "/labs/1/history")
        rows = [
            json.loads(line)
            for line in self.log_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertIn("lab.status_changed", [r["event"] for r in rows])
        last = [r for r in rows if r["event"] == "http.request"][-1]
        self.assertEqual(
            (last["method"], last["path"], last["status"]),
            ("GET", "/disciplines/ООП/labs/1/history", 200),
        )
        self.assertNotIn("секретна нотатка", self.log_file.read_text(encoding="utf-8"))


class DataFileVersions(ApiTestCase):
    def test_v1_file_upgraded_on_first_change(self):  # AC-NF-012
        self.seed(
            {
                "ООП": [
                    {
                        "number": 1,
                        "status": "submitted",
                        "max_score": 10,
                        "previous_status": "in_progress",
                    }
                ]
            }
        )
        card = self.ok("GET", OOP + "/labs/1")
        self.assertEqual(
            (card["status"], card["previous_status"], card["max_score"]),
            ("submitted", "in_progress", 10),
        )
        self.assertEqual(self.ok("GET", OOP + "/labs/1/history"), [])
        self.ok("POST", OOP + "/labs/1/transitions", {"status": "defended", "score": 9})
        raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(raw["format_version"], 2)
        self.assertEqual(
            raw["disciplines"][0]["labs"][0]["history"],
            [rec("transition", "submitted", "defended", 9)],
        )

    def test_corrupt_history_gives_500_and_file_unchanged(self):  # AC-NF-012
        lab = {
            "number": 1,
            "title": "Класи",
            "deadline": None,
            "link": None,
            "notes": None,
            "max_score": 10,
            "score": None,
            "status": "submitted",
            "previous_status": "in_progress",
            "history": [
                {
                    "at": TODAY,
                    "kind": "transition",
                    "from": "in_progress",
                    "to": "finished",
                    "score": None,
                }
            ],
        }
        content = json.dumps(
            {
                "format_version": 2,
                "last_reminder": None,
                "disciplines": [{"name": "ООП", "labs": [lab]}],
            },
            ensure_ascii=False,
        ).encode("utf-8")
        self.data_file.write_bytes(content)
        self.error("GET", "/disciplines", status=500, code="data_file_invalid")
        self.error("GET", OOP + "/labs/1/history", status=500, code="data_file_invalid")
        self.assertEqual(self.data_file.read_bytes(), content)
