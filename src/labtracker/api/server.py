"""HTTP-сервер API лише на 127.0.0.1 (REQ-NF-009). Заглушка етапу B: кожен запит — 501."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..service import Service

HOST = "127.0.0.1"


def make_server(service: Service, port: int) -> ThreadingHTTPServer:
    """Створити сервер на 127.0.0.1:port (port=0 — вільний порт) з маршрутами контракту."""

    class Handler(BaseHTTPRequestHandler):
        def _not_implemented(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))  # дочитати тіло, щоб не обривати з'єднання
            self.send_response(501)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_POST = do_PATCH = do_DELETE = _not_implemented

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer((HOST, port), Handler)
