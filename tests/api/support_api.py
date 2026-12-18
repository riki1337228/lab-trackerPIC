"""Інфраструктура API-тестів (тікет #31).

Реальний HTTP-сервер на 127.0.0.1 і перевірка кожної відповіді за контрактом.

Кожна відповідь у кожному тесті перевіряється за spec/api/openapi.yaml (затверджено на API-GATE):
статус оголошено для операції, тип вмісту JSON, тіло відповідає схемі (OAS 3.0 з nullable).
Тест очікує конкретний статус — тому спершу перевіряється статус, потім контракт.
"""

import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache

import yaml
from openapi_schema_validator import OAS30Validator
from referencing import Registry, Resource

from tests.support import ROOT, IsolatedTestCase


def q(s: str) -> str:
    """URL-кодування сегмента шляху (кирилиця в назвах дисциплін)."""
    return urllib.parse.quote(s, safe="")


@lru_cache(maxsize=1)
def spec():
    return yaml.safe_load((ROOT / "spec/api/openapi.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _templates():
    out = []
    for template in spec()["paths"]:
        rx = "^" + re.sub(r"\{[^/]+\}", "[^/]+", template) + "$"
        out.append((re.compile(rx), template))
    return out


def operation(method: str, raw_path: str):
    path = urllib.parse.urlsplit(raw_path).path
    for rx, template in _templates():
        if rx.match(path):
            op = spec()["paths"][template].get(method.lower())
            if op:
                return template, op
    return None, None


def _resolve(obj):
    while isinstance(obj, dict) and "$ref" in obj:
        node = spec()
        for part in obj["$ref"].lstrip("#/").split("/"):
            node = node[part]
        obj = node
    return obj


def contract_errors(method: str, raw_path: str, status: int, headers, body) -> list[str]:
    template, op = operation(method, raw_path)
    if op is None:
        return [f"операції {method} {raw_path} немає в контракті"]
    responses = op["responses"]
    if str(status) not in responses:
        return [f"{op['operationId']}: код {status} не оголошено (є {sorted(responses)})"]
    resp = _resolve(responses[str(status)])
    errors = []
    for name in resp.get("headers", {}):
        if name not in headers:
            errors.append(f"{op['operationId']} {status}: немає заголовка {name}")
        elif not all(ord(ch) < 128 for ch in headers[name]):
            errors.append(f"{op['operationId']} {status}: заголовок {name} не ASCII")
    content = resp.get("content")
    if not content:
        if body not in (None, b"", ""):
            errors.append(f"{op['operationId']} {status}: тіло має бути порожнім")
        return errors
    if "application/json" not in headers.get("Content-Type", ""):
        errors.append(f"{op['operationId']} {status}: Content-Type {headers.get('Content-Type')!r}")
    schema = content["application/json"]["schema"]
    registry = Registry().with_resource("spec", Resource.opaque(spec()))
    wrapped = {"$ref": "spec#" + schema["$ref"][1:]} if "$ref" in schema else _rebase(schema)
    for e in OAS30Validator(wrapped, registry=registry).iter_errors(body):
        errors.append(f"{op['operationId']} {status}: схема — {e.message[:150]}")
        break
    return errors


def _rebase(schema):
    if isinstance(schema, dict):
        return {k: ("spec#" + v[1:] if k == "$ref" else _rebase(v)) for k, v in schema.items()}
    if isinstance(schema, list):
        return [_rebase(x) for x in schema]
    return schema


class ApiTestCase(IsolatedTestCase):
    """Сервер на вільному порту 127.0.0.1 для кожного тесту.

    Файли даних і журналу ізольовані (тимчасовий каталог).
    """

    def setUp(self):
        super().setUp()
        from labtracker import journal
        from labtracker.api.server import make_server
        from labtracker.service import Service
        from labtracker.storage import JsonStore

        journal.configure(self.log_file)
        self.server = make_server(Service(JsonStore(self.data_file)), 0)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        )
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    # --- запити ---
    def call(
        self, method: str, path: str, body=None, raw: bytes | None = None, expect: int | None = None
    ):
        """Повертає (status, headers, json|None).

        Якщо задано expect - перевіряє статус і відповідність контракту.
        """
        data = (
            raw if raw is not None else (None if body is None else json.dumps(body).encode("utf-8"))
        )
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                status, headers, payload = r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            status, headers, payload = e.code, e.headers, e.read()
        parsed = json.loads(payload.decode("utf-8")) if payload else None
        if expect is not None:
            self.assertEqual(status, expect, f"{method} {path}: {parsed}")
            problems = contract_errors(method, path, status, headers, parsed)
            self.assertEqual(problems, [], "порушення контракту")
        return status, headers, parsed

    def ok(self, method, path, body=None, expect=200):
        return self.call(method, path, body, expect=expect)[2]

    def error(self, method, path, body=None, *, status: int, code: str, raw: bytes | None = None):
        _, _, err = self.call(method, path, body, raw=raw, expect=status)
        self.assertEqual(err["code"], code, err)
        self.assertRegex(
            err["message"], "[А-Яа-яІіЇїЄєҐґ]", "повідомлення українською (REQ-NF-005)"
        )
        return err

    # --- підготовка даних прямо у файлі (кроки Given, як у BDD-сценаріях) ---
    def seed(self, disciplines: dict):
        """Записати файл даних версії 1.

        disciplines: {'ООП': [{number, title, status, deadline, max_score, score, ...}, ...]}
        """

        def lab(x):
            base = {
                "title": f"Робота {x['number']}",
                "deadline": None,
                "link": None,
                "notes": None,
                "max_score": None,
                "score": None,
                "status": "not_started",
                "previous_status": None,
            }
            base.update(x)
            return base

        payload = {
            "format_version": 1,
            "last_reminder": None,
            "disciplines": [
                {"name": n, "labs": [lab(x) for x in labs]} for n, labs in disciplines.items()
            ],
        }
        self.data_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
