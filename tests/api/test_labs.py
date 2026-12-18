"""Роботи через API: REQ-F-004…F-008, F-020, F-024; BDD SC-04, SC-05, SC-06."""

from tests.api.support_api import ApiTestCase, q

OOP = "/disciplines/" + q("ООП")


class Create(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.seed({"ООП": [], "Бази даних": []})

    def test_new_lab_is_not_started(self):  # SC-04, AC-F-004
        _, headers, lab = self.call(
            "POST",
            OOP + "/labs",
            {"number": 1, "title": " Класи та об'єкти ", "deadline": "2026-11-25", "max_score": 10},
            expect=201,
        )
        self.assertEqual(
            lab,
            {
                "discipline": "ООП",
                "number": 1,
                "title": "Класи та об'єкти",
                "deadline": "2026-11-25",
                "link": None,
                "notes": None,
                "max_score": 10,
                "score": None,
                "status": "not_started",
                "previous_status": None,
                "overdue": False,
            },
        )
        self.assertEqual(headers["Location"], OOP + "/labs/1")

    def test_number_unique_only_within_discipline(self):  # SC-05, AC-F-004
        self.ok("POST", OOP + "/labs", {"number": 1, "title": "А"}, expect=201)
        err = self.error(
            "POST", OOP + "/labs", {"number": 1, "title": "Інша"}, status=409, code="already_exists"
        )
        self.assertEqual(err["details"]["field"], "number")
        self.ok(
            "POST",
            "/disciplines/" + q("Бази даних") + "/labs",
            {"number": 1, "title": "ER-діаграма"},
            expect=201,
        )

    def test_invalid_input(self):  # AC-F-020
        self.error(
            "POST", OOP + "/labs", {"number": "abc", "title": "X"}, status=400, code="invalid_value"
        )
        self.error(
            "POST", OOP + "/labs", {"number": 0, "title": "X"}, status=400, code="invalid_value"
        )
        err = self.error(
            "POST",
            OOP + "/labs",
            {"number": 2, "title": "X", "deadline": "2026-13-01"},
            status=400,
            code="invalid_value",
        )
        self.assertEqual(err["details"]["field"], "deadline")
        self.error(
            "POST", OOP + "/labs", {"number": 2, "title": "  "}, status=400, code="missing_field"
        )
        self.error("POST", OOP + "/labs", {"title": "X"}, status=400, code="missing_field")
        self.error(
            "POST",
            OOP + "/labs",
            {"number": 2, "title": "X", "max_score": 0},
            status=400,
            code="invalid_value",
        )
        self.error(
            "POST",
            OOP + "/labs",
            {"number": 2, "title": "X", "status": "defended"},
            status=400,
            code="invalid_value",
        )
        self.assertEqual(self.ok("GET", OOP + "/labs"), [])

    def test_unknown_discipline(self):
        self.error(
            "POST",
            "/disciplines/" + q("Фізика") + "/labs",
            {"number": 1, "title": "X"},
            status=404,
            code="not_found",
        )


class CardAndList(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.seed(
            {
                "ООП": [
                    {"number": 10, "title": "Десята"},
                    {
                        "number": 2,
                        "title": "Друга",
                        "deadline": "2026-11-19",
                        "status": "in_progress",
                    },
                    {
                        "number": 3,
                        "title": "Третя",
                        "status": "defended",
                        "max_score": 10,
                        "score": 8,
                        "previous_status": "submitted",
                        "notes": "нотатка",
                        "link": "https://moodle/3",
                    },
                ],
                "Алгоритми": [{"number": 1, "title": "Сортування"}],
            }
        )

    def test_card(self):  # AC-F-008, REQ-F-024 (ADD-001 §4: null замість «—»)
        lab = self.ok("GET", OOP + "/labs/3")
        self.assertEqual(
            (lab["score"], lab["max_score"], lab["status"], lab["notes"], lab["link"]),
            (8, 10, "defended", "нотатка", "https://moodle/3"),
        )
        empty = self.ok("GET", OOP + "/labs/10")
        self.assertEqual(
            (empty["deadline"], empty["max_score"], empty["score"]), (None, None, None)
        )

    def test_card_errors(self):
        self.error("GET", OOP + "/labs/7", status=404, code="not_found")
        self.error("GET", OOP + "/labs/abc", status=400, code="invalid_value")
        self.error("GET", OOP + "/labs/0", status=400, code="invalid_value")

    def test_list_all_sorted_with_overdue_flag(
        self,
    ):  # AC-F-007: дисципліна (абетка), потім номер; №10 після №2
        labs = self.ok("GET", "/labs")
        self.assertEqual(
            [(x["discipline"], x["number"]) for x in labs],
            [("Алгоритми", 1), ("ООП", 2), ("ООП", 3), ("ООП", 10)],
        )
        self.assertEqual([x["overdue"] for x in labs], [False, True, False, False])

    def test_list_filtered_by_discipline(self):  # AC-F-007
        self.assertEqual(
            [x["number"] for x in self.ok("GET", "/labs?discipline=" + q("ооп"))], [2, 3, 10]
        )
        self.assertEqual([x["number"] for x in self.ok("GET", OOP + "/labs")], [2, 3, 10])
        self.error("GET", "/labs?discipline=" + q("Фізика"), status=404, code="not_found")

    def test_empty_discipline_filter_rejected(
        self,
    ):  # ADD-003: порожній параметр discipline — 400 (додано під час верифікації)
        err = self.error("GET", "/labs?discipline=", status=400, code="invalid_value")
        self.assertEqual(err["details"], {"field": "discipline"})


class Update(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.seed(
            {
                "ООП": [
                    {"number": 1, "deadline": "2026-11-25", "max_score": 10},
                    {"number": 2},
                    {
                        "number": 3,
                        "status": "defended",
                        "max_score": 10,
                        "score": 8,
                        "previous_status": "submitted",
                    },
                ]
            }
        )

    def test_change_and_remove_deadline(self):  # AC-F-005
        self.assertEqual(
            self.ok("PATCH", OOP + "/labs/1", {"deadline": "2026-12-01"})["deadline"], "2026-12-01"
        )
        self.assertIsNone(self.ok("PATCH", OOP + "/labs/1", {"deadline": None})["deadline"])
        self.assertIsNone(self.ok("GET", OOP + "/labs/1")["deadline"])

    def test_change_title_and_number(self):
        lab = self.ok("PATCH", OOP + "/labs/1", {"title": "Нова назва", "number": 7})
        self.assertEqual((lab["title"], lab["number"]), ("Нова назва", 7))
        self.error("GET", OOP + "/labs/1", status=404, code="not_found")
        self.error("PATCH", OOP + "/labs/7", {"number": 2}, status=409, code="already_exists")

    def test_max_below_score_rejected(self):  # SC-06, AC-F-005
        self.error(
            "PATCH", OOP + "/labs/3", {"max_score": 5}, status=409, code="max_score_below_score"
        )
        self.error(
            "PATCH", OOP + "/labs/3", {"max_score": None}, status=409, code="max_score_below_score"
        )
        self.assertEqual(self.ok("GET", OOP + "/labs/3")["max_score"], 10)

    def test_state_is_not_patchable_and_body_required(
        self,
    ):  # стан змінюється лише через transitions
        self.error(
            "PATCH", OOP + "/labs/1", {"status": "submitted"}, status=400, code="invalid_value"
        )
        self.error("PATCH", OOP + "/labs/1", {}, status=400, code="missing_field")
        self.error("PATCH", OOP + "/labs/1", {"title": " "}, status=400, code="missing_field")


class Delete(ApiTestCase):
    def test_delete_lab(self):  # AC-F-006
        self.seed({"ООП": [{"number": 1}, {"number": 2}]})
        self.call("DELETE", "/disciplines/" + q("ООП") + "/labs/1", expect=204)
        self.error("GET", "/disciplines/" + q("ООП") + "/labs/1", status=404, code="not_found")
        self.assertEqual(self.ok("GET", "/disciplines/" + q("ООП") + "/summary")["total"], 1)
        self.error("DELETE", "/disciplines/" + q("ООП") + "/labs/1", status=404, code="not_found")
