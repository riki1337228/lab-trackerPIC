"""HTTP-сервер API лише на 127.0.0.1 (ADD-001: REQ-F-025, REQ-NF-009).

Контракт - spec/api/openapi.yaml. Шар API лише розбирає HTTP, викликає сервіс і перетворює
DomainError на коди стану єдиної моделі помилок. Кожен запит записується в журнал
(http.request), кожна відмова - як request.rejected (ADD-002).
"""

import json
import re
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .. import journal
from ..errors import CODES, DomainError
from ..service import Service

HOST = "127.0.0.1"
# Код єдиної моделі помилок -> статус HTTP (spec/api/openapi.yaml, components/responses).
HTTP_STATUS = {
    "invalid_value": 400,
    "missing_field": 400,
    "not_found": 404,
    "already_exists": 409,
    "confirmation_required": 409,
    "transition_not_allowed": 409,
    "max_score_required": 409,
    "score_out_of_range": 409,
    "max_score_below_score": 409,
    "undo_unavailable": 409,
    "data_file_invalid": 500,
    "internal_error": 500,
}
assert set(HTTP_STATUS) == set(CODES), "кожен код помилки повинен мати статус HTTP"
INTERNAL_MESSAGE = "Внутрішня помилка сервера. Подробиці — у журналі."
_D, _N = r"(?P<d>[^/]+)", r"(?P<n>[^/]+)"
ROUTES = [  # (метод, шаблон шляху, назва обробника) — у порядку paths контракту
    ("GET", r"/disciplines", "list_disciplines"),
    ("POST", r"/disciplines", "create_discipline"),
    ("PATCH", rf"/disciplines/{_D}", "rename_discipline"),
    ("DELETE", rf"/disciplines/{_D}", "delete_discipline"),
    ("GET", rf"/disciplines/{_D}/summary", "discipline_summary"),
    ("GET", r"/summary", "summaries"),
    ("GET", r"/labs", "list_labs"),
    ("GET", rf"/disciplines/{_D}/labs", "discipline_labs"),
    ("POST", rf"/disciplines/{_D}/labs", "create_lab"),
    ("GET", rf"/disciplines/{_D}/labs/{_N}", "get_lab"),
    ("PATCH", rf"/disciplines/{_D}/labs/{_N}", "update_lab"),
    ("DELETE", rf"/disciplines/{_D}/labs/{_N}", "delete_lab"),
    ("POST", rf"/disciplines/{_D}/labs/{_N}/transitions", "change_status"),
    ("POST", rf"/disciplines/{_D}/labs/{_N}/undo", "undo"),
    ("GET", rf"/disciplines/{_D}/labs/{_N}/history", "lab_history"),  # ADD-004
    ("GET", r"/overview", "overview"),
]
_COMPILED = [(m, re.compile(p + r"\Z"), h) for m, p, h in ROUTES]


def _number(raw: str) -> int:
    if not raw.isdigit() or int(raw) < 1:
        raise DomainError(
            "invalid_value",
            f"Номер роботи має бути цілим числом ≥ 1, отримано «{raw}».",
            {"field": "number", "expected": "integer >= 1"},
        )
    return int(raw)


def _object(body, allowed: tuple, required: tuple) -> dict:
    if not isinstance(body, dict):
        raise DomainError(
            "invalid_value", "Тіло запиту має бути JSON-об'єктом.", {"expected": "object"}
        )
    for key in body:
        if key not in allowed:
            raise DomainError("invalid_value", f"Поле «{key}» не підтримується.", {"field": key})
    for key in required:
        if key not in body:
            raise DomainError("missing_field", f"Вкажіть поле {key}.", {"field": key})
    return body


def _confirm(query: dict) -> bool:
    value = query.get("confirm", ["false"])[-1]
    if value not in ("true", "false"):
        raise DomainError(
            "invalid_value",
            f"Параметр confirm має бути true або false, отримано «{value}».",
            {"field": "confirm", "expected": "true | false"},
        )
    return value == "true"


