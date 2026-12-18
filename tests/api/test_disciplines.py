"""Дисципліни через API.

REQ-F-001, F-002, F-003, F-018, F-021, F-022, F-023; BDD SC-01, SC-02, SC-03, SC-26, SC-27.
"""

from tests.api.support_api import ApiTestCase, q

OOP = "/disciplines/" + q("ООП")


class ListAndCreate(ApiTestCase):
    def test_first_run_empty_list(self):  # AC-F-018
        self.assertEqual(self.ok("GET", "/disciplines"), [])
        self.assertFalse(self.data_file.exists(), "читання не створює файл")

    def test_create_discipline(self):  # SC-01, AC-F-001
        status, headers, body = self.call(
            "POST", "/disciplines", {"name": "  Бази даних "}, expect=201
        )
        self.assertEqual(body, {"name": "Бази даних", "lab_count": 0})
        self.assertEqual(headers["Location"], "/disciplines/" + q("Бази даних"))
        self.assertEqual(self.ok("GET", "/disciplines"), [{"name": "Бази даних", "lab_count": 0}])

    def test_duplicate_ignoring_case_and_spaces(self):  # SC-02, AC-F-001
        self.ok("POST", "/disciplines", {"name": "ООП"}, expect=201)
        err = self.error(
            "POST", "/disciplines", {"name": " ооп "}, status=409, code="already_exists"
        )
        self.assertEqual(err["details"]["field"], "name")
        self.assertEqual(len(self.ok("GET", "/disciplines")), 1)

    def test_invalid_names(self):  # SC-02 (порожня назва), REQ-F-020
        self.error("POST", "/disciplines", {"name": "   "}, status=400, code="missing_field")
        self.error("POST", "/disciplines", {"name": "я" * 101}, status=400, code="invalid_value")
        self.error("POST", "/disciplines", {"name": 5}, status=400, code="invalid_value")
        self.error("POST", "/disciplines", {}, status=400, code="missing_field")
        self.error("POST", "/disciplines", {"name": "X", "id": 5}, status=400, code="invalid_value")
        self.error("POST", "/disciplines", raw=b"{not json", status=400, code="invalid_value")
        self.error("POST", "/disciplines", ["ООП"], status=400, code="invalid_value")
        self.assertEqual(self.ok("GET", "/disciplines"), [])

    def test_list_in_ukrainian_order_with_lab_count(self):  # AC-F-002, AC-F-023
        self.seed(
            {
                "Історія": [],
                "Бази даних": [{"number": 1}, {"number": 2}],
                "алгоритми": [],
                "Ґрунтознавство": [],
                "Єдині системи": [],
            }
        )
        self.assertEqual(
            self.ok("GET", "/disciplines"),
            [
                {"name": "алгоритми", "lab_count": 0},
                {"name": "Бази даних", "lab_count": 2},
                {"name": "Ґрунтознавство", "lab_count": 0},
                {"name": "Єдині системи", "lab_count": 0},
                {"name": "Історія", "lab_count": 0},
            ],
        )


class Rename(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.seed({"ООП": [{"number": 1}, {"number": 2}], "Бази даних": []})

    def test_rename_keeps_labs(self):  # SC-26, AC-F-021
        new = "Об'єктно-орієнтоване програмування"
        _, headers, body = self.call("PATCH", OOP, {"name": new}, expect=200)
        self.assertEqual(body, {"name": new, "lab_count": 2})
        self.assertEqual(headers["Location"], "/disciplines/" + q(new))
        self.assertEqual(len(self.ok("GET", "/disciplines/" + q(new) + "/labs")), 2)

    def test_rename_to_existing_other(self):  # SC-26
        self.error("PATCH", OOP, {"name": "бази даних"}, status=409, code="already_exists")

    def test_rename_case_only_allowed(self):  # AC-F-021: зміна лише регістру дозволена
        self.assertEqual(self.ok("PATCH", OOP, {"name": "ооп"})["name"], "ооп")

    def test_rename_missing_or_invalid(self):
        self.error(
            "PATCH", "/disciplines/" + q("Фізика"), {"name": "Х"}, status=404, code="not_found"
        )
        self.error("PATCH", OOP, {"name": " "}, status=400, code="missing_field")


class Delete(ApiTestCase):
    def test_delete_empty_without_confirmation(self):  # SC-27
        self.seed({"Фізика": []})
        self.call("DELETE", "/disciplines/" + q("Фізика"), expect=204)
        self.assertEqual(self.ok("GET", "/disciplines"), [])

    def test_delete_with_labs_needs_confirm(self):  # SC-03, AC-F-003, ADD-001 §4
        self.seed({"ООП": [{"number": 1}, {"number": 2}]})
        before = self.data_file.read_bytes()
        err = self.error("DELETE", OOP, status=409, code="confirmation_required")
        self.assertEqual(err["details"]["lab_count"], 2)
        self.error("DELETE", OOP + "?confirm=false", status=409, code="confirmation_required")
        self.assertEqual(
            self.data_file.read_bytes(), before, "без підтвердження дані не змінюються"
        )
        self.call("DELETE", OOP + "?confirm=true", expect=204)
        self.assertEqual(self.ok("GET", "/disciplines"), [])

    def test_delete_bad_confirm_and_missing(self):
        self.seed({"ООП": [{"number": 1}]})
        self.error("DELETE", OOP + "?confirm=maybe", status=400, code="invalid_value")
        self.error("DELETE", "/disciplines/" + q("Фізика"), status=404, code="not_found")


class Lookup(ApiTestCase):
    def test_lookup_ignores_case_and_spaces(self):  # AC-F-022
        self.seed({"ООП": [{"number": 1}]})
        self.assertEqual(
            self.ok("GET", "/disciplines/" + q(" ооп ") + "/summary")["discipline"], "ООП"
        )
        err = self.error(
            "GET", "/disciplines/" + q("Фізика") + "/summary", status=404, code="not_found"
        )
        self.assertIn("Фізика", err["message"])
