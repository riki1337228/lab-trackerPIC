"""Спільна інфраструктура тестів (тікет #2): шлях до src і ізольоване середовище.

Кожен тест працює з тимчасовим каталогом: файл даних і журнал ніколи не торкаються
реальних ~/.labtracker (ризик R-AI-5), а «сьогодні» зафіксовано як 2026-11-20 (REQ-NF-008).
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

TODAY = "2026-11-20"
ENV_KEYS = ("LABTRACKER_DATA", "LABTRACKER_LOG", "LABTRACKER_TODAY", "LABTRACKER_PORT")


class IsolatedTestCase(unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp(prefix="labtracker-test-"))
        self._saved_env = {k: os.environ.get(k) for k in ENV_KEYS}
        os.environ["LABTRACKER_DATA"] = str(self.tmp / "data.json")
        os.environ["LABTRACKER_LOG"] = str(self.tmp / "labtracker.log")
        os.environ["LABTRACKER_TODAY"] = TODAY
        os.environ.pop("LABTRACKER_PORT", None)

    def tearDown(self):
        run_log = os.environ.get("LABTRACKER_RUN_LOG")  # журнал прогону для аналізу (REQ-NF-011)
        if run_log and self.log_file.exists():
            with open(run_log, "a", encoding="utf-8") as out:
                out.write(self.log_file.read_text(encoding="utf-8"))
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import logging

        for h in list(logging.getLogger("labtracker").handlers):
            h.close()
            logging.getLogger("labtracker").removeHandler(h)
        shutil.rmtree(self.tmp, ignore_errors=True)
        super().tearDown()

    @property
    def data_file(self) -> Path:
        return self.tmp / "data.json"

    @property
    def log_file(self) -> Path:
        return self.tmp / "labtracker.log"

    def assertDomainError(self, code, func, *args, **kwargs):
        """Перевіряє, що виклик кидає DomainError з указаним кодом; повертає виняток."""
        from labtracker.errors import DomainError

        with self.assertRaises(DomainError) as cm:
            func(*args, **kwargs)
        self.assertEqual(cm.exception.code, code, cm.exception.message)
        return cm.exception
