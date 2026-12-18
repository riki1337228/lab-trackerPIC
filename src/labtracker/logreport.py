"""Звіт по журналу дій (ADD-002, REQ-NF-011). Запуск: python -m labtracker.logreport [файл]."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import config


def summarize(path: Path) -> dict:
    """Порахувати записи журналу JSON Lines.

    Рядки, що не є JSON-об'єктом з полем event, не зупиняють розбір, а рахуються як пошкоджені.

    Returns:
        Словник з ключами events, levels, http_status, rejected_codes (лічильники), errors
        (записи рівня ERROR), corrupted і total.
    """
    events, levels, http, rejected = Counter(), Counter(), Counter(), Counter()
    errors, corrupted, total = [], 0, 0
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            corrupted += 1
            continue
        if not isinstance(row, dict) or "event" not in row:
            corrupted += 1
            continue
        total += 1
        events[row["event"]] += 1
        levels[row.get("level", "?")] += 1
        if row["event"] == "http.request" and "status" in row:
            http[row["status"]] += 1
        if row["event"] == "request.rejected":
            rejected[row.get("code")] += 1
        if row.get("level") == "ERROR":
            errors.append(row)
    return {
        "events": dict(events),
        "levels": dict(levels),
        "http_status": dict(http),
        "rejected_codes": dict(rejected),
        "errors": errors,
        "corrupted": corrupted,
        "total": total,
    }


def _section(title: str, counter: dict) -> list[str]:
    lines = [title]
    for key, n in sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        lines.append(f"  {key}: {n}")
    return lines if counter else lines + ["  —"]


def main(argv: list[str] | None = None) -> int:
    """Надрукувати звіт по журналу.

    Args:
        argv: [файл журналу]; без аргументів - файл із LABTRACKER_LOG або типовий.

    Returns:
        0 - звіт надруковано; 1 - файлу журналу немає.
    """
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else config.log_path()
    if not path.exists():
        print(f"Журнал не знайдено: {path}")
        return 1
    s = summarize(path)
    out = [f"Журнал: {path}", f"Записів: {s['total']}", f"Пошкоджених рядків: {s['corrupted']}"]
    out += _section("Події:", s["events"]) + _section("Рівні:", s["levels"])
    out += _section("Відповіді API за кодами стану:", s["http_status"]) + _section(
        "Відхилені дії за кодами:", s["rejected_codes"]
    )
    if s["errors"]:
        out.append(f"Події рівня ERROR: {len(s['errors'])}")
        out += [f"  {e.get('ts', '?')} {e['event']}" for e in s["errors"]]
    else:
        out.append("Подій рівня ERROR немає")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
