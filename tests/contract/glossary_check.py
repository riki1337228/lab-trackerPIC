"""Перевірка термінології коду й контракту проти глосарію SRS (ЛР № 6, крок 3).

Збирає ідентифікатори (імена функцій, класів, параметрів, атрибутів) і рядкові ключі з
``src/labtracker`` та імена полів і параметрів з ``spec/api/openapi.yaml``. Повідомляє:

* синоніми, які глосарій забороняє або які дублюють його терміни (``graded``, ``grade``,
  ``subject``, ``state`` тощо);
* коди глосарію, яких немає ні в коді, ні в контракті (можливий розрив термінології).

Запуск: ``.venv\\Scripts\\python tests/contract/glossary_check.py``.
Код виходу 1, якщо знайдено синоніми.
"""

import ast
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

# Коди з глосарію SRS (розділ «Глосарій») і терміни адендумів ADD-002, ADD-004.
GLOSSARY = {
    "discipline",
    "lab",
    "number",
    "deadline",
    "today",
    "status",
    "not_started",
    "in_progress",
    "submitted",
    "returned",
    "defended",
    "previous_status",
    "undo",
    "max_score",
    "score",
    "overdue",
    "reminder",
}
ADDENDA = {"history", "kind", "transition"}
# Синоніми, які не повинні з'являтися замість термінів глосарію.
SYNONYMS = {
    "graded": "defended",
    "grade": "score",
    "grades": "score",
    "mark": "score",
    "marks": "score",
    "points": "score",
    "subject": "discipline",
    "course": "discipline",
    "task": "lab",
    "assignment": "lab",
    "state": "status",
    "due": "deadline",
    "due_date": "deadline",
    "late": "overdue",
    "expired": "overdue",
    "rollback": "undo",
    "revert": "undo",
    "evaluated": "defended",
    "accepted": "defended",
    "done": "defended",
    "finished": "defended",
}


def code_words() -> dict[str, set[str]]:
    """Повернути {слово: {файл:рядок, ...}} для ідентифікаторів і рядкових ключів коду."""
    found: dict[str, set[str]] = {}

    def add(word: str, where: str) -> None:
        for part in re.split(r"[^A-Za-z]+|(?<=[a-z])(?=[A-Z])", word):
            if part:
                found.setdefault(part.lower(), set()).add(where)
        found.setdefault(word.lower(), set()).add(where)

    for path in sorted((ROOT / "src/labtracker").rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            where = f"{rel}:{getattr(node, 'lineno', 0)}"
            if isinstance(node, ast.FunctionDef | ast.ClassDef):
                add(node.name, where)
            elif isinstance(node, ast.arg):
                add(node.arg, where)
            elif isinstance(node, ast.Name):
                add(node.id, where)
            elif isinstance(node, ast.Attribute):
                add(node.attr, where)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if re.fullmatch(r"[a-z_]+", node.value):  # ключі JSON і коди, не тексти повідомлень
                    add(node.value, where)
    return found


def contract_words() -> set[str]:
    """Повернути імена полів схем і параметрів контракту OpenAPI."""
    spec = yaml.safe_load((ROOT / "spec/api/openapi.yaml").read_text(encoding="utf-8"))
    words = set()
    for schema in spec["components"]["schemas"].values():
        words |= set(schema.get("properties", {}))
        words |= {str(v) for v in schema.get("enum", []) if v}
    for param in spec["components"]["parameters"].values():
        words.add(param["name"])
    for path in spec["paths"]:
        words |= set(re.findall(r"[a-z_]+", path))
    return {w.lower() for w in words}


def main() -> int:
    """Вивести звіт і повернути 1, якщо знайдено синоніми."""
    code, contract = code_words(), contract_words()
    bad = 0
    print("Синоніми замість термінів глосарію:")
    for word, term in sorted(SYNONYMS.items()):
        places = sorted(code.get(word, set())) + (["openapi.yaml"] if word in contract else [])
        if places:
            bad += 1
            print(f"  {word!r} (термін: {term}) - {', '.join(places[:5])}")
    if not bad:
        print("  немає")
    print("Коди глосарію та адендумів у коді / контракті:")
    for term in sorted(GLOSSARY | ADDENDA):
        in_code, in_contract = term in code, term in contract
        note = "" if in_code or in_contract else "  <- немає ні в коді, ні в контракті"
        yes = {True: "так", False: "ні"}
        print(f"  {term:16} код: {yes[in_code]:3} контракт: {yes[in_contract]:3}{note}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
