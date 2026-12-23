"""The reading cases in Chrome: the worked example, a reading with its result, and what is kept."""
import json
import unittest

from browser_base import ROOT, Browser

SCANS = ROOT / "app/public/scans"
CASES = json.loads((ROOT / "app/tools/reading_cases.json").read_text())
case_of = lambda patient: next(c for c, x in CASES.items() if x["patient"] == patient)
SIX, NONE = case_of("LIDC-IDRI-0808"), case_of("LIDC-IDRI-0345")  # a scan with six plugs, one without
AFTER = f"read-{int(NONE[-2:]) % 13 + 1:02d}"


class ReadingBrowser(Browser):
    def case(self, name):
        self.tab("CT")
        self.page.get_by_role("radio", name="Reading cases").check()
        self.page.locator(f"#ctcases [data-case={name}]").click()
        self.page.wait_for_selector(f"#ct[data-scan={name}]", timeout=60000)
        self.meta = json.loads((SCANS / name / "meta.json").read_text())

    def cross(self, v):
        """Move the cross with the three sliders. The axial one runs from top to base."""
        for plane, axis in (("axial", 2), ("coronal", 1), ("sagittal", 0)):
            n = self.meta["size"][axis] - 1
            self.page.locator(f"[data-plane={plane}] input[type=range]").fill(str(n - v[axis] if axis == 2 else v[axis]))

    def mark(self, v, segment=None):
        self.cross(v)
        self.page.locator("#readmark").click()
        if segment:
            self.page.locator("#readmarks select").last.select_option(segment)

    def text(self, where="#ctpanel"):
        return self.page.locator(where).inner_text()

    def test_the_example_leads_from_plug_to_plug(self):
        self.case("read-example")
        self.assertIn("Example: 17 mucus plugs", self.text())
        self.assertIn("Plug 1 of 17", self.text())
        self.assertIn("only estimated", self.text())
        first = self.page.locator("#ct").get_attribute("data-cross")
        self.page.get_by_role("button", name="Next plug").click()
        self.assertIn("Plug 2 of 17", self.text())
        self.assertNotEqual(first, self.page.locator("#ct").get_attribute("data-cross"))
        self.assertEqual([round(v) for v in json.loads(self.page.locator("#ct").get_attribute("data-cross"))], self.meta["key"][1]["at"])
        for i in range(15):
            self.page.get_by_role("button", name="Next plug").click()
        self.assertIn("Now read a case yourself", self.text())
        self.assertEqual(self.page.locator("#readdone").count(), 0)
        self.shot("40-example")
        self.assertEqual(self.errors, [])
        self.assertEqual(self.outside, [])

    def test_a_reading_is_compared_with_the_key_and_kept(self):
        self.case(SIX)
        page = self.page.content()
        self.assertNotIn("LIDC-IDRI-0", page)  # the key is public: the number is told afterwards
        self.assertNotIn("6 mucus plugs", page)
        key = self.meta["key"]
        self.mark(key[0]["at"], "RB1")
        self.mark([key[3]["at"][0] + 3, *key[3]["at"][1:]], "LB3")  # 1.5 mm beside it
        self.mark([140, 200, 120])
        self.assertEqual(self.page.locator("#readmarks li").count(), 3)
        self.assertEqual(self.page.locator("#ctlist button.plug").count(), 2)
        self.page.locator("#ctlist [data-id=RB6]").click()
        self.assertIn("Left: 15", self.text("#ctlist"))
        self.page.locator("#readdone").click()
        for part in ("You found 2 of 6", "1 of your marks is not in the key", "Your mark 3: not in the key", "Your score: 2 of 18 segments with a plug (group 1 to 2)", "1 of your marks have no segment", "LIDC-IDRI-0808"):
            self.assertIn(part, self.text())
        self.assertEqual(self.text().count("Missed:"), 4)
        self.page.locator("#readresult li", has_text="Missed").last.get_by_role("button", name="Go to").click()
        self.assertIn([round(v) for v in json.loads(self.page.locator("#ct").get_attribute("data-cross"))], [k["at"] for k in key])
        self.shot("41-result")
        saved = self.wait_saved(1)[0]
        self.assertEqual((saved["mode"], saved["scan"], saved["found"], saved["of"], saved["extra"], [m["seg"] for m in saved["marks"]]), ("read", SIX, 2, 6, 1, ["RB1", "LB3", ""]))
        self.assertIn("done", self.page.locator(f"#ctcases [data-case={SIX}]").get_attribute("class"))
        self.tab("Progress")
        self.assertIn("Plugs found: 2 of 6. Marks that are not in the key: 1.", self.text("#progress"))
        self.assertEqual(self.page.locator("#casechips .wrong").count(), 1)
        self.assertEqual(self.errors, [])

    def test_a_scan_without_plugs(self):
        self.case(NONE)
        self.assertIn("There may be none", self.text())
        self.page.locator("#readdone").click()
        self.assertIn("The readers of the study found no mucus plug on this scan", self.text())
        self.assertIn("None of your marks is wrong", self.text())
        self.assertIn("Your score: 0 of 18", self.text())
        self.page.get_by_role("button", name="Next case").click()
        self.page.wait_for_selector(f"#ct[data-scan={AFTER}]", timeout=60000)
        self.assertIn(f"Case {int(AFTER[-2:])}", self.text())

    def test_an_unfinished_reading_survives_and_marks_can_be_deleted(self):
        self.case(SIX)
        self.mark(self.meta["key"][1]["at"], "RB1")
        self.mark(self.meta["key"][1]["at"])
        self.assertIn("There is a mark here already", self.text())
        self.mark([2, 2, 100])
        self.assertIn("outside the lungs", self.text())
        self.open()
        self.case(SIX)
        self.assertEqual(self.page.locator("#readmarks select").first.input_value(), "RB1")
        self.page.locator(f"#ctcases [data-case={NONE}]").click()  # and another case has its own marks
        self.page.wait_for_selector(f"#ct[data-scan={NONE}]", timeout=60000)
        self.assertEqual(self.page.locator("#readmarks li").count(), 0)
        self.case(SIX)
        self.page.get_by_role("button", name="Delete mark 1").click()
        self.assertEqual(self.page.locator("#readmarks li").count(), 0)

    def test_the_other_scans_are_untouched(self):
        self.case(NONE)
        self.page.locator("#rim").check()
        self.page.get_by_role("radio", name="Tour scan").check()
        self.page.wait_for_selector("#ct[data-scan=aeropath-4]", timeout=60000)
        self.assertFalse(self.page.locator("#ctcases").is_visible())
        self.assertTrue(self.page.locator("#ctmodes").is_visible())
        self.assertFalse(self.page.locator("#rim").is_visible())
        self.assertTrue(self.page.get_by_label("Show airways").is_visible())
        self.assertIn("AeroPath", self.text("#ctsource"))
        self.page.get_by_role("radio", name="Tour", exact=True).check()
        self.assertEqual(self.page.locator("#ctlist button:enabled").count(), 18)
        self.assertEqual(self.errors, [])

    def test_the_2_cm_line_and_a_phone(self):
        self.case(NONE)
        self.page.wait_for_timeout(300)
        yellow = lambda: self.page.evaluate("""() => { const c = document.querySelector('[data-plane=axial] canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
            let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 150 && d[i] - d[i + 2] > 60) n++; return n; }""")
        before = yellow()
        self.page.locator("#rim").check()
        self.page.wait_for_timeout(400)
        self.assertGreater(yellow(), before + 300)
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 390)
        self.page.locator("#ctcases").scroll_into_view_if_needed()
        self.shot("42-phone")


if __name__ == "__main__":
    unittest.main()
