"""Незалежна перевірка контракту на справжньому сервері через Prism proxy.

Верифікація, ризик R-AI-3.

Запускає `python -m labtracker.api` з тимчасовими даними й журналом, ставить перед ним
`prism proxy spec/api/openapi.yaml` і проганяє сценарій через proxy. Prism повертає у заголовку
`sl-violations` порушення контракту; порушенням вважається будь-яке зауваження до ВІДПОВІДІ сервера.
Зауваження до запиту очікувані лише в негативних сценаріях, де запит навмисно некоректний.

Запуск: .venv\\Scripts\\python tests/contract/live_contract_check.py   (потрібні Node.js і npx)
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def q(s: str) -> str:
    """URL-кодування сегмента шляху (кирилиця в назвах дисциплін)."""
    return urllib.parse.quote(s, safe="")


D = "/disciplines/" + q("ООП")

# (крок, метод, шлях, тіло, очікуваний статус, запит навмисно некоректний за контрактом)
STEPS = [
    ("список порожній", "GET", "/disciplines", None, 200, False),
    ("створити дисципліну", "POST", "/disciplines", {"name": "ООП"}, 201, False),
    ("дублікат дисципліни", "POST", "/disciplines", {"name": " ооп "}, 409, False),
    ("порожня назва", "POST", "/disciplines", {"name": "   "}, 400, True),
    (
        "створити роботу",
        "POST",
        D + "/labs",
        {"number": 1, "title": "Класи", "deadline": "2026-11-25", "max_score": 10},
        201,
        False,
    ),
    ("дублікат номера", "POST", D + "/labs", {"number": 1, "title": "Інша"}, 409, False),
    (
        "неіснуюча дата",
        "POST",
        D + "/labs",
        {"number": 2, "title": "X", "deadline": "2026-13-01"},
        400,
        True,
    ),
    ("картка роботи", "GET", D + "/labs/1", None, 200, False),
    ("прибрати дедлайн", "PATCH", D + "/labs/1", {"deadline": None}, 200, False),
    ("здати", "POST", D + "/labs/1/transitions", {"status": "submitted"}, 200, False),
    (
        "недозволений перехід",
        "POST",
        D + "/labs/1/transitions",
        {"status": "in_progress"},
        409,
        False,
    ),
    (
        "бали понад максимум",
        "POST",
        D + "/labs/1/transitions",
        {"status": "defended", "score": 11},
        409,
        False,
    ),
    (
        "захистити",
        "POST",
        D + "/labs/1/transitions",
        {"status": "defended", "score": 8},
        200,
        False,
    ),
    ("максимум менший за бали", "PATCH", D + "/labs/1", {"max_score": 5}, 409, False),
    ("скасувати", "POST", D + "/labs/1/undo", None, 200, False),
    ("скасувати вдруге", "POST", D + "/labs/1/undo", None, 409, False),
    ("історія станів (ADD-004)", "GET", D + "/labs/1/history", None, 200, False),
    ("історія неіснуючої роботи", "GET", D + "/labs/9/history", None, 404, False),
    ("історія: номер не число", "GET", D + "/labs/abc/history", None, 400, True),
    ("номер не число", "GET", D + "/labs/abc", None, 400, True),
    ("неіснуюча робота", "GET", D + "/labs/9", None, 404, False),
    ("роботи дисципліни", "GET", "/labs?discipline=" + q("ООП"), None, 200, False),
    ("огляд", "GET", "/overview", None, 200, False),
    ("підсумок дисципліни", "GET", D + "/summary", None, 200, False),
    ("підсумки", "GET", "/summary", None, 200, False),
    ("неіснуюча дисципліна", "GET", "/disciplines/" + q("Фізика") + "/summary", None, 404, False),
    ("перейменувати", "PATCH", D, {"name": "ООП-2"}, 200, False),
    ("видалити без підтвердження", "DELETE", "/disciplines/" + q("ООП-2"), None, 409, False),
    (
        "некоректний confirm",
        "DELETE",
        "/disciplines/" + q("ООП-2") + "?confirm=maybe",
        None,
        400,
        True,
    ),
    (
        "видалити з підтвердженням",
        "DELETE",
        "/disciplines/" + q("ООП-2") + "?confirm=true",
        None,
        204,
        False,
    ),
    (
        "пошкоджений файл",
        "GET",
        "/disciplines",
        None,
        500,
        False,
    ),  # перед цим кроком файл даних псується
]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait(url: str, seconds: int) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except urllib.error.HTTPError:
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"не відповідає: {url}")


def call(base, method, path, body):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.headers


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="labtracker-live-"))
    data, log = tmp / "data.json", tmp / "labtracker.log"
    api_port, proxy_port = free_port(), free_port()
    env = dict(
        os.environ,
        LABTRACKER_DATA=str(data),
        LABTRACKER_LOG=str(log),
        LABTRACKER_TODAY="2026-11-20",
        LABTRACKER_PORT=str(api_port),
        PYTHONPATH=str(ROOT / "src"),
        PYTHONIOENCODING="utf-8",
    )
    api = subprocess.Popen(
        [sys.executable, "-m", "labtracker.api"],
        env=env,
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    prism = subprocess.Popen(
        "npx --yes @stoplight/prism-cli@5.12.0 proxy spec/api/openapi.yaml "
        f"http://127.0.0.1:{api_port} -h 127.0.0.1 -p {proxy_port}",
        cwd=ROOT,
        shell=True,
        stdout=open(tmp / "prism.log", "w", encoding="utf-8"),
        stderr=subprocess.STDOUT,
    )
    failures = 0
    try:
        wait(f"http://127.0.0.1:{api_port}/summary", 20)
        wait(f"http://127.0.0.1:{proxy_port}/summary", 240)
        base = f"http://127.0.0.1:{proxy_port}"
        for name, method, path, body, expected, bad_request in STEPS:
            if name == "пошкоджений файл":
                data.write_bytes(b"{not json")
            status, headers = call(base, method, path, body)
            violations = json.loads(headers.get("sl-violations") or "[]")
            on_response = [v for v in violations if v.get("location", ["?"])[0] == "response"]
            on_request = [v for v in violations if v.get("location", ["?"])[0] == "request"]
            problems = []
            if status != expected:
                problems.append(f"статус {status} ≠ {expected}")
            if on_response:
                problems.append(
                    "відповідь порушує контракт: "
                    + "; ".join(v.get("message", "?") for v in on_response)
                )
            if on_request and not bad_request:
                problems.append(
                    "запит порушує контракт: "
                    + "; ".join(v.get("message", "?") for v in on_request)
                )
            failures += bool(problems)
            mark = "PASS" if not problems else "FAIL"
            note = (
                " (запит навмисно некоректний — Prism це зафіксував)"
                if on_request and bad_request
                else ""
            )
            print(
                f"{mark} {method:6} {urllib.parse.unquote(path):48} -> {status}{note}"
                + ("" if not problems else "  " + " | ".join(problems))
            )
        print(
            f"\n{len(STEPS) - failures}/{len(STEPS)} PASS; "
            "порушень контракту у відповідях сервера: "
            f"{'немає' if not failures else 'є'}"
        )
        print(f"журнал сервера: {log}")
    finally:
        api.terminate()
        subprocess.run(
            f"taskkill /PID {prism.pid} /T /F", shell=True, capture_output=True
        ) if os.name == "nt" else prism.terminate()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
