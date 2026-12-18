"""Правила атрибутів (SRS §3, REQ-F-001, F-004, F-022) і порядок за абеткою (REQ-F-023)."""

from labtracker import model
from labtracker.ordering import ukr_key
from tests.support import IsolatedTestCase


class Names(IsolatedTestCase):
    def test_name_is_trimmed(self):  # REQ-F-022
        self.assertEqual(model.clean_name("  ООП  "), "ООП")

    def test_blank_name_is_missing(self):  # SC-02 (назва з одних пробілів)
        self.assertDomainError("missing_field", model.clean_name, "   ")
        self.assertDomainError("missing_field", model.clean_name, "")

    def test_name_length_limit(self):  # SRS §3: до 100 символів
        self.assertEqual(model.clean_name("я" * 100), "я" * 100)
        self.assertDomainError("invalid_value", model.clean_name, "я" * 101)

    def test_name_must_be_string(self):
        self.assertDomainError("invalid_value", model.clean_name, 5)

    def test_title_rules(self):  # SRS §3: назва роботи до 200 символів
        self.assertEqual(model.clean_title(" Класи "), "Класи")
        self.assertDomainError("missing_field", model.clean_title, "  ")
        self.assertDomainError("invalid_value", model.clean_title, "x" * 201)

    def test_same_name_ignores_case_and_spaces(self):  # REQ-F-001, F-022
        self.assertTrue(model.same_name("ООП", " ооп "))
        self.assertFalse(model.same_name("ООП", "ОП"))


class UkrainianOrder(IsolatedTestCase):
    def test_spec_example(self):  # AC-F-023
        names = ["Історія", "алгоритми", "Ґрунтознавство", "Єдині системи"]
        self.assertEqual(
            sorted(names, key=ukr_key), ["алгоритми", "Ґрунтознавство", "Єдині системи", "Історія"]
        )

    def test_case_is_ignored(self):
        self.assertEqual(sorted(["бета", "Альфа"], key=ukr_key), ["Альфа", "бета"])

    def test_non_alphabet_after_letters_by_code(
        self,
    ):  # SRS: символи поза абеткою — після літер, за кодом Unicode
        self.assertEqual(
            sorted(["OOP", "Алгоритми", "123"], key=ukr_key), ["Алгоритми", "123", "OOP"]
        )
