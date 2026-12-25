"""Runs a learner's Collector configuration for real. The checks have no network, so a small server in here plays Phoenix's
part: the address http://phoenix:6006 in the configuration is swapped for the server's own."""
import contextlib
import gzip
import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml
from google.protobuf.json_format import MessageToDict
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

PHOENIX = "http://phoenix:6006"


def spans_in(batches: list) -> list:
    return [s for b in batches for rs in b.get("resourceSpans", []) for ss in rs.get("scopeSpans", []) for s in ss.get("spans", [])]


def file_spans(path: str = "traces.jsonl") -> list:
    """The spans the Collector's file exporter has written so far."""
    if not os.path.exists(path):
        return []
    whole = open(path).read().split("\n")[:-1]  # without what stands behind the last newline: a line that is still being written
    return spans_in([json.loads(line) for line in whole if line.strip()])


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        is_json = "json" in (self.headers.get("Content-Type") or "")
        self.server.batches.append(json.loads(body) if is_json else MessageToDict(ExportTraceServiceRequest.FromString(body)))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


class Sink(ThreadingHTTPServer):
    """What Phoenix would have received."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.batches: list = []
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def spans(self) -> list:
        return spans_in(self.batches)


def read_config(folder: str) -> dict:
    """The learner's collector.yaml. The checks work on a copy of the chapter's folder, so a path into /workspace/<folder> that is
    written in full becomes a short one. A file that is not YAML raises an error, and r.task() names the line."""
    here, conf = f"/workspace/{folder}/", yaml.safe_load(open("collector.yaml"))
    conf = conf if isinstance(conf, dict) else {}
    exporters = conf.get("exporters")
    for exporter in exporters.values() if isinstance(exporters, dict) else []:
        if isinstance(exporter, dict) and str(exporter.get("path", "")).startswith(here):
            exporter["path"] = "./" + exporter["path"][len(here):]
    return conf


@contextlib.contextmanager
def collector(conf: dict):
    """Starts otelcol-labbox with this configuration and gives (sink, process, log file); stops it at the end."""
    sink = Sink()
    exporters = conf.get("exporters")
    for exporter in exporters.values() if isinstance(exporters, dict) else []:
        if isinstance(exporter, dict) and str(exporter.get("endpoint", "")).rstrip("/") == PHOENIX:
            exporter["endpoint"] = f"http://127.0.0.1:{sink.server_port}"
    with open("check-collector.yaml", "w") as f:
        yaml.safe_dump(conf, f)
    if os.path.exists("traces.jsonl"):
        os.remove("traces.jsonl")
    with open("check-collector.log", "w") as log:
        process = subprocess.Popen(["otelcol-labbox", "--config", "check-collector.yaml"], stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(60):  # up to 15 seconds, on a busy machine
            text = open("check-collector.log").read()
            if process.poll() is not None or "Everything is ready" in text:
                break
            time.sleep(0.25)
        yield sink, process, "check-collector.log"
    finally:
        process.terminate()
        try:
            process.wait(15)
        except subprocess.TimeoutExpired:
            process.kill()
        sink.shutdown()


def wait_for(done, seconds: float = 15) -> None:
    """Waits until done() is true, at most so long."""
    end = time.time() + seconds
    while time.time() < end and not done():
        time.sleep(0.25)


def last_words(log: str) -> str:
    """Why the Collector stopped: the last line it wrote."""
    lines = [line.strip() for line in open(log) if line.strip()]
    return lines[-1][:240] if lines else "?"
