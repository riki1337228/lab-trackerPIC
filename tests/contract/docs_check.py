"""Перевірка документації API проти фактичного коду (ЛР 6, крок 9).

Що перевіряється:

1. Python API (Sphinx): кожен модуль з `docs/sphinx/*.rst` імпортується; у кожного публічного
   елемента пакета є docstring; імена в розділі `Args:` збігаються з параметрами сигнатури
   (немає зайвих і пропущених параметрів).
2. REST API: маршрути `api/server.py` і операції `spec/api/openapi.yaml` збігаються попарно
   (метод + шлях); docstring кожного обробника `Api` називає правильний operationId і шлях;
   кожен обробник викликає метод `Service`, який існує.
3. Посилання в документації (`README.md`, `docs/*.md`): відносні посилання на файли ведуть на
   наявні файли; змінні `LABTRACKER_*` існують у `config.py`; згадані модулі `labtracker.*`
   імпортуються; запити `Send-Api МЕТОД шлях` з посібника відповідають маршрутам сервера.

Запуск: .venv\\Scripts\\python tests/contract/docs_check.py   (код виходу 1, якщо є розбіжності)
"""

import ast
import importlib
import inspect
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "labtracker"
sys.path.insert(0, str(ROOT / "src"))

from labtracker.api import server  # noqa: E402
from labtracker.service import Service  # noqa: E402

DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
problems: list[str] = []
checked: dict[str, int] = {}


def count(kind: str, n: int = 1) -> None:
    """Порахувати перевірений елемент для підсумку."""
    checked[kind] = checked.get(kind, 0) + n


def args_section(doc: str) -> list[str]:
    """Імена параметрів із розділу `Args:` Google-docstring-а."""
    m = re.search(r"^\s*Args:\n(.*?)(?=^\s*\w[\w ]*:\n|\Z)", doc, re.M | re.S)
    if not m:
        return []
    names = re.findall(r"^\s{4,}(\*{0,2}\w+)(?: \([^)]*\))?:", m.group(1), re.M)
    return [n.lstrip("*") for n in names]


def check_python_api() -> None:
    """Пункт 1: модулі Sphinx, docstring-и, параметри Args."""
    for rst in sorted((ROOT / "docs" / "sphinx").glob("*.rst")):
        for mod in re.findall(r"automodule:: ([\w.]+)", rst.read_text(encoding="utf-8")):
            count("модулі Sphinx")
            try:
                importlib.import_module(mod)
            except ImportError as e:
                problems.append(f"{rst.name}: модуль {mod} не імпортується ({e})")
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if not ast.get_docstring(tree):
            problems.append(f"{rel}: немає docstring-а модуля")
        top = [n for n in tree.body if isinstance(n, ast.FunctionDef | ast.ClassDef)]
        methods = [
            m
            for c in top
            if isinstance(c, ast.ClassDef) and not c.name.startswith("_")
            for m in c.body
        ]
        for node in top + methods:  # вкладені функції - не публічний API
            if not isinstance(node, ast.FunctionDef | ast.ClassDef):
                continue
            public = not node.name.startswith("_") or node.name == "__init__"
            if not public or node.name.startswith("do_") or node.name == "log_message":
                continue
            count("публічні елементи")
            doc = ast.get_docstring(node)
            if not doc:
                problems.append(f"{rel}:{node.lineno} {node.name}: немає docstring-а")
                continue
            if isinstance(node, ast.FunctionDef):
                params = [
                    a.arg for a in node.args.args + node.args.kwonlyargs if a.arg not in ("self",)
                ]
                if node.args.kwarg and node.args.kwarg.arg != "_":
                    params.append(node.args.kwarg.arg)
                documented = args_section(doc)
                if documented:
                    count("розділи Args")
                    extra = set(documented) - set(params)
                    missing = set(params) - set(documented)
                    if extra:
                        problems.append(f"{rel}:{node.lineno} {node.name}: у Args зайві {extra}")
                    if missing:
                        problems.append(
                            f"{rel}:{node.lineno} {node.name}: у Args пропущено {missing}"
                        )


