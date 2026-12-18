"""REQ-NF-008 (тестованість), REQ-NF-009 (порт API), REQ-NF-010 (розташування журналу)."""

import os
from datetime import date
from pathlib import Path

from labtracker import config
from tests.support import IsolatedTestCase


class ConfigFromEnvironment(IsolatedTestCase):
    def test_data_path_from_env(self):  # AC-NF-008
        self.assertEqual(config.data_path(), self.data_file)

    def test_data_path_default(self):  # SRS §6.2
        os.environ.pop("LABTRACKER_DATA")
        self.assertEqual(config.data_path(), Path.home() / ".labtracker" / "data.json")

    def test_log_path_from_env_and_default(self):  # ADD-002 REQ-NF-010
        self.assertEqual(config.log_path(), self.log_file)
        os.environ.pop("LABTRACKER_LOG")
        self.assertEqual(config.log_path(), Path.home() / ".labtracker" / "labtracker.log")

    def test_port_default_and_env(self):  # ADD-001 REQ-NF-009
        self.assertEqual(config.port(), 8765)
        os.environ["LABTRACKER_PORT"] = "9123"
        self.assertEqual(config.port(), 9123)

    def test_today_from_env(self):  # AC-NF-008
        self.assertEqual(config.today(), date(2026, 11, 20))

    def test_today_default_is_system_date(self):
        os.environ.pop("LABTRACKER_TODAY")
        self.assertEqual(config.today(), date.today())

    def test_invalid_today_is_rejected(self):  # AC-NF-008: 2026-13-01 — помилка введення
        os.environ["LABTRACKER_TODAY"] = "2026-13-01"
        with self.assertRaises(ValueError):
            config.today()
