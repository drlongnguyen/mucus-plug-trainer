"""Shared set-up for the browser tests: the real app, its server, and Chrome."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get("TEST_PORT", 18790))  # another port lets two test runs go side by side
# 3D drawing: the Mac's own graphics by default; TEST_ANGLE=swiftshader draws in software, slower
ANGLE = ["--use-angle=" + os.environ.get("TEST_ANGLE", "metal"), "--enable-unsafe-swiftshader"]
URL = f"http://127.0.0.1:{PORT}/"
SHOTS = Path(sys.argv.pop(sys.argv.index("--shots") + 1)) if "--shots" in sys.argv else None
if SHOTS:
    sys.argv.remove("--shots")


class Browser(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(channel="chrome", args=ANGLE)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = Path(self.tmp.name) / "answers.jsonl"
        self.server = None
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.stop_server)  # runs even when setUp fails
        self.start_server()
        self.page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(self.page.close)
        self.errors, self.outside = [], []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", lambda m: self.errors.append(m.text) if m.type == "error" else None)
        self.page.on("request", lambda r: self.outside.append(r.url) if not r.url.startswith((URL, "data:", "blob:")) else None)
        self.open()

    def start_server(self):
        self.server = subprocess.Popen([sys.executable, str(ROOT / "app/server.py"), "--port", str(PORT), "--progress",
                                        str(self.file), "--no-open"], stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True)
        self.server.stdout.readline()

    def stop_server(self):
        if self.server:
            self.server.terminate()
            self.server.communicate()
            self.server = None

    def open(self):
        self.page.goto(URL)
        self.page.wait_for_selector("body[data-ready='true']", timeout=30000)

    def saved(self):
        return [json.loads(x) for x in self.file.read_text().splitlines()] if self.file.exists() else []

    def wait_saved(self, n):
        for _ in range(60):
            if len(self.saved()) == n:
                return self.saved()
            time.sleep(0.05)
        self.fail(f"expected {n} saved answers, found {len(self.saved())}")

    def shot(self, name):
        if SHOTS:
            SHOTS.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(SHOTS / f"{name}.png"))

    def tab(self, name):
        self.page.get_by_role("tab", name=name).click()
