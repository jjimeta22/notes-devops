"""Send normal requests plus a few warnings and errors. Uses only the standard library."""
import json
import random
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            print(method, path, response.status)
    except urllib.error.HTTPError as error:
        print(method, path, error.code)


for i in range(100):
    call("GET", "/health")
    call("POST", "/notes", {"title": f"note {i}", "body": "demo"})
    call("GET", "/notes")
    if i % 10 == 0:
        call("POST", "/notes", {})                  # 400 -> warning
        call("DELETE", "/notes/99999")              # 404 -> warning
    if i % 25 == 0:
        call("POST", "/notes", {"title": "crash"})  # 500 -> error
    time.sleep(random.uniform(0.1, 0.4))