def check_rest_api() -> None:
    """Пункт 2: маршрути сервера проти операцій контракту."""
    spec = yaml.safe_load((ROOT / "spec" / "api" / "openapi.yaml").read_text(encoding="utf-8"))
    ops = {}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method in ("get", "post", "patch", "delete", "put"):
                ops[(method.upper(), path)] = op["operationId"]
    routes = {}
    for method, pattern, handler in server.ROUTES:
        path = pattern.replace(server._D, "{discipline}").replace(server._N, "{number}")
        routes[(method, path)] = handler
    count("операції контракту", len(ops))
    for key in sorted(set(ops) - set(routes)):
        problems.append(f"контракт: операції {ops[key]} {key} немає серед маршрутів сервера")
    for key in sorted(set(routes) - set(ops)):
        problems.append(f"сервер: маршрут {key} ({routes[key]}) не описано в контракті")
    for key in sorted(set(ops) & set(routes)):
        handler = routes[key]
        func = getattr(server.Api, handler, None)
        if func is None:
            problems.append(f"сервер: обробника Api.{handler} немає")
            continue
        doc = inspect.getdoc(func) or ""
        if f"({ops[key]}" not in doc:
            problems.append(f"Api.{handler}: docstring не називає operationId {ops[key]}")
        method, path = key
        shown = re.search(r"(GET|POST|PATCH|DELETE) (\S+)", doc)
        if not shown or shown.group(1) != method:
            problems.append(f"Api.{handler}: у docstring-у інший метод HTTP, ніж {method}")
        elif not (
            shown.group(2) == path
            or shown.group(2).startswith("…")
            and path.endswith(shown.group(2)[1:])
        ):
            problems.append(f"Api.{handler}: шлях у docstring-у {shown.group(2)} ≠ {path}")
        for called in re.findall(r"self\.s\.(\w+)\(", inspect.getsource(func)):
            if not callable(getattr(Service, called, None)):
                problems.append(f"Api.{handler}: викликає неіснуючий Service.{called}")
        count("обробники Api")


def route_for(method: str, path: str) -> bool:
    """Чи є маршрут сервера для запиту з посібника (змінні PowerShell -> зразкові значення)."""
    path = re.sub(r"\$\(?\$?(OOP|DB|D)\)?", "/disciplines/X", path)
    path = re.sub(r"\(D \"[^\"]+\"\)", "/disciplines/X", path).split("?")[0]
    return any(m == method and rx.match(path) for m, rx, _ in server._COMPILED)


def check_doc_links() -> None:
    """Пункт 3: посилання, змінні середовища, модулі й запити в документації."""
    config_src = (SRC / "config.py").read_text(encoding="utf-8")
    for doc in DOCS:
        rel = doc.relative_to(ROOT).as_posix()
        text = doc.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text):
            if target.startswith(("http://", "https://")):
                continue
            count("посилання на файли")
            if not (doc.parent / target).exists():
                problems.append(f"{rel}: посилання на відсутній файл {target}")
        for var in set(re.findall(r"LABTRACKER_[A-Z_]+", text)):
            count("змінні середовища")
            if f'"{var}"' not in config_src and var != "LABTRACKER_RUN_LOG":
                problems.append(f"{rel}: змінної {var} немає в config.py")
        for mod in set(re.findall(r"\blabtracker(?:\.\w+)+", text)) - {"labtracker.log"}:
            count("модулі в тексті")
            try:
                importlib.import_module(mod)
            except ImportError:
                problems.append(f"{rel}: модуль {mod} не існує")
        for method, path in re.findall(
            r"Send-Api (GET|POST|PATCH|DELETE) (\(D \"[^\"]+\"\)|[^\s`,]+)", text
        ):
            count("запити посібника")
            if not route_for(method, path.strip('"')):
                problems.append(f"{rel}: запит {method} {path} не відповідає жодному маршруту")


check_python_api()
check_rest_api()
check_doc_links()
print("Перевірено:")
for kind, n in checked.items():
    print(f"  {kind}: {n}")
print("Розбіжності документації з кодом:", "немає" if not problems else len(problems))
for p in problems:
    print("  -", p)
sys.exit(1 if problems else 0)
