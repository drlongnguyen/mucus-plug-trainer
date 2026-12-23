import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "server.py"
PORT = 18765


def answer(i="a1", **k):
    return {**dict(id=i, t="2026-12-20T10:00:00Z", mode="name", seg="RB1", given="RB2", correct=False, scope="all"), **k}


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / "sub" / "answers.jsonl"
        self.p = self.start()
        for _ in range(100):
            try:
                self.get("/api/health")
                return
            except urllib.error.URLError:
                time.sleep(0.05)
        self.fail("server did not start")

    def tearDown(self):
        self.p.terminate()
        self.p.communicate()
        self.dir.cleanup()

    def start(self):
        return subprocess.Popen([sys.executable, str(SERVER), "--port", str(PORT), "--progress", str(self.file),
                                 "--no-open"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def req(self, path, body=None, ctype="application/json", host=None):
        r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=body, headers={"Content-Type": ctype})
        if host:
            r.add_header("Host", host)
        try:
            with urllib.request.urlopen(r, timeout=5) as x:
                return x.status, x.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def get(self, path):
        s, b = self.req(path)
        self.assertEqual(s, 200)
        return json.loads(b)

    def post(self, items, **k):
        return self.req("/api/answers", json.dumps(items).encode(), **k)

    def test_health(self):
        self.assertEqual(self.get("/api/health"), {"app": "mucus-plug-trainer"})

    def test_history_is_empty_before_the_first_answer(self):
        self.assertEqual(self.get("/api/answers"), {"answers": [], "skipped": 0})

    def test_saved_answers_come_back(self):
        s, b = self.post([answer("a1"), answer("a2", seg="LB1+2", correct=True, given="LB1+2")])
        self.assertEqual((s, json.loads(b)), (200, {"saved": 2}))
        self.assertEqual([a["seg"] for a in self.get("/api/answers")["answers"]], ["RB1", "LB1+2"])

    def test_the_same_answer_sent_twice_is_saved_once(self):
        self.post([answer("a1")])
        self.assertEqual(json.loads(self.post([answer("a1"), answer("a2")])[1]), {"saved": 1})
        self.assertEqual(len(self.get("/api/answers")["answers"]), 2)

    def test_damaged_lines_are_skipped_and_counted(self):
        self.post([answer("a1")])
        with self.file.open("a") as f:
            f.write('{"id": "broken", "t\n[1]\n')
            f.write('{"id": "cut off"')  # no line end, as after a crash
        self.assertEqual(json.loads(self.post([answer("a2")])[1]), {"saved": 1})
        got = self.get("/api/answers")
        self.assertEqual([a["id"] for a in got["answers"]], ["a1", "a2"])
        self.assertEqual(got["skipped"], 3)

    def test_invalid_answers_are_refused_and_not_written(self):
        bad = [answer(seg="RB11"), answer(mode="x"), answer(correct="yes"), answer(scope="x"), answer(i=""),
               answer(given=None), {"id": "a"}, 5]
        for b in bad:
            self.assertEqual(self.post([answer("ok"), b])[0], 400, b)
        self.assertEqual(self.req("/api/answers", b"{not json")[0], 400)
        self.assertEqual(self.post({"a": 1})[0], 400)
        self.assertFalse(self.file.exists())

    def test_ct_answers_name_their_scan(self):
        ct = answer("c1", mode="ct-find", scan="aeropath-4")
        self.assertEqual(self.post([ct, answer("a1")])[0], 200)
        self.assertEqual(self.get("/api/answers")["answers"][0]["scan"], "aeropath-4")
        for bad in (answer(mode="ct-find"), answer(scan="aeropath-4"), answer(mode="ct-name", scan="../x"), answer(mode="ct-name", scan=3)):
            self.assertEqual(self.post([bad])[0], 400, bad)

    def test_a_reading_is_kept_and_a_strange_one_refused(self):
        read = dict(id="r1", t="2026-12-23T10:00:00Z", mode="read", scan="read-03", seconds=600, of=6, found=3, extra=1, marks=[{"at": [1, 2, 3], "seg": "RB1"}, {"at": [4, 5, 6], "seg": ""}])
        self.assertEqual(self.post([read, answer("a1")])[0], 200)
        self.assertEqual(self.get("/api/answers")["answers"][0], read)
        for change in ({"found": 7}, {"scan": "../x"}, {"seconds": -1}, {"seconds": 1.5}, {"extra": True}, {"marks": [{"at": [1, 2], "seg": ""}]}, {"marks": [{"at": [1, 2, 3], "seg": "RB99"}]},
                       {"marks": "x"}, {"more": 1}):
            self.assertEqual(self.post([{**read, "id": "r2", **change}])[0], 400, change)

    def test_other_websites_cannot_write_answers(self):
        self.assertEqual(self.post([answer()], ctype="text/plain")[0], 415)
        self.assertEqual(self.post([answer()], host="evil.example")[0], 403)

    def test_files_outside_public_are_not_served(self):
        self.assertEqual(self.req("/../server.py")[0], 404)
        self.assertEqual(self.req("/%2e%2e/server.py")[0], 404)

    def test_many_files_can_be_asked_for_at_once(self):
        """40 requests arrive while the server is busy for a moment; none may be dropped."""
        os.kill(self.p.pid, signal.SIGSTOP)
        with ThreadPoolExecutor(40) as pool:
            waiting = [pool.submit(self.get, "/api/health") for _ in range(40)]
            time.sleep(0.5)
            os.kill(self.p.pid, signal.SIGCONT)
            failed = [type(w.exception()).__name__ for w in waiting if w.exception()]
        self.assertEqual(failed, [])

    def test_second_start_finds_the_running_app(self):
        p = self.start()
        out, _ = p.communicate(timeout=10)
        self.assertEqual(p.returncode, 0, out)
        self.assertIn("already running", out)
        self.get("/api/health")


if __name__ == "__main__":
    unittest.main()
