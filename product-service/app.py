import json
import os
from datetime import datetime, timezone
from threading import Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVICE_NAME = os.getenv("SERVICE_NAME", "product-service")
PORT = int(os.getenv("PORT", "3002"))
LOG_FILE_PATH = "/var/log/app/app.log"

metrics_lock = Lock()
request_counters = {}


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_log_dir() -> None:
    os.makedirs(os.path.dirname(LOG_FILE_PATH), exist_ok=True)


def write_log(level: str, message: str) -> None:
    entry = {
        "level": level,
        "message": message,
        "timestamp": iso_now(),
    }
    with open(LOG_FILE_PATH, "a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(entry) + "\n")


def increment_counter(method: str, path: str) -> None:
    key = (method, path)
    with metrics_lock:
        request_counters[key] = request_counters.get(key, 0) + 1


def build_metrics() -> str:
    lines = [
        "# HELP http_requests_total The total number of HTTP requests.",
        "# TYPE http_requests_total counter",
    ]
    with metrics_lock:
        items = sorted(request_counters.items(), key=lambda item: item[0])
    for (method, path), value in items:
        lines.append(f'http_requests_total{{method="{method}",path="{path}"}} {value}')
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        increment_counter("GET", self.path)

        if self.path == "/health":
            write_log("info", "Health check requested")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"ok")
            return

        if self.path == "/metrics":
            body = build_metrics().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        write_log("info", f"Request received for path: {self.path}")
        payload = json.dumps(
            {
                "service": SERVICE_NAME,
                "message": "hello",
                "path": self.path,
                "timestamp": iso_now(),
            }
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    ensure_log_dir()
    write_log("info", f"Starting {SERVICE_NAME} on port {PORT}")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
