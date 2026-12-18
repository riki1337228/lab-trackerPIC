"""Позитивні й негативні сценарії контракту Lab Tracker API, перевірка проти mock API (Prism).

Запуск mock:  npx @stoplight/prism-cli@5.12.0 mock spec/api/openapi.yaml -h 127.0.0.1 -p 4010
Запуск:       python tests/contract/mock_scenarios.py [--base http://127.0.0.1:4010] [--md out.md]

Кожна відповідь перевіряється за схемою з openapi.yaml (OAS 3.0, з урахуванням nullable):
код стану, тип вмісту, структура тіла, для помилок — поле code.

Mock не містить бізнес-логіки. Тому сценарії, що залежать від даних (дублікат,
недозволений перехід), обирають задокументовану відповідь заголовком Prefer
(code=…, example=…): так перевіряється, що контракт ОГОЛОШУЄ цю відповідь
у правильній формі. Сценарії, де помилка видна з самого запиту (тип, формат,
зайві поля), mock відхиляє сам за схемою запиту — без Prefer.
"""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml
from openapi_schema_validator import OAS30Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "spec/api/openapi.yaml").read_text(encoding="utf-8"))
REG = Registry().with_resource("spec", Resource.opaque(SPEC))
q = urllib.parse.quote
D = "/disciplines/" + q("ООП")

