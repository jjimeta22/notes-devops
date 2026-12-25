"""Notes API: a small service with health, metrics and structured JSON logs."""
import json
import logging
import os
import sys
import threading
import time
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from werkzeug.exceptions import HTTPException

STUDENT = os.getenv("STUDENT_ID", "unknown-student")
MAX_TITLE_LENGTH = 100

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request duration", ["method", "endpoint"])
# Start the 500 series at 0 so the alert also catches the very first error.
REQUESTS.labels("POST", "/notes", "500")


class JsonFormatter(logging.Formatter):
    """Turns every log record into one JSON line."""

    def format(self, record):
        entry = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "message": record.getMessage(),
            "student": STUDENT,
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def build_logger():
    logger = logging.getLogger("notes")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


log = build_logger()


def create_app():
    app = Flask(__name__)
    notes = {}  # kept in memory: data is lost on restart
    lock = threading.Lock()
    next_id = 1

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record_request(response):
        duration = time.perf_counter() - g.start
        # Use the route pattern, not the raw path, to keep the number of metric series small.
        endpoint = request.url_rule.rule if request.url_rule else "unmatched"
        if endpoint != "/metrics":
            REQUESTS.labels(request.method, endpoint, response.status_code).inc()
            LATENCY.labels(request.method, endpoint).observe(duration)
            log.info("request completed", extra={"fields": {
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": round(duration * 1000, 2),
            }})
        return response

    @app.errorhandler(Exception)
    def handle_error(error):
        if isinstance(error, HTTPException):
            log.warning(error.description, extra={"fields": {"path": request.path, "status": error.code}})
            return jsonify(error=error.description), error.code
        log.error("unhandled error", exc_info=error, extra={"fields": {"path": request.path}})
        return jsonify(error="internal server error"), 500

    def reject(message, status):
        log.warning(message, extra={"fields": {"path": request.path, "status": status}})
        return jsonify(error=message), status

    @app.get("/health")
    def health():
        return jsonify(status="ok", student=STUDENT, notes=len(notes))

    @app.get("/notes")
    def list_notes():
        with lock:
            return jsonify(list(notes.values()))

    @app.post("/notes")
    def create_note():
        nonlocal next_id
        data = request.get_json(silent=True)
        title = data.get("title") if isinstance(data, dict) else None
        if not isinstance(title, str) or not title.strip():
            return reject("title is required", 400)
        if len(title) > MAX_TITLE_LENGTH:
            return reject("title is too long", 400)
        # Deliberate failure, used to demonstrate error logs, metrics and alerts.
        if title == "crash":
            raise RuntimeError("simulated failure while saving a note")
        with lock:
            note = {"id": next_id, "title": title.strip(), "body": str(data.get("body", ""))}
            notes[next_id] = note
            next_id += 1
        log.info("note created", extra={"fields": {"note_id": note["id"]}})
        return jsonify(note), 201

    @app.delete("/notes/<int:note_id>")
    def delete_note(note_id):
        with lock:
            removed = notes.pop(note_id, None)
        if removed is None:
            return reject("note not found", 404)
        log.info("note deleted", extra={"fields": {"note_id": note_id}})
        return "", 204

    @app.get("/metrics")
    def metrics():
        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    return app


app = create_app()
