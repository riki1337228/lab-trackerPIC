"""Життєвий цикл роботи: SRS §4, REQ-F-009…F-013, REQ-NF-007; BDD SC-07…SC-16, SC-23.

Таблицю дозволених переходів переписано з SRS §4 незалежно від коду (ризик R-AI-3).
"""

from datetime import date

from labtracker import lifecycle
from tests.support import IsolatedTestCase

SPEC_ALLOWED = {  # SRS §4, таблиця переходів
    "not_started": ["in_progress", "submitted", "defended"],
    "in_progress": ["submitted", "defended"],
    "submitted": ["returned", "defended"],
    "returned": ["submitted", "defended"],
    "defended": [],
}
TODAY = date(2026, 11, 20)


class TransitionTable(IsolatedTestCase):
    def test_statuses_are_glossary_codes(self):  # REQ-NF-007
        self.assertEqual(set(lifecycle.STATUSES), set(SPEC_ALLOWED))

    def test_all_25_pairs_match_spec(self):  # AC-NF-007
        for cur in SPEC_ALLOWED:
            for target in SPEC_ALLOWED:
                with self.subTest(cur=cur, target=target):
                    self.assertEqual(
                        lifecycle.can_transition(cur, target), target in SPEC_ALLOWED[cur]
                    )

    def test_allowed_targets_in_glossary_order(self):  # REQ-NF-006: перелік дозволених переходів
        for cur, expected in SPEC_ALLOWED.items():
            self.assertEqual(lifecycle.allowed_targets(cur), expected)


class ApplyTransition(IsolatedTestCase):
    def test_skip_to_submitted_remembers_previous(self):  # SC-08, AC-F-009
        self.assertEqual(
            lifecycle.apply_transition("not_started", None, "submitted", None),
            ("submitted", "not_started", None),
        )

    def test_defend_with_score(self):  # SC-10, AC-F-011
        self.assertEqual(
            lifecycle.apply_transition("in_progress", 10, "defended", 8),
            ("defended", "in_progress", 8),
        )

    def test_defend_with_zero_and_max_scores(self):  # межі діапазону 0…максимум
        self.assertEqual(lifecycle.apply_transition("submitted", 10, "defended", 0)[2], 0)
        self.assertEqual(lifecycle.apply_transition("submitted", 10, "defended", 10)[2], 10)

    def test_returned_only_from_submitted(self):  # SC-09, AC-F-010
        err = self.assertDomainError(
            "transition_not_allowed",
            lifecycle.apply_transition,
            "in_progress",
            10,
            "returned",
            None,
        )
        self.assertEqual(
            err.details, {"current_status": "in_progress", "allowed": ["submitted", "defended"]}
        )
        self.assertEqual(
            lifecycle.apply_transition("submitted", 10, "returned", None),
            ("returned", "submitted", None),
        )

    def test_backward_and_same_state_rejected(self):  # SC-08, AC-F-009
        self.assertDomainError(
            "transition_not_allowed",
            lifecycle.apply_transition,
            "submitted",
            10,
            "in_progress",
            None,
        )
        self.assertDomainError(
            "transition_not_allowed", lifecycle.apply_transition, "submitted", 10, "submitted", None
        )
        self.assertDomainError(
            "transition_not_allowed", lifecycle.apply_transition, "defended", 10, "submitted", None
        )

    def test_defend_without_score_is_missing_field(self):  # SC-11 (без балів)
        self.assertDomainError(
            "missing_field", lifecycle.apply_transition, "submitted", 10, "defended", None
        )

    def test_defend_score_above_max(self):  # SC-11 (11 при максимумі 10)
        self.assertDomainError(
            "score_out_of_range", lifecycle.apply_transition, "submitted", 10, "defended", 11
        )

    def test_defend_negative_or_fractional_score(self):  # SC-11 (−1, 7.5)
        self.assertDomainError(
            "invalid_value", lifecycle.apply_transition, "submitted", 10, "defended", -1
        )
        self.assertDomainError(
            "invalid_value", lifecycle.apply_transition, "submitted", 10, "defended", 7.5
        )
        self.assertDomainError(
            "invalid_value", lifecycle.apply_transition, "submitted", 10, "defended", True
        )

    def test_defend_without_max_score(self):  # SC-12, AC-F-011
        self.assertDomainError(
            "max_score_required", lifecycle.apply_transition, "submitted", None, "defended", 5
        )

    def test_score_for_other_state_is_invalid(self):  # SC-23
        self.assertDomainError(
            "invalid_value", lifecycle.apply_transition, "in_progress", 10, "submitted", 5
        )

    def test_unknown_state(self):  # стан «graded» відсутній у глосарії
        self.assertDomainError(
            "invalid_value", lifecycle.apply_transition, "submitted", 10, "graded", None
        )


class Undo(IsolatedTestCase):
    def test_undo_after_skip_returns_exact_previous(self):  # SC-13, AC-F-012
        self.assertEqual(
            lifecycle.apply_undo("submitted", "not_started", None), ("not_started", None, None)
        )

    def test_undo_defence_removes_score(self):  # SC-14
        self.assertEqual(
            lifecycle.apply_undo("defended", "submitted", 9), ("submitted", None, None)
        )

    def test_second_undo_is_unavailable(self):  # SC-13: глибина — один крок
        err = self.assertDomainError(
            "undo_unavailable", lifecycle.apply_undo, "not_started", None, None
        )
        self.assertEqual(err.details, {"current_status": "not_started"})


class Overdue(IsolatedTestCase):
    def test_overdue_table(self):  # SC-15, AC-F-013
        cases = [
            ("in_progress", date(2026, 11, 19), True),
            ("not_started", date(2026, 11, 19), True),
            ("in_progress", date(2026, 11, 20), False),
            ("submitted", date(2026, 11, 19), False),
            ("returned", date(2026, 11, 19), False),
            ("defended", date(2026, 11, 19), False),
            ("in_progress", None, False),
        ]
        for status, deadline, expected in cases:
            with self.subTest(status=status, deadline=deadline):
                self.assertEqual(lifecycle.is_overdue(status, deadline, TODAY), expected)