# (id, тип, опис, метод, шлях, тіло, Prefer, очікуваний статус, схема, код помилки, REQ, SC)
SCENARIOS = [
    (
        "P-01",
        "+",
        "Список дисциплін",
        "GET",
        "/disciplines",
        None,
        None,
        200,
        "Discipline[]",
        None,
        "F-002, F-023",
        "",
    ),
    (
        "P-02",
        "+",
        "Додати дисципліну",
        "POST",
        "/disciplines",
        {"name": "Бази даних"},
        None,
        201,
        "Discipline",
        None,
        "F-001",
        "SC-01",
    ),
    (
        "P-03",
        "+",
        "Перейменувати дисципліну",
        "PATCH",
        D,
        {"name": "Об'єктно-орієнтоване програмування"},
        None,
        200,
        "Discipline",
        None,
        "F-021",
        "SC-26",
    ),
    (
        "P-04",
        "+",
        "Видалити дисципліну з роботами з confirm=true",
        "DELETE",
        D + "?confirm=true",
        None,
        None,
        204,
        None,
        None,
        "F-003",
        "SC-03",
    ),
    (
        "P-05",
        "+",
        "Додати роботу → стан not_started",
        "POST",
        D + "/labs",
        {"number": 1, "title": "Класи та об'єкти", "deadline": "2026-11-25", "max_score": 10},
        None,
        201,
        "Lab",
        None,
        "F-004",
        "SC-04",
    ),
    (
        "P-06",
        "+",
        "Картка роботи",
        "GET",
        D + "/labs/3",
        None,
        None,
        200,
        "Lab",
        None,
        "F-008, F-024",
        "",
    ),
    (
        "P-07",
        "+",
        "Видалити дедлайн роботи (null)",
        "PATCH",
        D + "/labs/1",
        {"deadline": None},
        None,
        200,
        "Lab",
        None,
        "F-005",
        "",
    ),
    (
        "P-08",
        "+",
        "Видалити роботу",
        "DELETE",
        D + "/labs/1",
        None,
        None,
        204,
        None,
        None,
        "F-006",
        "",
    ),
    (
        "P-09",
        "+",
        "Список робіт дисципліни з ознакою прострочення",
        "GET",
        "/labs?discipline=" + q("ООП"),
        None,
        None,
        200,
        "Lab[]",
        None,
        "F-007, F-013",
        "",
    ),
    (
        "P-10",
        "+",
        "Захист з балами 8 (пропуск етапів)",
        "POST",
        D + "/labs/1/transitions",
        {"status": "defended", "score": 8},
        None,
        200,
        "Lab",
        None,
        "F-009, F-011",
        "SC-10",
    ),
    (
        "P-11",
        "+",
        "Скасувати останній перехід",
        "POST",
        D + "/labs/1/undo",
        None,
        None,
        200,
        "Lab",
        None,
        "F-012",
        "SC-13",
    ),
    (
        "P-12",
        "+",
        "Огляд: прострочені, повернуті, найближчі",
        "GET",
        "/overview",
        None,
        None,
        200,
        "Overview",
        None,
        "F-013, F-014",
        "SC-18",
    ),
    (
        "P-13",
        "+",
        "Підсумок дисципліни",
        "GET",
        D + "/summary",
        None,
        None,
        200,
        "Summary",
        None,
        "F-015",
        "SC-19",
    ),
    (
        "P-14",
        "+",
        "Підсумки всіх дисциплін",
        "GET",
        "/summary",
        None,
        None,
        200,
        "Summary[]",
        None,
        "F-015",
        "",
    ),
    (
        "N-01",
        "−",
        "Порожня назва дисципліни",
        "POST",
        "/disciplines",
        {"name": "   "},
        None,
        400,
        "Error",
        None,
        "F-001, F-020",
        "SC-02",
    ),
    (
        "N-02",
        "−",
        "Зайве поле в запиті",
        "POST",
        "/disciplines",
        {"name": "X", "id": 5},
        None,
        400,
        "Error",
        None,
        "F-020",
        "",
    ),
    (
        "N-03",
        "−",
        "Дублікат дисципліни (без урахування регістру)",
        "POST",
        "/disciplines",
        {"name": "ооп"},
        "code=409",
        409,
        "Error",
        "already_exists",
        "F-001, F-022",
        "SC-02",
    ),
    (
        "N-04",
        "−",
        "Видалення дисципліни з роботами без підтвердження",
        "DELETE",
        D,
        None,
        "code=409",
        409,
        "Error",
        "confirmation_required",
        "F-003",
        "SC-03",
    ),
    (
        "N-05",
        "−",
        "Неіснуюча дисципліна",
        "GET",
        "/disciplines/" + q("Фізика") + "/summary",
        None,
        "code=404",
        404,
        "Error",
        "not_found",
        "F-022",
        "",
    ),
    (
        "N-06",
        "−",
        "Номер роботи «abc»",
        "POST",
        D + "/labs",
        {"number": "abc", "title": "X"},
        None,
        400,
        "Error",
        None,
        "F-020",
        "",
    ),
    (
        "N-07",
        "−",
        "Неіснуюча дата 2026-13-01",
        "POST",
        D + "/labs",
        {"number": 2, "title": "X", "deadline": "2026-13-01"},
        None,
        400,
        "Error",
        None,
        "F-020",
        "",
    ),
    (
        "N-08",
        "−",
        "Дублікат номера роботи",
        "POST",
        D + "/labs",
        {"number": 1, "title": "Інша"},
        "code=409",
        409,
        "Error",
        "already_exists",
        "F-004",
        "SC-05",
    ),
    (
        "N-09",
        "−",
        "Номер роботи в шляху «abc»",
        "GET",
        D + "/labs/abc",
        None,
        None,
        400,
        "Error",
        None,
        "F-020",
        "",
    ),
    (
        "N-10",
        "−",
        "Порожнє тіло редагування",
        "PATCH",
        D + "/labs/1",
        {},
        None,
        400,
        "Error",
        None,
        "F-005, F-020",
        "",
    ),
    (
        "N-11",
        "−",
        "Максимум менший за отримані бали",
        "PATCH",
        D + "/labs/3",
        {"max_score": 5},
        "code=409, example=maxBelowScore",
        409,
        "Error",
        "max_score_below_score",
        "F-005",
        "SC-06",
    ),
    (
        "N-12",
        "−",
        "Перехід in_progress → returned",
        "POST",
        D + "/labs/2/transitions",
        {"status": "returned"},
        "code=409, example=notAllowed",
        409,
        "Error",
        "transition_not_allowed",
        "F-010",
        "SC-09",
    ),
    (
        "N-13",
        "−",
        "Захист без максимального балу",
        "POST",
        D + "/labs/2/transitions",
        {"status": "defended", "score": 5},
        "code=409, example=maxRequired",
        409,
        "Error",
        "max_score_required",
        "F-011",
        "SC-12",
    ),
    (
        "N-14",
        "−",
        "Бали понад максимум",
        "POST",
        D + "/labs/1/transitions",
        {"status": "defended", "score": 11},
        "code=409, example=scoreOutOfRange",
        409,
        "Error",
        "score_out_of_range",
        "F-011",
        "SC-11",
    ),
    (
        "N-15",
        "−",
        "Від'ємні бали",
        "POST",
        D + "/labs/1/transitions",
        {"status": "defended", "score": -1},
        None,
        400,
        "Error",
        None,
        "F-011",
        "SC-11",
    ),
    (
        "N-16",
        "−",
        "Стан «graded», якого немає в глосарії",
        "POST",
        D + "/labs/1/transitions",
        {"status": "graded"},
        None,
        400,
        "Error",
        None,
        "F-009",
        "",
    ),
    (
        "N-17",
        "−",
        "Бали при переході не в defended",
        "POST",
        D + "/labs/1/transitions",
        {"status": "submitted", "score": 5},
        "code=400, example=scoreNotAllowed",
        400,
        "Error",
        "invalid_value",
        "F-011",
        "SC-23",
    ),
    (
        "N-18",
        "−",
        "Повторне скасування",
        "POST",
        D + "/labs/1/undo",
        None,
        "code=409",
        409,
        "Error",
        "undo_unavailable",
        "F-012",
        "SC-13",
    ),
    (
        "N-19",
        "−",
        "Пошкоджений файл даних (без шляху у відповіді)",
        "GET",
        "/labs",
        None,
        "code=500",
        500,
        "Error",
        "data_file_invalid",
        "F-019, ADD-001",
        "SC-22",
    ),
]


