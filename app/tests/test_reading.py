"""Checks the reading cases: every one complete, the published plugs in the right place, nothing that gives the answer away."""
import gzip
import io
import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SCANS = ROOT / "app/public/scans"
CASES = json.loads((ROOT / "app/tools/reading_cases.json").read_text())
PLUGS = {"LIDC-IDRI-0428": 17, "LIDC-IDRI-0441": 2, "LIDC-IDRI-0525": 1, "LIDC-IDRI-0717": 2, "LIDC-IDRI-0808": 6, "LIDC-IDRI-0814": 1}  # Sonoda 2025, table on the authors' page
LOBES = ["RUL", "RML", "RLL", "LUL", "LLL"]


class ReadingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = {c: json.loads((SCANS / c / "meta.json").read_text()) for c in CASES}

    def hu(self, case, k):
        m, b = self.meta[case], SCANS / case / "ct.bin"
        with b.open("rb") as f:
            f.seek(m["ct"][k])
            tone = np.asarray(Image.open(io.BytesIO(f.read(m["ct"][k + 1] - m["ct"][k]))).convert("L"))
        return np.interp(tone, [t for _, t in m["tones"]], [h for h, _ in m["tones"]])

    def lobes(self, case):
        x, y, z = self.meta[case]["size"]
        return np.frombuffer(gzip.decompress((SCANS / case / "lobes.gz").read_bytes()), np.uint8).reshape(z, y, x)

    def test_all_published_plugs_are_there_and_no_others(self):
        self.assertEqual(len(CASES), 14)
        for c, case in CASES.items():
            self.assertEqual(self.meta[c]["source"]["name"], case["patient"])
            self.assertEqual(len(self.meta[c]["key"]), PLUGS.get(case["patient"], 0), c)
        self.assertEqual(sum(len(m["key"]) for m in self.meta.values()), 29)

    def test_files_are_complete_and_light(self):
        for c, m in self.meta.items():
            self.assertEqual(m["role"], "read")
            self.assertEqual(len(m["ct"]), m["size"][2] + 1)
            self.assertEqual((SCANS / c / "ct.bin").stat().st_size, m["ct"][-1])
            self.assertLess(m["ct"][-1], 25_000_000, c)
            self.assertLess(max(m["spacing"]), 1.05, c)
            self.assertEqual(self.hu(c, m["size"][2] // 2).shape, (m["size"][1], m["size"][0]))

    def test_plugs_are_denser_than_lung_and_lie_in_it(self):
        for c, m in self.meta.items():
            if not m["key"]:
                continue
            lobes = self.lobes(c)
            for p in m["key"]:
                x, y, z = p["at"]
                hu = self.hu(c, z)
                here = [v for v in p["voxels"] if v[2] == z]
                self.assertGreater(np.mean([hu[b, a] for a, b, _ in here]), -650, (c, p["at"]))
                around = lobes[z, max(y - 8, 0):y + 9, max(x - 8, 0):x + 9]
                self.assertGreater(np.isin(around & 7, [LOBES.index(q) + 1 for q in p["lobes"]]).mean(), 0.8, (c, p["at"]))
                self.assertTrue(1 <= len(p["lobes"]) <= 2 and p["guess"])

    def test_the_2_cm_line_agrees_with_the_readers(self):
        """They left out the outer 2 cm; our line was computed without their marks."""
        for c, m in self.meta.items():
            if m["key"]:
                lobes = self.lobes(c)
                for p in m["key"]:
                    self.assertFalse(lobes[p["at"][2], p["at"][1], p["at"][0]] & 8, (c, p["at"], p["edge"]))

    def test_lungs_are_the_right_way_round(self):
        for c in CASES:
            lobes = self.lobes(c)[::4, ::4, ::4] & 7
            at = {n: np.argwhere(lobes == i + 1).mean(0) for i, n in enumerate(LOBES)}  # z up, y to the back, x to the patient's left
            self.assertLess(at["RLL"][2], at["LLL"][2], c)
            self.assertGreater(at["RUL"][0], at["RLL"][0], c)
            self.assertGreater(at["LLL"][1], at["LUL"][1], c)
            self.assertLess(at["RML"][1], at["RLL"][1], c)
            edge = self.lobes(c)[::4, ::4, ::4]
            self.assertTrue(0.25 < (edge[edge > 0] & 8 > 0).mean() < 0.8, c)

    def test_nothing_gives_the_answer_away(self):
        """The order says nothing, and the number of the scan is shown only after reading: the key is public."""
        code = (ROOT / "app/public/js/reading.js").read_text()
        self.assertEqual(code.count("source.name"), 1)
        self.assertGreater(code.index("source.name"), code.index("function showResult"))


if __name__ == "__main__":
    unittest.main()