def _json_body(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise DomainError(
            "invalid_value", "Тіло запиту має бути коректним JSON.", {"expected": "object"}
        ) from None


def _error_body(e: DomainError) -> dict:
    return {"code": e.code, "message": e.message, **({"details": e.details} if e.details else {})}


def _location_discipline(name: str) -> str:
    return "/disciplines/" + quote(name, safe="")  # заголовки HTTP — лише ASCII


class Api:
    """Обробники операцій контракту, по одному на operationId.

    Кожен обробник приймає іменовані аргументи з маршруту (d - назва дисципліни, n - номер
    роботи як рядок), query (розібраний рядок запиту) і body (розібраний JSON для POST/PATCH),
    а повертає (статус HTTP, тіло або None, додаткові заголовки). DomainError обробник не
    перехоплює - його перетворює на відповідь сервер.
    """

    def __init__(self, service: Service):
        """Прив'язати обробники до сервісу."""
        self.s = service

    def list_disciplines(self, **_):
        """GET /disciplines (listDisciplines)."""
        return 200, self.s.list_disciplines(), {}

    def create_discipline(self, body, **_):
        """POST /disciplines (createDiscipline): 201 і Location нової дисципліни."""
        created = self.s.create_discipline(_object(body, ("name",), ("name",))["name"])
        return 201, created, {"Location": _location_discipline(created["name"])}

    def rename_discipline(self, d, body, **_):
        """PATCH /disciplines/{discipline} (renameDiscipline): Location за новою назвою."""
        renamed = self.s.rename_discipline(d, _object(body, ("name",), ("name",))["name"])
        return 200, renamed, {"Location": _location_discipline(renamed["name"])}

    def delete_discipline(self, d, query, **_):
        """DELETE /disciplines/{discipline} (deleteDiscipline): 204; ?confirm=true|false."""
        self.s.delete_discipline(d, _confirm(query))
        return 204, None, {}

    def discipline_summary(self, d, **_):
        """GET /disciplines/{discipline}/summary (getDisciplineSummary)."""
        return 200, self.s.summary(d), {}

    def summaries(self, **_):
        """GET /summary (listSummaries)."""
        return 200, self.s.summary(), {}

    def list_labs(self, query, **_):
        """GET /labs (listLabs): необов'язковий ?discipline=, порожнє значення - 400."""
        name = query.get("discipline", [None])[-1]
        if name == "":
            raise DomainError(
                "invalid_value",
                "Параметр discipline не може бути порожнім.",
                {"field": "discipline"},
            )
        return 200, self.s.list_labs(name), {}

    def discipline_labs(self, d, **_):
        """GET /disciplines/{discipline}/labs (listDisciplineLabs)."""
        return 200, self.s.list_labs(d), {}

    def create_lab(self, d, body, **_):
        """POST /disciplines/{discipline}/labs (createLab): 201 і Location нової роботи."""
        lab = self.s.create_lab(d, body)
        return (
            201,
            lab,
            {"Location": f"{_location_discipline(lab['discipline'])}/labs/{lab['number']}"},
        )

    def get_lab(self, d, n, **_):
        """GET /disciplines/{discipline}/labs/{number} (getLab)."""
        return 200, self.s.get_lab(d, _number(n)), {}

    def update_lab(self, d, n, body, **_):
        """PATCH /disciplines/{discipline}/labs/{number} (updateLab)."""
        return 200, self.s.update_lab(d, _number(n), body), {}

    def delete_lab(self, d, n, **_):
        """DELETE /disciplines/{discipline}/labs/{number} (deleteLab): 204."""
        self.s.delete_lab(d, _number(n))
        return 204, None, {}

    def change_status(self, d, n, body, **_):
        """POST …/labs/{number}/transitions (changeStatus): тіло {status, score?}."""
        number = _number(n)
        body = _object(body, ("status", "score"), ())
        return 200, self.s.change_status(d, number, body.get("status"), body.get("score")), {}

    def undo(self, d, n, **_):
        """POST …/labs/{number}/undo (undoTransition): тіло не читається."""
        return 200, self.s.undo(d, _number(n)), {}

    def lab_history(self, d, n, **_):
        """GET …/labs/{number}/history (getLabHistory, ADD-004)."""
        return 200, self.s.lab_history(d, _number(n)), {}

    def overview(self, **_):
        """GET /overview (getOverview)."""
        return 200, self.s.overview(), {}


def make_server(service: Service, port: int) -> ThreadingHTTPServer:
    """Створити сервер на 127.0.0.1:port (port=0 — вільний порт) з маршрутами контракту."""
    api, lock = (
        Api(service),
        threading.Lock(),
    )  # один користувач: запити до файлу даних виконуються послідовно

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body, headers: dict):
            payload = b"" if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            if body is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _dispatch(self, method: str):
            started = time.perf_counter()
            url = urlsplit(self.path)
            path = unquote(url.path)
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                status, body, headers = self._route(method, url, raw)
            except DomainError as e:
                status, body, headers = HTTP_STATUS[e.code], _error_body(e), {}
                journal.log_event(
                    "request.rejected",
                    level="ERROR" if status >= 500 else "WARNING",
                    code=e.code,
                    method=method,
                    path=path,
                )
            except Exception as e:
                # ADD-003: непередбачена помилка -> 500 internal_error, подробиці лише в журналі
                status, body, headers = (
                    500,
                    _error_body(DomainError("internal_error", INTERNAL_MESSAGE)),
                    {},
                )
                journal.log_event(
                    "server.error",
                    level="ERROR",
                    method=method,
                    path=path,
                    error=repr(e),
                    trace=traceback.format_exc(limit=5),
                )
            self._send(status, body, headers)
            journal.log_event(
                "http.request",
                method=method,
                path=path,
                status=status,
                ms=round((time.perf_counter() - started) * 1000, 1),
            )

        def _route(self, method: str, url, raw: bytes):
            known_path = False
            for m, rx, handler in _COMPILED:
                match = rx.match(url.path)
                if not match:
                    continue
                known_path = True
                if m != method:
                    continue
                args = {k: (unquote(v) if k == "d" else v) for k, v in match.groupdict().items()}
                args["query"] = parse_qs(url.query, keep_blank_values=True)
                if method in ("POST", "PATCH") and handler != "undo":
                    args["body"] = _json_body(raw)
                with lock:
                    return getattr(api, handler)(**args)
            if known_path:
                raise DomainError(
                    "invalid_value",
                    f"Метод {method} для цього ресурсу не підтримується.",
                    {"method": method},
                )
            raise DomainError("not_found", "Ресурс не знайдено.", {"path": unquote(url.path)})

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PATCH(self):
            self._dispatch("PATCH")

        def do_DELETE(self):
            self._dispatch("DELETE")

        def log_message(
            self, *args
        ):  # стандартний вивід http.server вимкнено: усе йде в журнал дій
            pass

    return ThreadingHTTPServer((HOST, port), Handler)
