"""
The simulator's web server without its random game: the test decides what is sent, and when.

    with MockServer() as server:
        server.agg.on_run_start(PLAYERS, ascension=0)
        server.publish()                  # send the current stats
        server.get("/stats")              # -> (status, content type, body)
        with server.events() as events:
            next(events)                  # -> the next snapshot, as a dict
"""
import json
import sys
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from simulator import Latest, make_handler  # noqa: E402
from stats import Aggregator  # noqa: E402

TIMEOUT = 5  # seconds: a test that waits for a missing event fails instead of hanging


class MockServer:
    def __enter__(self):
        self.agg, self.latest = Aggregator(source="mock"), Latest()
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.latest))  # port 0: any free port
        self.http.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        self.thread = threading.Thread(target=self.http.serve_forever, kwargs=dict(poll_interval=0.01), daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()

    def publish(self):
        self.latest.set(json.dumps(self.agg.snapshot()))

    def get(self, path):
        try:
            response = urllib.request.urlopen(self.url + path, timeout=TIMEOUT)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, response.headers["Content-Type"], response.read().decode()

    @contextmanager
    def events(self):
        with urllib.request.urlopen(self.url + "/events", timeout=TIMEOUT) as response:
            yield (json.loads(line[len(b"data: "):]) for line in response if line.startswith(b"data: "))
