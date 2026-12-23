"""Stage 3 in the real app: heart and great vessels, one lung at a time, horizontal cuts."""
import io
import unittest

from PIL import Image, ImageFilter

from browser_base import Browser

CHAMBERS = {"Right atrium", "Right ventricle", "Left atrium", "Left ventricle"}


class OrgansTest(Browser):
    def lungs(self):
        self.page.get_by_role("radio", name="Lungs", exact=True).check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)

    def organs(self, heart=True, great=True):
        for name, on in (("Heart", heart), ("Great vessels", great)):
            self.page.get_by_label(name, exact=True).set_checked(on)
        want = " ".join(k for k, on in (("heart", heart), ("great", great)) if on)
        self.page.wait_for_selector(f"#view[data-organs='{want}']", timeout=15000, state="attached")

    def side(self, name):
        self.page.get_by_role("radio", name=name, exact=True).check()
        self.page.wait_for_selector(f"#view[data-side={name.split(' ')[0].lower()}]", timeout=5000)

    def cut(self, level=None):
        self.page.get_by_label("Horizontal cut", exact=True).check()
        self.page.wait_for_selector("#cut[data-level]", timeout=20000)
        if level is not None:
            self.level(level)

    def level(self, mm):
        """Height above the carina, mm."""
        self.page.locator("#cut input").evaluate("(i, mm) => { i.value = Number(i.max) - (mm - Number(i.dataset.base)); i.dispatchEvent(new Event('input', { bubbles: true })); }", mm)
        self.page.wait_for_selector(f"#cut[data-level='{mm}']", timeout=3000)

    def names(self, where="#view canvas", tip="#tip", grid=20):
        """What the pointer finds: {name: [(x, y) from 0 to 1, ...]}"""
        box, tip, seen = self.page.locator(where).bounding_box(), self.page.locator(tip), {}
        for iy in range(1, grid):
            for ix in range(1, grid):
                self.page.mouse.move(box["x"] + box["width"] * ix / grid, box["y"] + box["height"] * iy / grid)
                if tip.is_visible():
                    seen.setdefault(tip.inner_text(), []).append((ix / grid, iy / grid))
        return seen

    def picture(self, where="#view canvas"):
        self.page.mouse.move(5, 5)
        self.page.wait_for_timeout(300)
        return Image.open(io.BytesIO(self.page.screenshot(clip=self.page.locator(where).bounding_box()))).convert("RGB").resize((300, 240), Image.NEAREST)

    def different(self, a, b):
        return sum(max(abs(p - q) for p, q in zip(x, y)) > 30 for x, y in zip(a.getdata(), b.getdata())) / (300 * 240)

    # ---- heart and great vessels

    def test_heart_and_great_vessels_have_names_in_both_views(self):
        self.assertFalse(self.page.get_by_label("Heart", exact=True).is_checked() or self.page.get_by_label("Great vessels", exact=True).is_checked())
        self.assertFalse(self.page.locator("#organnote").is_visible())
        self.organs()
        seen = set(self.names())
        self.assertGreaterEqual(len(seen & CHAMBERS), 3, seen)
        self.assertTrue({"Aorta", "Superior vena cava"} <= seen, seen)
        self.assertIn("Ventricular walls rebuilt", self.page.locator("#organnote").inner_text())
        self.shot("20-organs-bronchi")
        self.lungs()
        self.assertGreaterEqual(len(set(self.names()) & CHAMBERS), 2)
        self.shot("21-organs-lungs")
        self.organs(False, False)
        self.assertFalse(set(self.names()) & CHAMBERS)
        self.assertFalse(self.page.locator("#organnote").is_visible())
        self.assertEqual(self.errors, [])

    def test_the_segments_keep_their_colours_beside_the_heart(self):
        self.lungs()
        self.page.get_by_role("button", name="Right", exact=True).click()  # from the side the heart lies behind the lung
        before = self.picture()
        self.organs()
        self.assertLess(self.different(before, self.picture()), 0.35)
        self.assertEqual(self.page.locator("#view").get_attribute("data-vessels"), "")

    def test_a_chosen_segment_stays_clear_of_the_heart(self):
        self.organs()
        bright = lambda im: sum(min(c) > 170 for c in im.getdata())
        self.page.locator("#list [data-id='LB10']").click()  # behind the heart from in front
        with_heart = bright(self.picture())
        self.shot("22-LB10-behind-the-heart")
        self.organs(False, False)
        self.assertGreater(with_heart, 0.5 * bright(self.picture()))

    def test_the_quiz_never_shows_the_heart(self):
        def slow(route):
            self.page.wait_for_timeout(500)
            route.continue_()
        self.tab("Quiz")
        empty = self.picture()
        self.tab("Explore")
        self.page.route("**/heart.glb", slow)
        self.page.get_by_label("Heart", exact=True).check()
        self.tab("Quiz")
        self.page.wait_for_timeout(1800)
        self.assertEqual(self.page.locator("#view").get_attribute("data-organs"), "")
        self.assertLess(self.different(empty, self.picture()), 0.05)
        self.tab("Explore")
        self.page.wait_for_selector("#view[data-organs=heart]", timeout=15000)

    def test_the_heart_recovers_after_a_failed_load(self):
        self.page.route("**/heart.glb", lambda r: r.fulfill(status=404))
        self.page.get_by_label("Heart", exact=True).click()
        self.page.get_by_text("heart could not be loaded").wait_for(timeout=5000)
        self.assertFalse(self.page.get_by_label("Heart", exact=True).is_checked())
        self.page.unroute("**/heart.glb")
        self.organs(True, False)
        self.assertFalse(self.page.locator("#shapeproblem").is_visible())

    # ---- one lung at a time

    def test_one_lung_with_its_own_views(self):
        self.assertFalse(self.page.get_by_role("radio", name="Right lung", exact=True).is_visible())  # only with the lungs
        self.lungs()
        self.page.get_by_label("Arteries").check()
        self.page.wait_for_selector("#view[data-vessels=artery]", timeout=15000)
        for side, own, other, inner in (("Right lung", "R", "L", "RS7"), ("Left lung", "L", "R", "LS5")):
            self.side(side)
            self.assertFalse(self.page.get_by_role("button", name=side.split(" ")[0], exact=True).is_visible())
            for view in ("Front", "Back", "Outer side", "Inner side", "Above", "Below"):
                self.page.get_by_role("button", name=view, exact=True).click()
                seen = self.names(grid=11)
                self.assertFalse([n for n in seen if n.startswith((f"{other}S", f"{other}B", f"{other}A")) or n == "Trachea"], (side, view))
                self.assertGreater(len([n for n in seen if n.startswith(own + "S")]), 1 if view == "Above" else 3, (side, view))
                if view == "Inner side":
                    self.assertTrue([n for n in seen if n.startswith(inner)], (side, sorted(seen)))
                    self.shot(f"23-inner-{own}")
        self.side("Both lungs")
        self.assertTrue(self.page.get_by_role("button", name="Right", exact=True).is_visible())
        self.assertFalse(self.page.get_by_role("button", name="Above", exact=True).is_visible())
        self.assertEqual(self.errors, [])

    def test_right_and_left_stay_correct_from_below(self):
        self.lungs()
        for side, outer in (("Right lung", ("RS8", "RS9")), ("Left lung", ("LS7+8", "LS9"))):
            self.side(side)
            for view, front_on_top in (("Below", True), ("Above", False)):
                self.page.get_by_role("button", name=view, exact=True).click()
                self.page.wait_for_timeout(200)
                r, l = (self.page.locator(f"#side-{s}").bounding_box()["x"] for s in "RL")
                self.assertLess(r, l, (side, view))  # as on CT, the patient's right is on the left
                f, b = (self.page.locator(f"#side-{s}").bounding_box()["y"] for s in ("front", "back"))
                self.assertEqual(f < b, front_on_top, (side, view))
            self.page.get_by_role("button", name="Front", exact=True).click()
            self.page.wait_for_timeout(200)
            self.assertFalse(self.page.locator("#side-front").is_visible())

    def test_choosing_a_segment_of_the_hidden_lung_shows_that_lung(self):
        self.lungs()
        self.side("Right lung")
        self.page.locator("#list [data-id='LB6']").click()
        self.page.wait_for_selector("#view[data-side=left]", timeout=5000)
        self.assertTrue(self.page.get_by_role("radio", name="Left lung", exact=True).is_checked())
        self.page.locator("#list [data-id='LB6']").click()
        self.assertEqual(self.page.locator("#view").get_attribute("data-side"), "left")

    def test_bronchi_and_quiz_always_show_both_sides(self):
        self.lungs()
        self.side("Left lung")
        self.page.get_by_role("radio", name="Bronchi", exact=True).check()
        self.page.wait_for_selector("#view[data-shape=bronchi][data-side=both]", timeout=5000)
        self.assertTrue([n for n in self.names(grid=30) if n.startswith("RB")])
        self.lungs()
        self.page.wait_for_selector("#view[data-side=left]", timeout=5000)  # the choice is remembered
        self.tab("Quiz")
        self.page.wait_for_selector("#view[data-side=both]", timeout=5000)

    # ---- horizontal cut

    def test_a_cut_is_seen_as_on_ct(self):
        self.assertFalse(self.page.locator("#cut").is_visible())
        self.cut(-50)
        self.assertIn("50 mm below the carina", self.page.locator("#cutlevel").inner_text())
        seen = self.names("#cut canvas", "#cuttip", 34)
        mean = lambda name, k: (lambda p: sum(q[k] for q in p) / len(p))(next(v for n, v in seen.items() if n.startswith(name)))
        self.assertLess(mean("RS6", 0), 0.5)
        self.assertGreater(mean("LS6", 0), 0.5)
        self.assertLess(mean("RS3", 1), mean("RS6", 1))  # front on top
        self.assertTrue({"Left atrium", "Aorta"} <= set(seen), sorted(seen))
        text = self.page.locator("#cutparts").inner_text()
        for part in ("RS6", "LS6", "Left atrium"):
            self.assertIn(part, text)
        self.shot("24-cut")
        self.assertEqual(self.errors, [])

    def test_the_level_can_be_changed_in_three_ways(self):
        self.cut(-50)
        at = lambda: int(self.page.locator("#cut").get_attribute("data-level"))
        self.page.locator("#cut input").focus()
        self.page.keyboard.press("ArrowRight")
        self.assertEqual(at(), -51)
        box = self.page.locator("#cut canvas").bounding_box()
        self.page.mouse.move(box["x"] + 100, box["y"] + 100)
        self.page.mouse.wheel(0, 100)
        self.page.wait_for_timeout(200)
        self.assertLess(at(), -51)
        self.level(30)
        self.assertIn("30 mm above the carina", self.page.locator("#cutlevel").inner_text())
        self.assertIn("LS1+2", self.page.locator("#cutparts").inner_text())
        self.assertNotIn("RS6", self.page.locator("#cutparts").inner_text())

    def test_the_3d_view_shows_the_level(self):
        yellow = lambda: [i // 300 for i, (r, g, b) in enumerate(self.picture().getdata()) if r > 170 and g > 140 and b < 130]
        self.page.locator("#list [data-id='RB1']").click()  # everything else goes grey: only the line is yellow
        self.cut(0)
        high = yellow()
        self.level(-100)
        low = yellow()
        self.assertGreater(min(len(high), len(low)), 60)
        self.assertGreater(sum(low) / len(low), sum(high) / len(high) + 20)  # further down
        self.page.get_by_label("Horizontal cut", exact=True).uncheck()
        self.assertLess(len(yellow()), 20)
        self.assertFalse(self.page.locator("#cut").is_visible())

    def test_the_3d_view_still_fits_beside_the_cut(self):
        def margins():
            im = self.picture()  # only the middle: above it runs the line of the cut, below it stands text
            on = [i % 300 for i, c in enumerate(im.getdata()) if 0.35 < i / 300 / 240 < 0.7 and max(c) > 95]
            return min(on), 299 - max(on)
        self.lungs()
        self.page.wait_for_timeout(300)
        before = margins()
        self.cut(50)
        narrow = margins()
        self.assertGreater(min(narrow), 3, (before, narrow))
        self.page.get_by_label("Horizontal cut", exact=True).uncheck()
        self.page.wait_for_timeout(300)
        after = margins()
        self.assertLess(abs(before[0] - after[0]) + abs(before[1] - after[1]), 6)

    def test_a_click_in_the_cut_chooses_the_segment(self):
        self.cut(-50)
        spot = next(v[len(v) // 2] for n, v in self.names("#cut canvas", "#cuttip", 24).items() if n.startswith("RS6"))
        box = self.page.locator("#cut canvas").bounding_box()
        plain = self.picture("#cut canvas")
        self.page.mouse.click(box["x"] + box["width"] * spot[0], box["y"] + box["height"] * spot[1])
        self.assertIn("RB6", self.page.locator("#card h2").inner_text())
        self.assertGreater(self.different(plain, self.picture("#cut canvas")), 0.15)  # the others go dark
        self.shot("25-cut-RS6")
        self.page.locator("#list [data-id='RB6']").click()
        self.assertLess(self.different(plain, self.picture("#cut canvas")), 0.02)

    def test_choosing_a_segment_moves_the_cut_to_it(self):
        self.cut(40)
        self.page.locator("#list [data-id='LB10']").click()
        self.assertIn("LS10", self.page.locator("#cutparts").inner_text())
        there = self.page.locator("#cut").get_attribute("data-level")
        self.page.locator("#list [data-id='LB9']").click()  # already in this cut: the level stays
        self.assertEqual(self.page.locator("#cut").get_attribute("data-level"), there)
        self.level(40)  # the slider stays free
        self.assertNotIn("LS9", self.page.locator("#cutparts").inner_text())

    def test_choosing_a_large_bronchus_marks_it_in_the_cut(self):
        self.cut(-45)
        for id, low, high in (("right_upper", -14, 0), ("middle_lobe", -58, -32), ("left_upper", -36, -18), ("trachea", 10, 70)):
            self.page.locator(f"#list [data-id='{id}']").click()
            level = int(self.page.locator("#cut").get_attribute("data-level"))
            self.assertTrue(low <= level <= high, f"{id}: {level}")
            self.assertGreater(self.white(), 60, id)
            self.shot(f"30-cut-{id}")
        self.page.locator("#list [data-id='trachea']").click()  # again: nothing is marked
        self.assertLess(self.white(), 20)
        self.assertEqual(self.errors, [])

    def white(self):
        """How many pixels of the cut are pure white and lie in a white area? Names are written in white too, but thinner."""
        self.page.mouse.move(5, 5)
        im = Image.open(io.BytesIO(self.page.locator("#cut canvas").screenshot())).convert("L").point(lambda v: 255 if v > 250 else 0).filter(ImageFilter.MinFilter(5))
        return im.histogram()[255]

    def test_the_cut_is_hidden_in_other_tabs_and_comes_back(self):
        self.cut(-50)
        self.tab("Quiz")
        self.assertFalse(self.page.locator("#cut").is_visible())
        self.tab("CT")
        self.assertFalse(self.page.locator("#cut").is_visible())
        self.tab("Explore")
        self.assertTrue(self.page.locator("#cut canvas").is_visible())
        self.assertEqual(self.page.locator("#cut").get_attribute("data-level"), "-50")

    def test_the_cut_recovers_after_a_failed_load(self):
        self.page.route("**/vessels.glb", lambda r: r.fulfill(status=404))
        self.page.get_by_label("Horizontal cut", exact=True).click()
        self.page.get_by_text("cut could not be loaded").wait_for(timeout=8000)
        self.assertFalse(self.page.get_by_label("Horizontal cut", exact=True).is_checked())
        self.assertFalse(self.page.locator("#cut").is_visible())
        self.page.unroute("**/vessels.glb")
        self.cut()

    def test_everything_fits_on_a_phone(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.lungs()
        self.organs()
        self.side("Right lung")
        self.cut(-50)
        self.shot("26-phone")
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 390)
        for s in (".views", "#shape", "#cut canvas", "#cut input"):
            b = self.page.locator(s).bounding_box()
            self.assertGreaterEqual(b["x"], 0, s)
            self.assertLessEqual(b["x"] + b["width"], 390, s)
        self.assertGreater(self.page.locator("#cut canvas").bounding_box()["height"], 250)


if __name__ == "__main__":
    unittest.main()
