import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError, HTTPError
from urllib.request import urlopen

TARGET_METRICS_URL = os.getenv("TARGET_METRICS_URL", "http://user-service:3001/metrics")
SERVICE_NAME = os.getenv("SERVICE_NAME", "unknown-service")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
PORT = int(os.getenv("PORT", "9100"))
SCRAPE_INTERVAL_SECONDS = int(os.getenv("SCRAPE_INTERVAL_SECONDS", "15"))

METRIC_LINE_REGEX = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})?(\s+.+)$")

state_lock = threading.Lock()
latest_metrics = "# no metrics scraped yet\n"
last_error = ""


def add_labels_to_metric_line(line: str) -> str:
    match = METRIC_LINE_REGEX.match(line)
    if not match:
        return line

    metric_name, existing_labels, remainder = match.groups()
    sidecar_labels = f'service_name="{SERVICE_NAME}",environment="{ENVIRONMENT}"'

    if existing_labels:
        inner = existing_labels[1:-1].strip()
        combined = f"{inner},{sidecar_labels}" if inner else sidecar_labels
    else:
        combined = sidecar_labels

    return f"{metric_name}{{{combined}}}{remainder}"


def enrich_metrics(raw_metrics: str) -> str:
    output_lines = []
    for line in raw_metrics.splitlines():
        stripped = line.strip()
        if not stripped:
            output_lines.append("")
            continue
        if stripped.startswith("#"):
            output_lines.append(stripped)
            continue
        output_lines.append(add_labels_to_metric_line(stripped))
    return "\n".join(output_lines) + "\n"


def scrape_forever() -> None:
    global latest_metrics, last_error

    while True:
        try:
            with urlopen(TARGET_METRICS_URL, timeout=5) as response:
                body = response.read().decode("utf-8")
                enriched = enrich_metrics(body)
                with state_lock:
                    latest_metrics = enriched
                    last_error = ""
        except (URLError, HTTPError, TimeoutError, ValueError) as error:
            with state_lock:
                last_error = str(error)
        except Exception as unknown_error:
            with state_lock:
                last_error = str(unknown_error)

        time.sleep(SCRAPE_INTERVAL_SECONDS)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            with state_lock:
                body = ("ok" if not last_error else f"ok:{last_error}").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/metrics":
            with state_lock:
                body = latest_metrics.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    scraper = threading.Thread(target=scrape_forever, daemon=True)
    scraper.start()

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
