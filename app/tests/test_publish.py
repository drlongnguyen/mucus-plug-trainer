"""The web page must contain every file the app loads, and nothing private. Runs publish.sh in a copy, without sending."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless((ROOT / "publish.sh").exists(), "only on the author's Mac")
class PublishTest(unittest.TestCase):
    def test_the_page_is_complete_and_private_files_stay_here(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "copy"
            run = lambda *a: subprocess.run(a, cwd=copy, check=True, capture_output=True, text=True).stdout
            subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(ROOT), str(copy)], check=True)
            shutil.copy(ROOT / "publish.sh", copy / "publish.sh")
            run("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "t", "--allow-empty")
            shutil.copytree(ROOT / "app/public/scans", copy / "app/public/scans")
            (copy / "app/public/scans/my-own-patient").mkdir()
            (copy / "app/public/scans/my-own-patient/ct.bin").write_text("private")
            run("./publish.sh", "test", "--no-push")
            page = set(run("git", "ls-tree", "-r", "--name-only", "public-pages").split("\n"))
            source = run("git", "ls-tree", "-r", "--name-only", "public-main")
        wanted = set(re.findall(r"'([a-z]+\.(?:gz|json|bin))'", (ROOT / "app/public/js/volume.js").read_text()))
        self.assertEqual(wanted, {"meta.json", "ct.bin", "airways.gz", "segments.gz", "lobes.gz"})
        named = re.findall(r"'(aeropath-\d+)'", (ROOT / "app/public/js/ct.js").read_text())
        cases = json.loads((ROOT / "app/tools/reading_cases.json").read_text())
        self.assertEqual((len(named), len(cases)), (2, 14))
        for scan in [*named, *cases]:
            for f in wanted - ({"airways.gz", "segments.gz"} if scan in cases else {"lobes.gz"}):
                self.assertIn(f"scans/{scan}/{f}", page)
        self.assertFalse([f for f in page if f.startswith("scans/") and f.split("/")[1] not in [*named, *cases]])
        self.assertIn("data/lungs.glb", page)
        self.assertIn("licences.txt", page)
        self.assertFalse([f for f in page if "my-own-patient" in f])
        for private in ("design.md", "plan.md", "reference.md", "publish.sh", "scans/"):
            self.assertNotIn(private, source)


if __name__ == "__main__":
    unittest.main()
