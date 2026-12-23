"""Drives the CT screen in Chrome with the real scans. Run like test_browser.py."""
import json
import unittest

from browser_base import ROOT, Browser

SCANS = ROOT / "app/public/scans"


class CtTest(Browser):
    def pretend_checked(self, confirmed=None):
        """The shipped scans may still be unchecked; the locked modes are tested as if a reader had signed."""
        def serve(route):
            meta = json.loads((SCANS / route.request.url.split("/scans/")[1]).read_text())
            route.fulfill(json={**meta, "check": {"by": "Dr Test", "date": "2027-01-01",
                                                  "confirmed": confirmed or [s["id"] for s in meta["segments"]]}})
        self.page.route("**/scans/*/meta.json", serve)

    def pretend_unchecked(self):
        def serve(route):
            meta = json.loads((SCANS / route.request.url.split("/scans/")[1]).read_text())
            route.fulfill(json={**meta, "check": None})
        self.page.route("**/scans/*/meta.json", serve)

    def ct(self, scan="Tour scan", mode=None):
        self.tab("CT")
        self.page.get_by_role("radio", name=scan).check()
        self.page.wait_for_selector(f"#ct[data-scan='aeropath-{4 if scan == 'Tour scan' else 7}']", timeout=60000)
        self.page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")  # first picture drawn
        self.meta = json.loads((SCANS / self.page.locator("#ct").get_attribute("data-scan") / "meta.json").read_text())
        if mode:
            self.page.get_by_role("radio", name=mode, exact=True).check()

    def seg(self, s):
        return next(x for x in self.meta["segments"] if x["id"] == s)

    def cross(self):
        return json.loads(self.page.locator("#ct").get_attribute("data-cross"))

    def click_voxel(self, v):
        """Scroll the axial view to the slice and click the voxel, as a person would (zoom 1, not panned)."""
        self.page.locator("[data-plane=axial] input[type=range]").fill(str(self.meta["size"][2] - 1 - v[2]))  # the slider runs from top to base
        box, n, sp = self.page.locator("[data-plane=axial] canvas").bounding_box(), self.meta["size"], self.meta["spacing"]
        s = min(box["width"] / (n[0] * sp[0]), box["height"] / (n[1] * sp[1]))
        self.page.mouse.click(box["x"] + box["width"] / 2 + (v[0] - n[0] / 2) * sp[0] * s,
                              box["y"] + box["height"] / 2 + (v[1] - n[1] / 2) * sp[1] * s)

    def test_sliders_run_from_top_to_base_front_to_back_and_right_to_left(self):
        """As in the horizontal cut of Explore and in CT viewers. Voxels: x to the patient's left, y to the back, z to the head."""
        self.ct()
        n = self.meta["size"]
        for plane, axis, ends, first, last in (("axial", 2, ["Top", "Base"], n[2] - 1, 0), ("coronal", 1, ["Front", "Back"], 0, n[1] - 1), ("sagittal", 0, ["Right", "Left"], 0, n[0] - 1)):
            slider = self.page.locator(f"[data-plane={plane}] input[type=range]")
            self.assertEqual(self.page.locator(f"[data-plane={plane}] .level span").all_inner_texts(), ends)
            slider.fill("0")
            self.assertEqual(self.cross()[axis], first, plane)
            slider.fill(slider.get_attribute("max"))
            self.assertEqual(self.cross()[axis], last, plane)
        axial = self.page.locator("[data-plane=axial] input[type=range]")
        axial.fill("100")
        z = self.cross()[2]
        for key, step in (("ArrowUp", 1), ("ArrowDown", -1), ("ArrowRight", -1), ("ArrowLeft", 1)):
            axial.press(key)
            self.assertEqual(self.cross()[2], z + step, key)
            axial.fill("100")
        self.page.locator("[data-plane=axial] canvas").hover()
        self.page.mouse.wheel(0, 120)  # down the wheel: towards the base, the slider goes the same way
        self.page.wait_for_timeout(150)
        self.assertGreater(int(axial.input_value()), 100)

    def test_scrolling_and_clicking_move_the_cross_in_all_views(self):
        self.ct()
        self.click_voxel([150, 120, 200])
        self.assertLess(max(abs(a - b) for a, b in zip(self.cross(), [150, 120, 200])), 1.5)
        self.page.locator("[data-plane=axial] canvas").hover()
        self.page.mouse.wheel(0, 120)
        self.page.wait_for_timeout(100)
        self.assertLess(self.cross()[2], 200)  # down the wheel: towards the feet
        self.assertEqual(self.page.locator("[data-plane=sagittal] input").input_value(), str(round(self.cross()[0])))
        self.assertEqual(self.errors, [])
        self.assertEqual(self.outside, [])
        self.shot("ct-1-scroll")

    def test_an_unchecked_scan_shows_no_names_and_cannot_be_scored(self):
        self.pretend_unchecked()
        self.ct()
        for mode in ("Tour", "Find", "Name"):
            self.assertTrue(self.page.get_by_role("radio", name=mode, exact=True).is_disabled(), mode)
        text = self.page.locator("#ct").inner_text()
        self.assertIn("not been checked by a radiologist", text)
        self.assertNotIn("RB", text)
        self.page.get_by_label("Show airways").check()
        self.shot("ct-2-unchecked")

    def test_tour_walks_from_the_carina_into_the_segment(self):
        self.pretend_checked()
        self.ct(mode="Tour")
        self.page.locator("#ctlist [data-id='RB6']").click()
        steps = self.seg("RB6")["steps"]
        self.assertIn(f"Step 1 of {len(steps)}", self.page.locator("#ctpanel").inner_text())
        self.assertIn("Trachea", self.page.locator("#ctpanel").inner_text())
        for _ in steps[1:]:
            self.page.get_by_role("button", name="Next step").click()
        text = self.page.locator("#ctpanel").inner_text()
        self.assertIn("RB6 superior", text)
        self.assertRegex(text, "ring|tube|oval")
        end = self.seg("RB6")["path"][steps[-1]["i"]]
        self.assertLess(max(abs(a - b) for a, b in zip(self.cross(), end)), 1)
        self.assertTrue(self.page.get_by_role("button", name="Next step").is_disabled())
        self.shot("ct-3-tour")

    def test_tour_is_not_offered_on_the_test_scan(self):
        self.pretend_checked()
        self.ct("Test scan")
        self.assertTrue(self.page.get_by_role("radio", name="Tour", exact=True).is_disabled())

    def test_find_counts_only_a_pressed_answer_on_a_segment(self):
        self.pretend_checked()
        self.ct("Test scan", "Find")
        ask = self.page.locator("#ctpanel").get_attribute("data-ask")
        button = self.page.get_by_role("button", name="This is it")
        trunk = next(x for x in self.seg("RB1")["steps"] if x["name"] == "right_main")
        self.click_voxel([round(v) for v in self.seg("RB1")["path"][trunk["i"]]])
        button.click()
        self.assertIn("further out", self.page.locator("#ctfeedback").inner_text())
        self.click_voxel([60, 60, 300])
        button.click()
        self.assertIn("No airway", self.page.locator("#ctfeedback").inner_text())
        # dragging pans, scrolling scrolls, a click only places the cross
        box = self.page.locator("[data-plane=axial] canvas").bounding_box()
        self.page.mouse.move(box["x"] + 200, box["y"] + 200)
        self.page.mouse.down()
        self.page.mouse.move(box["x"] + 260, box["y"] + 240, steps=5)
        self.page.mouse.up()
        self.page.mouse.wheel(0, 200)
        self.page.wait_for_timeout(200)
        self.assertEqual(self.saved(), [])
        self.page.get_by_role("button", name="Reset view").click()
        self.click_voxel(self.seg(ask)["points"][0])
        button.click()
        a = self.wait_saved(1)[0]
        self.assertEqual((a["mode"], a["seg"], a["given"], a["correct"], a["scan"]), ("ct-find", ask, ask, True, "aeropath-7"))
        self.assertIn("Right", self.page.locator("#ctfeedback").inner_text())
        self.shot("ct-4-find-right")
        self.page.get_by_role("button", name="Next question").click()
        ask = self.page.locator("#ctpanel").get_attribute("data-ask")
        other = "LB6" if ask != "LB6" else "RB6"
        self.click_voxel(self.seg(other)["points"][0])
        button.click()
        self.assertEqual(self.wait_saved(2)[1]["given"], other)
        self.assertIn("You marked " + other, self.page.locator("#ctfeedback").inner_text())
        self.shot("ct-5-find-wrong")
        self.tab("Progress")
        self.page.get_by_text("1 of 18").wait_for(timeout=5000)

    def test_name_the_marked_airway(self):
        self.pretend_checked()
        self.ct("Test scan", "Name")
        ask = self.page.locator("#ctpanel").get_attribute("data-ask")
        self.assertNotIn(ask, self.page.locator("#ctquestion").inner_text())
        self.shot("ct-6-name")
        self.page.locator(f"#ctpanel [data-id='{ask}']").click()
        self.assertEqual([(a["mode"], a["correct"]) for a in self.wait_saved(1)], [("ct-name", True)])

    def test_outline_is_off_while_finding_until_answered(self):
        self.pretend_checked()
        self.ct("Test scan", "Find")
        self.assertFalse(self.page.get_by_label("Show airways").is_checked())

    def seed_one(self):
        self.file.write_text(json.dumps(dict(id="a", t="2026-12-20T10:00:00Z", mode="name", seg="RB4", given="RB4", correct=True, scope="all")) + "\n")
        self.open()

    def yellow(self):
        """How many pixels of the axial picture have the highlight colour."""
        self.page.wait_for_timeout(150)
        return self.page.evaluate("""() => { const c = document.querySelector('[data-plane=axial] canvas');
            const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;
            for (let i = 0; i < d.length; i += 4) if (d[i] > 170 && d[i + 1] > 130 && d[i + 2] < 110) n++; return n; }""")

    def test_the_colour_can_be_switched_off_in_the_tour(self):
        self.pretend_checked()
        self.ct(mode="Tour")
        self.page.locator("#ctlist [data-id='RB4']").click()
        for _ in range(4):
            self.page.get_by_role("button", name="Next step").click()
        on = self.yellow()
        self.page.get_by_label("Show airways").uncheck()
        self.assertLess(self.yellow(), on * 0.8)
        self.page.get_by_label("Show airways").check()
        self.shot("ct-9-tour-outline")

    def test_segments_are_coloured_and_named_at_the_cross(self):
        self.ct()
        box = self.page.get_by_label("Show segments")
        box.check()
        n = self.seg("RB6")["points"][-1]
        self.click_voxel(n)
        self.assertIn("RS6 superior", self.page.locator("#here").inner_text())
        self.assertIn("estimated", self.page.locator("#here").inner_text())
        self.shot("ct-10-segments")
        box.uncheck()
        self.assertFalse(self.page.locator("#here").is_visible())

    def test_segments_are_locked_during_a_question_and_on_the_test_scan(self):
        self.ct()
        self.page.get_by_label("Show segments").check()
        self.page.get_by_role("radio", name="Find", exact=True).check()
        self.assertTrue(self.page.get_by_label("Show segments").is_disabled())
        self.assertFalse(self.page.locator("#here").is_visible())
        self.ct("Test scan")
        self.assertTrue(self.page.get_by_label("Show segments").is_disabled())
        self.page.get_by_role("radio", name="Find", exact=True).check()
        ask = self.page.locator("#ctpanel").get_attribute("data-ask")
        self.assertNotIn(ask, ("RB9", "RB10"))
        self.click_voxel(self.seg(ask)["points"][0])
        self.page.get_by_role("button", name="This is it").click()
        self.assertTrue(self.page.get_by_label("Show segments").is_enabled())
        self.page.get_by_role("button", name="Next question").click()
        self.assertTrue(self.page.get_by_label("Show segments").is_disabled())

    def test_the_tour_scan_names_all_18_and_tells_what_is_unusual(self):
        self.ct()
        text = self.page.locator("#ctpanel").inner_text()
        self.assertIn("checked by a reviewer, 2026-12-23", text)
        self.assertNotIn("unsure", text)
        self.assertNotIn("holds back", text)
        self.assertIn("LS9 is small on this scan", text)

    def test_progress_says_which_segments_are_not_tested(self):
        self.seed_one()
        self.tab("Progress")
        self.page.get_by_text("RB9, RB10 are not tested").wait_for(timeout=5000)

    def test_ct_works_without_the_segment_file(self):
        self.page.route("**/segments.gz", lambda r: r.fulfill(status=404))
        self.ct()
        self.assertTrue(self.page.get_by_label("Show segments").is_disabled())
        self.assertIn("segment colours could not be loaded", self.page.locator("#ct").inner_text())

    def test_the_real_scans_are_open_after_the_check(self):
        self.ct(mode="Tour")
        self.assertEqual(self.page.locator("#ctlist button:enabled").count(), 18)
        self.ct("Test scan")
        text = self.page.locator("#ctpanel").inner_text()
        self.assertIn("checked by a reviewer", text)
        self.assertIn("The reviewer was unsure about RB9, RB10", text)
        self.assertTrue(self.page.get_by_role("radio", name="Find", exact=True).is_enabled())

    def test_enter_submits_after_a_click(self):
        self.pretend_checked()
        self.ct("Test scan", "Find")
        ask = self.page.locator("#ctpanel").get_attribute("data-ask")
        self.click_voxel(self.seg(ask)["points"][0])
        self.page.keyboard.press("Enter")
        self.assertTrue(self.wait_saved(1)[0]["correct"])

    def test_unconfirmed_segments_are_left_out(self):
        self.pretend_checked(["RB1", "RB2", "RB6"])
        self.seed_one()
        self.ct(mode="Tour")
        self.assertTrue(self.page.locator("#ctlist [data-id='RB9']").is_disabled())
        self.assertTrue(self.page.locator("#ctlist [data-id='RB6']").is_enabled())
        self.tab("Progress")
        self.page.get_by_text("0 of 3").wait_for(timeout=5000)

    def test_progress_says_the_ct_part_is_locked(self):
        self.pretend_unchecked()
        self.seed_one()
        self.tab("Progress")
        self.page.get_by_text("Locked until a radiologist has checked").wait_for(timeout=5000)

    def test_a_reader_can_check_the_names_and_copy_the_result(self):
        self.pretend_unchecked()
        self.ct(mode="Check names")
        self.assertIn("shows the answers", self.page.locator("#ctpanel").inner_text())
        self.assertNotIn("RB1", self.page.locator("#ct").inner_text())  # nothing given away before starting
        self.page.get_by_role("button", name="Start checking").click()
        self.assertIn("draft names", self.page.locator("#ctpanel").inner_text().lower())
        button = lambda n: self.page.locator("#ctpanel").get_by_role("button", name=n, exact=True)
        ask = lambda: self.page.locator("#ctpanel").get_attribute("data-ask")
        button("Correct").click()
        self.assertEqual(ask(), "RB2")  # moves on by itself
        button("Wrong").click()
        self.assertEqual(ask(), "RB2")  # stays for the correction
        self.page.get_by_label("Should be").select_option("RB3")
        self.page.get_by_label("Note").fill("starts too far out")
        button("Save and go on").click()
        self.assertEqual(ask(), "RB3")
        button("Not sure").click()
        self.page.get_by_label("Your name").fill("Dr Reader")
        want = ("aeropath-4", "Dr Reader", "RB1: right", "RB2: wrong, should be RB3 (starts too far out)", "RB3: not sure", "3 of 18")
        for t in want:
            self.assertIn(t, self.page.locator("#ctresult").input_value())
        self.page.locator("#ctlist [data-id='RB2']").click()
        self.assertIn("Saved: wrong, should be RB3", self.page.locator("#ctpanel").inner_text())
        self.shot("ct-7-check")
        self.page.reload()
        self.page.wait_for_selector("body[data-ready='true']")
        self.ct(mode="Check names")
        self.page.get_by_role("button", name="Start checking").click()
        for t in want[2:]:
            self.assertIn(t, self.page.locator("#ctresult").input_value())

    def test_a_failed_switch_does_not_leave_the_old_scan_on_screen(self):
        self.page.route("**/scans/aeropath-7/**", lambda r: r.fulfill(status=404))
        self.ct()
        self.page.get_by_role("radio", name="Test scan").check()
        self.page.get_by_text("not on this computer").wait_for(timeout=5000)
        self.assertFalse(self.page.locator("[data-plane=axial] canvas").is_visible())

    def test_stage_1_works_when_the_scans_are_missing(self):
        self.page.route("**/scans/**", lambda r: r.fulfill(status=404))
        self.tab("CT")
        self.page.get_by_text("This CT scan is not on this computer").wait_for(timeout=5000)
        self.tab("Explore")
        self.page.locator("#list [data-id='RB6']").click()
        self.assertIn("RB6", self.page.locator("#card").inner_text())

    def test_fits_the_window(self):
        self.pretend_checked()
        self.ct(mode="Find")
        for w, h in ((1440, 900), (820, 1100), (390, 844)):
            self.page.set_viewport_size({"width": w, "height": h})
            self.page.wait_for_timeout(150)
            self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, w)
            self.assertGreater(self.page.locator("[data-plane=axial] canvas").bounding_box()["height"], 230, w)
            self.shot(f"ct-8-{w}")


if __name__ == "__main__":
    unittest.main()