def validator(name):
    arr = name.endswith("[]")
    s = {"$ref": f"spec#/components/schemas/{name.rstrip('[]')}"}
    return OAS30Validator({"type": "array", "items": s} if arr else s, registry=REG)


def call(base, method, path, body, prefer):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if prefer:
        req.add_header("Prefer", prefer)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:4010")
    ap.add_argument("--md")
    a = ap.parse_args()
    out, fails = [], 0
    for sid, _kind, title, m, path, body, prefer, st, schema, code, req, sc in SCENARIOS:
        status, headers, raw = call(a.base, m, path, body, prefer)
        problems = []
        if status != st:
            problems.append(f"статус {status} ≠ {st}")
        js = None
        if schema:
            ctype = headers.get("Content-Type", "")
            if "json" not in ctype:
                problems.append(f"Content-Type {ctype!r}")
            try:
                js = json.loads(raw.decode("utf-8"))
                errs = [e.message for e in validator(schema).iter_errors(js)]
                if errs:
                    problems.append("схема: " + errs[0][:120])
            except ValueError:
                problems.append("тіло не JSON")
        if code and isinstance(js, dict) and js.get("code") != code:
            problems.append(f"code {js.get('code')!r} ≠ {code!r}")
        if (
            sid == "N-19"
            and isinstance(js, dict)
            and any(
                t in json.dumps(js, ensure_ascii=False)
                for t in (".json", "\\", "/home", "labtracker/")
            )
        ):
            problems.append("відповідь розкриває шлях")
        if m == "POST" and st == 201 and "Location" not in headers:
            problems.append("немає Location")
        ok = not problems
        fails += not ok
        got = f"{status}" + (
            f" `{js.get('code')}`" if isinstance(js, dict) and "code" in js else ""
        )
        print(
            f"{'PASS' if ok else 'FAIL'} {sid} {m} {urllib.parse.unquote(path)} -> {got}"
            + ("" if ok else "  " + "; ".join(problems))
        )
        out.append(
            f"| {sid} | {title} | `{m} {urllib.parse.unquote(path)}` | {prefer or '—'} | {st}"
            + (f" `{code}`" if code else "")
            + f" | {got} | {req} | {sc or '—'} | {'✅' if ok else '❌ ' + '; '.join(problems)} |"
        )
    print(f"\n{len(SCENARIOS) - fails}/{len(SCENARIOS)} PASS")
    if a.md:
        head = [
            "| ID | Сценарій | Запит | Prefer | Очікується | Отримано | REQ | BDD | Результат |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        Path(a.md).write_text(
            "\n".join(head + out)
            + f"\n\n**Разом: {len(SCENARIOS) - fails}/{len(SCENARIOS)} PASS**\n",
            encoding="utf-8",
            newline="\n",
        )
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
