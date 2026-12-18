"""Конфігурація Sphinx для довідника Python API Lab Tracker (ЛР 6).

Збирання: python -m sphinx -W -b html docs/sphinx docs/sphinx/_build/html
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import labtracker  # noqa: E402

project = "Lab Tracker"
author = "Оспіщев Родіон"
release = labtracker.__version__
language = "uk"

extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon", "sphinx.ext.viewcode"]
napoleon_google_docstring = True
napoleon_numpy_docstring = False
autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_default_options = {"members": True, "show-inheritance": True}

html_theme = "alabaster"
exclude_patterns = ["_build"]
