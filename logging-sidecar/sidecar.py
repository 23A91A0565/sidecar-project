import json
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

SERVICE_NAME = os.getenv("SERVICE_NAME", "unknown-service")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
LOG_FILE_PATH = os.getenv("LOG_FILE_PATH", "/var/log/app/app.log")
LOG_AGGREGATOR_URL = os.getenv("LOG_AGGREGATOR_URL", "http://log-aggregator:8080/logs")
HEALTH_PORT = int(os.getenv("HEALTH_PORT", "9200"))
POLL_INTERVAL_SECONDS = float(os.getenv("POLL_INTERVAL_SECONDS", "1"))

state_lock = threading.Lock()
forwarded_count = 0
last_success_timestamp = None
last_error = ""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def set_error(message: str) -> None:
    global last_error
    with state_lock:
        last_error = message


def mark_success() -> None:
    global last_success_timestamp, last_error
    with state_lock:
        last_success_timestamp = now_iso()
        last_error = ""


def increment_forwarded() -> None:
    global forwarded_count
    with state_lock:
        forwarded_count += 1


def post_log(log_entry: dict) -> None:
    data = json.dumps(log_entry).encode("utf-8")
    request = Request(
        LOG_AGGREGATOR_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        if response.status < 200 or response.status >= 300:
            raise RuntimeError(f"Unexpected status code from aggregator: {response.status}")


def enrich_and_forward(line: str) -> None:
    parsed = json.loads(line)
    if not isinstance(parsed, dict):
        raise ValueError("Log line is not a JSON object")

    enriched = {
        "level": parsed.get("level", "info"),
        "message": parsed.get("message", ""),
        "timestamp": parsed.get("timestamp", now_iso()),
        "service_name": SERVICE_NAME,
        "environment": ENVIRONMENT,
    }
    post_log(enriched)
    increment_forwarded()
    mark_success()


def tail_logs_forever() -> None:
    while True:
        if not os.path.exists(LOG_FILE_PATH):
            set_error(f"Waiting for log file: {LOG_FILE_PATH}")
            time.sleep(POLL_INTERVAL_SECONDS)
            continue

        try:
            with open(LOG_FILE_PATH, "r", encoding="utf-8") as source:
                source.seek(0, os.SEEK_END)
                while True:
                    line = source.readline()
                    if not line:
                        time.sleep(POLL_INTERVAL_SECONDS)
                        continue

                    line = line.strip()
                    if not line:
                        continue

                    try:
                        enrich_and_forward(line)
                    except (json.JSONDecodeError, ValueError) as parse_error:
                        set_error(f"Parse error: {parse_error}")
                    except (URLError, HTTPError, RuntimeError) as send_error:
                        set_error(f"Send error: {send_error}")
                    except Exception as unknown_error:
                        set_error(f"Unexpected error: {unknown_error}")
        except Exception as file_error:
            set_error(f"File read error: {file_error}")
            time.sleep(POLL_INTERVAL_SECONDS)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_response(404)
            self.end_headers()
            return

        with state_lock:
            payload = {
                "status": "ok",
                "service_name": SERVICE_NAME,
                "forwarded_count": forwarded_count,
                "last_success_timestamp": last_success_timestamp,
                "last_error": last_error,
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    tailer = threading.Thread(target=tail_logs_forever, daemon=True)
    tailer.start()

    server = ThreadingHTTPServer(("0.0.0.0", HEALTH_PORT), HealthHandler)
    server.serve_forever()


if __name__ == "__main__":
    main()
