"""Запуск API: python -m labtracker.api (адреса 127.0.0.1, порт LABTRACKER_PORT або 8765)."""

import sys

from .. import config, journal
from ..service import Service
from ..storage import JsonStore
from .server import HOST, make_server


def main() -> int:
    """Запустити сервер API і обслуговувати запити до Ctrl+C.

    Returns:
        0 - сервер зупинено; 1 - некоректне LABTRACKER_TODAY (сервер не запускається).
    """
    try:
        config.today()
    except ValueError as e:  # REQ-NF-008: некоректне LABTRACKER_TODAY — помилка введення
        print(f"Некоректне значення LABTRACKER_TODAY: {e}", file=sys.stderr)
        return 1
    log = journal.configure()
    server = make_server(Service(JsonStore(config.data_path())), config.port())
    journal.log_event("server.started", host=HOST, port=server.server_address[1])
    print(f"Lab Tracker API: http://{HOST}:{server.server_address[1]}  (журнал: {log})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        journal.log_event("server.stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
