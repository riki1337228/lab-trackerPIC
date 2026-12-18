"""Життєвий цикл через API: REQ-F-009…F-012; BDD SC-07…SC-14, SC-23."""

from tests.api.support_api import ApiTestCase, q

LAB = "/disciplines/" + q("ООП") + "/labs/1"


class Transitions(ApiTestCase):
    def given(self, status="not_started", max_score=10, **extra):
        self.seed({"ООП": [dict(number=1, status=status, max_score=max_score, **extra)]})

    def move(self, status, score=None, expect=200):
        body = {"status": status} if score is None else {"status": status, "score": score}
        return self.ok("POST", LAB + "/transitions", body, expect=expect)

    def test_main_path(self):  # SC-07
        self.given()
        self.move("in_progress")
        self.move("submitted")
        lab = self.move("defended", 9)
        self.assertEqual(
            (lab["status"], lab["score"], lab["max_score"], lab["previous_status"]),
            ("defended", 9, 10, "submitted"),
        )

    def test_allowed_and_forbidden(self):  # SC-08
        cases = [
            ("not_started", "submitted", 200),
            ("in_progress", "not_started", 409),
            ("submitted", "in_progress", 409),
            ("returned", "submitted", 200),
            ("returned", "in_progress", 409),
            ("submitted", "submitted", 409),
        ]
        for cur, target, code in cases:
            with self.subTest(cur=cur, target=target):
                self.given(cur, previous_status=None)
                if code == 200:
                    self.assertEqual(self.move(target)["status"], target)
                else:
                    self.error(
                        "POST",
                        LAB + "/transitions",
                        {"status": target},
                        status=409,
                        code="transition_not_allowed",
                    )
                    self.assertEqual(self.ok("GET", LAB)["status"], cur)

    def test_returned_only_from_submitted(self):  # SC-09, REQ-NF-006
        self.given("in_progress")
        err = self.error(
            "POST",
            LAB + "/transitions",
            {"status": "returned"},
            status=409,
            code="transition_not_allowed",
        )
        self.assertEqual(
            err["details"], {"current_status": "in_progress", "allowed": ["submitted", "defended"]}
        )
        self.assertIn("Виконується", err["message"])

    def test_skip_to_defended(self):  # SC-10
        self.given()
        lab = self.move("defended", 8)
        self.assertEqual(
            (lab["status"], lab["score"], lab["previous_status"]), ("defended", 8, "not_started")
        )

    def test_bad_scores(self):  # SC-11
        self.given("submitted")
        self.error(
            "POST", LAB + "/transitions", {"status": "defended"}, status=400, code="missing_field"
        )
        self.error(
            "POST",
            LAB + "/transitions",
            {"status": "defended", "score": 11},
            status=409,
            code="score_out_of_range",
        )
        self.error(
            "POST",
            LAB + "/transitions",
            {"status": "defended", "score": -1},
            status=400,
            code="invalid_value",
        )
        self.error(
            "POST",
            LAB + "/transitions",
            {"status": "defended", "score": 7.5},
            status=400,
            code="invalid_value",
        )
        self.assertEqual(self.ok("GET", LAB)["status"], "submitted")

    def test_defend_without_max(self):  # SC-12
        self.given("submitted", max_score=None)
        err = self.error(
            "POST",
            LAB + "/transitions",
            {"status": "defended", "score": 5},
            status=409,
            code="max_score_required",
        )
        self.assertIn("максимальний бал", err["message"])

    def test_score_with_other_state(self):  # SC-23
        self.given("in_progress")
        self.error(
            "POST",
            LAB + "/transitions",
            {"status": "submitted", "score": 5},
            status=400,
            code="invalid_value",
        )
        self.assertEqual(self.ok("GET", LAB)["status"], "in_progress")

    def test_unknown_state_and_bad_body(self):  # стан «graded» відсутній у глосарії
        self.given()
        self.error(
            "POST", LAB + "/transitions", {"status": "graded"}, status=400, code="invalid_value"
        )
        self.error("POST", LAB + "/transitions", {}, status=400, code="missing_field")
        self.error(
            "POST",
            LAB + "/transitions",
            {"status": "submitted", "extra": 1},
            status=400,
            code="invalid_value",
        )
        self.error(
            "POST",
            "/disciplines/" + q("ООП") + "/labs/9/transitions",
            {"status": "submitted"},
            status=404,
            code="not_found",
        )


class Undo(ApiTestCase):
    def test_undo_once_after_skip(self):  # SC-13
        self.seed({"ООП": [{"number": 1}]})
        self.ok("POST", LAB + "/transitions", {"status": "submitted"})
        lab = self.ok("POST", LAB + "/undo")
        self.assertEqual((lab["status"], lab["previous_status"]), ("not_started", None))
        err = self.error("POST", LAB + "/undo", status=409, code="undo_unavailable")
        self.assertEqual(err["details"], {"current_status": "not_started"})

    def test_undo_defence_removes_score(self):  # SC-14
        self.seed({"ООП": [{"number": 1, "status": "submitted", "max_score": 10}]})
        self.ok("POST", LAB + "/transitions", {"status": "defended", "score": 9})
        lab = self.ok("POST", LAB + "/undo")
        self.assertEqual((lab["status"], lab["score"]), ("submitted", None))
        self.assertIsNone(self.ok("GET", LAB)["score"])
