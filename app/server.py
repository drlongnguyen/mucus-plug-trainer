#!/usr/bin/env python3
"""Mucus Plug Trainer: serves the app on this Mac only and keeps quiz answers in a file.

Python standard library only. One answer per line in progress/answers.jsonl.
"""
import argparse
import json
import os
import re
import threading
import urllib.request
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = {"app": "mucus-plug-trainer"}
SEGMENTS = {f"RB{i}" for i in range(1, 11)} | {"LB1+2", "LB3", "LB4", "LB5", "LB6", "LB7+8", "LB9", "LB10"}
FIELDS = ("id", "t", "mode", "seg", "given", "correct", "scope")
MAX_BODY = 5_000_000


def valid_reading(a):
    """One reading of a whole scan: {id, t, mode: "read", scan, seconds, of, found, extra, marks: [{at: [x, y, z], seg}]}"""
    whole = lambda n, top: isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= top
    return (set(a) == {"id", "t", "mode", "scan", "seconds", "of", "found", "extra", "marks"}
            and isinstance(a["id"], str) and 0 < len(a["id"]) <= 80 and isinstance(a["t"], str) and 0 < len(a["t"]) <= 40
            and isinstance(a["scan"], str) and bool(re.fullmatch(r"[a-z0-9-]{1,40}", a["scan"]))
            and whole(a["seconds"], 10**7) and whole(a["of"], 999) and whole(a["found"], a["of"]) and whole(a["extra"], 999)
            and isinstance(a["marks"], list) and len(a["marks"]) <= 500
            and all(isinstance(m, dict) and set(m) == {"at", "seg"} and (m["seg"] == "" or m["seg"] in SEGMENTS)
                    and isinstance(m["at"], list) and len(m["at"]) == 3 and all(whole(v, 5000) for v in m["at"]) for m in a["marks"]))


def valid(a):
    if isinstance(a, dict) and a.get("mode") == "read":
        return valid_reading(a)
    on_ct = isinstance(a, dict) and a.get("mode") in ("ct-name", "ct-find")
    return (isinstance(a, dict) and set(a) == set(FIELDS) | ({"scan"} if on_ct else set())
            and (not on_ct or (isinstance(a["scan"], str) and bool(re.fullmatch(r"[a-z0-9-]{1,40}", a["scan"]))))
            and isinstance(a["id"], str) and 0 < len(a["id"]) <= 80
            and isinstance(a["t"], str) and 0 < len(a["t"]) <= 40
            and (on_ct or a["mode"] in ("name", "find")) and a["scope"] in ("all", "right", "left")
            and isinstance(a["seg"], str) and a["seg"] in SEGMENTS
            and isinstance(a["given"], str) and a["given"] in SEGMENTS
            and isinstance(a["correct"], bool))


class History:
    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()

    def read(self):
        answers, skipped = [], 0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    a = json.loads(line)
                except ValueError:
                    a = None
                if valid(a):
                    answers.append(a)
                else:
                    skipped += 1
        return {"answers": answers, "skipped": skipped}

    def add(self, items):
        with self.lock:
            seen = {a["id"] for a in self.read()["answers"]}
            new = []
            for a in items:
                if a["id"] not in seen:
                    seen.add(a["id"])
                    new.append(a)
            if new:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("ab+") as f:
                    if f.tell():
                        f.seek(-1, os.SEEK_END)
                        if f.read(1) != b"\n":  # last write was cut off
                            f.write(b"\n")
                    f.write("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in new).encode("utf8"))
                    f.flush()
                    os.fsync(f.fileno())
            return len(new)


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript",
                      ".glb": "model/gltf-binary"}

    def __init__(self, *a, history, **k):
        self.history = history
        super().__init__(*a, directory=str(HERE / "public"), **k)

    def reply(self, status, obj):
        body = json.dumps(obj).encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse requests that reach this server under another site's name."""
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost"):
            return True
        self.close_connection = True
        self.reply(403, {"error": "local use only"})
        return False

    def do_GET(self):
        if not self.local():
            return
        if self.path == "/api/health":
            self.reply(200, APP)
        elif self.path == "/api/answers":
            self.reply(200, self.history.read())
        else:
            super().do_GET()

    def do_POST(self):
        if not self.local():
            return
        self.close_connection = True
        if self.path != "/api/answers":
            return self.reply(404, {"error": "not found"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "JSON only"})
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 0 < size <= MAX_BODY:
                raise ValueError
            items = json.loads(self.rfile.read(size))
        except ValueError:
            return self.reply(400, {"error": "unreadable"})
        if not isinstance(items, list) or not all(valid(a) for a in items):
            return self.reply(400, {"error": "invalid answer"})
        try:
            self.reply(200, {"saved": self.history.add(items)})
        except OSError as e:
            self.reply(500, {"error": f"could not write progress file: {e.strerror}"})

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # the page asks for many files at once; the default of 5 drops some


def is_running(port):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
            return json.load(r) == APP
    except (OSError, ValueError):
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--progress", default=str(HERE.parent / "progress" / "answers.jsonl"))
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    server = None
    for port in range(a.port, a.port + 10):
        url = f"http://127.0.0.1:{port}/"
        if is_running(port):
            print(f"Mucus Plug Trainer is already running at {url}", flush=True)
            break
        try:
            server = Server(("127.0.0.1", port), partial(Handler, history=History(a.progress)))
            break
        except OSError:  # another program uses this port
            continue
    else:
        raise SystemExit("No free port found. Close other local servers and try again.")
    if server:
        print(f"Mucus Plug Trainer is running at {url}\nKeep this window open. Close it to stop the app.", flush=True)
    if not a.no_open:
        webbrowser.open(url)
    if server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
