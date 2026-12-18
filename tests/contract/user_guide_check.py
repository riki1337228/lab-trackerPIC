"""Перевірка посібника користувача на справжньому сервері (ЛР 6, крок 10).

Скрипт бере команди з `docs/user-guide.md` дослівно і виконує їх у Windows PowerShell 5.1:
блоки ```powershell, а також GET-запити з таблиць розділу. Сервер запускається на вільному
порту з тимчасовими даними й `LABTRACKER_TODAY=2026-12-18`, як у посібнику. Кожен рядок
виконується окремою командою з `Out-Default`, як у консолі. Потім кожен непорожній рядок
очікуваного виводу (блоки ``` без мови) шукається у фактичному виводі; пробіли нормалізуються.

Запуск (лише Windows): .venv\\Scripts\\python tests/contract/user_guide_check.py
"""

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs" / "user-guide.md"


def free_port() -> int:
    """Вільний TCP-порт на 127.0.0.1."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def norm(line: str) -> str:
    """Рядок без крайніх пробілів і з одиничними пробілами всередині."""
    return " ".join(line.split())


def build_script(text: str, port: int) -> tuple[str, list[str]]:
    """Скрипт PowerShell з команд посібника і список очікуваних рядків виводу."""
    lines, expected = [], []
    sections = re.split(r"^## ", text, flags=re.M)
    first_ps = True
    for sec in sections:
        for lang, body in re.findall(r"```(\w*)\n(.*?)```", sec, re.S):
            if lang == "powershell":
                if first_ps:  # блок запуску сервера: сервер запускає сам скрипт
                    first_ps = False
                    continue
                if "function Send-Api" in body:  # визначення функцій - одним блоком
                    lines.append(body)
                else:
                    for cmd in body.strip().splitlines():
                        lines.append(f"Invoke-Expression @'\n{cmd}\n'@ | Out-Default")
            elif lang == "":
                expected += [norm(x) for x in body.splitlines() if x.strip()]
        for cmd in re.findall(r"`(Send-Api GET [^`]+)`", sec):
            lines.append(f"Invoke-Expression @'\n{cmd}\n'@ | Out-Default")
    script = "\n".join(lines).replace("http://127.0.0.1:8765", f"http://127.0.0.1:{port}")
    return script, expected


def main() -> int:
    """Запустити сервер, виконати посібник, порівняти вивід."""
    if os.name != "nt":
        print("Перевірка призначена для Windows PowerShell 5.1")
        return 2
    port = free_port()
    tmp = Path(tempfile.mkdtemp(prefix="lt-guide-"))
    script, expected = build_script(GUIDE.read_text(encoding="utf-8"), port)
    ps1 = tmp / "guide.ps1"
    ps1.write_text(script, encoding="utf-8-sig")  # PowerShell 5.1 без BOM читає ANSI
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT / "src"),
        LABTRACKER_DATA=str(tmp / "data.json"),
        LABTRACKER_LOG=str(tmp / "labtracker.log"),
        LABTRACKER_TODAY="2026-12-18",
        LABTRACKER_PORT=str(port),
    )
    server = subprocess.Popen([sys.executable, "-m", "labtracker.api"], env=env, cwd=ROOT)
    try:
        time.sleep(1.5)
        run = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"[Console]::OutputEncoding=[Text.Encoding]::UTF8; & '{ps1}'",
            ],
            capture_output=True,
            timeout=300,
        )
    finally:
        server.terminate()
        server.wait(10)
    actual = run.stdout.decode("utf-8", errors="replace")
    (tmp / "actual.txt").write_text(actual, encoding="utf-8")
    got = {norm(x) for x in actual.splitlines() if x.strip()}
    missing = [x for x in expected if x not in got]
    errors = [x for x in run.stderr.decode("utf-8", errors="replace").splitlines() if x.strip()]
    print(f"Команд виконано: {script.count('Out-Default')} (+ блок функцій)")
    print(f"Очікуваних рядків виводу: {len(expected)}, знайдено: {len(expected) - len(missing)}")
    for x in missing:
        print("  не знайдено:", x)
    if errors:
        print("Помилки PowerShell:")
        for x in errors[:20]:
            print("  ", x)
    print(f"Фактичний вивід: {tmp / 'actual.txt'}")
    return 1 if missing or errors else 0


if __name__ == "__main__":
    sys.exit(main())
