"""Огляд і підсумок.

REQ-F-013, F-014, F-015; BDD SC-15…SC-19, SC-24. «Сьогодні» = 2026-11-20 (LABTRACKER_TODAY).
"""

from tests.api.support_api import ApiTestCase, q

OOP = "/disciplines/" + q("ООП")


class Overview(ApiTestCase):
    def nums(self, block):
        return [(x["discipline"], x["number"]) for x in block]

    def test_window_boundaries(self):  # SC-17, AC-F-014
        self.seed(
            {
                "ООП": [
                    {"number": 1, "status": "in_progress", "deadline": "2026-11-20"},
                    {"number": 2, "status": "not_started", "deadline": "2026-11-27"},
                    {"number": 3, "status": "not_started", "deadline": "2026-11-28"},
                    {
                        "number": 4,
                        "status": "defended",
                        "deadline": "2026-11-22",
                        "max_score": 10,
                        "score": 9,
                    },
                    {"number": 5, "status": "submitted", "deadline": "2026-11-23"},
                ]
            }
        )
        o = self.ok("GET", "/overview")
        self.assertEqual(o["today"], "2026-11-20")
        self.assertEqual(self.nums(o["upcoming"]), [("ООП", 1), ("ООП", 5), ("ООП", 2)])
        self.assertEqual((o["overdue"], o["returned"]), ([], []))

    def test_blocks(self):  # SC-18, SC-24, AC-F-014
        self.seed(
            {
                "ООП": [
                    {"number": 1, "status": "in_progress", "deadline": "2026-11-15"},
                    {"number": 2, "status": "not_started", "deadline": "2026-11-21"},
                    {
                        "number": 3,
                        "status": "returned",
                        "deadline": "2026-11-10",
                        "previous_status": "submitted",
                    },
                    {
                        "number": 4,
                        "status": "returned",
                        "deadline": "2026-11-22",
                        "previous_status": "submitted",
                    },
                    {"number": 5, "status": "returned", "previous_status": "submitted"},
                ],
                "Алгоритми": [{"number": 9, "status": "not_started", "deadline": "2026-11-15"}],
            }
        )
        o = self.ok("GET", "/overview")
        self.assertEqual(
            self.nums(o["overdue"]), [("Алгоритми", 9), ("ООП", 1)]
        )  # однаковий дедлайн → дисципліна за абеткою
        self.assertEqual(
            self.nums(o["returned"]), [("ООП", 3), ("ООП", 4), ("ООП", 5)]
        )  # без дедлайну — в кінці
        self.assertEqual(
            self.nums(o["upcoming"]), [("ООП", 2)]
        )  # повернута з дедлайном 22.11 не дублюється

    def test_overdue_can_be_submitted(self):  # SC-16
        self.seed({"ООП": [{"number": 1, "status": "in_progress", "deadline": "2026-11-10"}]})
        self.assertTrue(self.ok("GET", OOP + "/labs/1")["overdue"])
        lab = self.ok("POST", OOP + "/labs/1/transitions", {"status": "submitted"})
        self.assertFalse(lab["overdue"])


class Summary(ApiTestCase):
    def test_discipline_summary(self):  # SC-19, AC-F-015
        self.seed(
            {
                "ООП": [
                    {
                        "number": 1,
                        "status": "defended",
                        "max_score": 10,
                        "score": 8,
                        "previous_status": "submitted",
                    },
                    {
                        "number": 2,
                        "status": "defended",
                        "max_score": 10,
                        "score": 9,
                        "previous_status": "submitted",
                    },
                    {"number": 3, "status": "in_progress", "max_score": 10},
                ]
            }
        )
        self.assertEqual(
            self.ok("GET", OOP + "/summary"),
            {"discipline": "ООП", "defended": 2, "total": 3, "score_sum": 17, "max_score_sum": 20},
        )

    def test_all_summaries_sorted_and_empty(self):  # AC-F-015: «бали 0 з 0»
        self.seed({"ООП": [{"number": 1}], "Алгоритми": []})
        self.assertEqual(
            self.ok("GET", "/summary"),
            [
                {
                    "discipline": "Алгоритми",
                    "defended": 0,
                    "total": 0,
                    "score_sum": 0,
                    "max_score_sum": 0,
                },
                {
                    "discipline": "ООП",
                    "defended": 0,
                    "total": 1,
                    "score_sum": 0,
                    "max_score_sum": 0,
                },
            ],
        )
