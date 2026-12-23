"""Drives the real app in Chrome. Run: ~/.venvs/office/bin/python app/tests/test_browser.py [--shots DIR]"""
import colorsys
import io
import json
import time
import unittest

from PIL import Image

from browser_base import ROOT, Browser


class BrowserTest(Browser):
    seen = {}

    def find_spots(self, view="Front"):
        """Hover over the tree in Explore and note where each branch shows its name."""
        self.page.get_by_role("button", name=view, exact=True).click()
        if view not in BrowserTest.seen:
            box, seen = self.page.locator("#view canvas").bounding_box(), {}
            tip = self.page.locator("#tip")
            for iy in range(10, 95, 2):
                for ix in range(4, 97, 1):
                    x, y = box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100
                    self.page.mouse.move(x, y)
                    if tip.is_visible():
                        seen.setdefault(tip.inner_text().split(" ")[0], []).append((x, y))
            BrowserTest.seen[view] = {k: v[len(v) // 2] for k, v in seen.items()}
        self.spots = BrowserTest.seen[view]
        return self.spots

    def start_quiz(self, mode, scope="All 18"):
        self.tab("Quiz")
        self.page.get_by_role("radio", name=mode).check()
        self.page.get_by_role("radio", name=scope).check()

    def asked(self):
        return self.page.locator("#question").get_attribute("data-ask")

    def find_until(self, want):
        """Skip through Find questions until `want` is asked; answers along the way are right. Returns how many answers that took."""
        for n in range(200):
            if self.asked() == want:
                return n
            x, y = self.spots.get(self.asked()) or self.spots["RB3"]
            self.page.mouse.click(x, y)
            self.page.get_by_role("button", name="Next").click()
        self.fail(f"{want} was never asked")

    # ---- Explore

    def test_opens_cleanly_and_offline(self):
        self.shot("1-explore")
        self.assertEqual(self.errors, [])
        self.assertEqual(self.outside, [])
        self.assertIn("BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International",
                      self.page.locator("body").inner_text())

    def test_choosing_a_segment_shows_its_card(self):
        self.page.locator("#list").get_by_role("button", name="RB6 superior").click()
        card = self.page.locator("#card").inner_text()
        for text in ("RB6", "superior", "Right lower lobe", "Right lower lobe bronchus", "RS10 posterior basal", "RS7 medial basal", "supplies segment RS6",
                     "Adamczyk", 
                     "subsuperior", "not yet checked by a radiologist"):
            self.assertIn(text, card)
        self.shot("2-explore-RB6")

    def test_card_separates_sibling_bronchi_from_neighbouring_segments(self):
        self.page.locator("#list [data-id='LB4']").click()
        self.assertEqual(self.page.locator("#siblings button").all_inner_texts(), ["LB5 inferior lingular"])
        self.assertIn("LS1+2 apicoposterior", self.page.locator("#neighbours").inner_text())
        self.page.locator("#neighbours").get_by_role("button", name="LS1+2 apicoposterior").click()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=20000)  # a neighbour in the lung: its own card, with the lungs
        self.assertIn("LS1+2 apicoposterior segment", self.page.locator("#card h2").inner_text())
        self.page.get_by_role("radio", name="Bronchi", exact=True).check()
        self.page.wait_for_selector("#view[data-shape=bronchi]")
        self.assertIn("LB1+2 apicoposterior", self.page.locator("#card h2").inner_text())
        self.page.locator("#list [data-id='RB2']").click()
        self.assertIn("RS4 lateral (contact varies)", self.page.locator("#neighbours").inner_text())
        self.page.locator("#list [data-id='LB7+8']").click()
        self.assertIn("no clear medial branch", self.page.locator("#card").inner_text())
        self.shot("9-card-LB7-8")

    def test_the_18_segment_convention_is_explained(self):
        text = self.page.locator("#card").inner_text()
        for t in ("18 segments", "S1+2", "S7+8", "20"):
            self.assertIn(t, text)

    def test_clicking_the_tree_selects_the_branch(self):
        spots = self.find_spots()
        self.assertGreaterEqual(len([s for s in spots if s != "Trachea"]), 14, sorted(spots))
        self.page.mouse.click(*spots["LB3"])
        self.assertIn("LB3 anterior", self.page.locator("#card").inner_text())

    def test_whole_lungs_show_18_segments_and_pick_one(self):
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        self.assertIn("estimated", self.page.locator("#shapenote").inner_text())
        box, tip, seen = self.page.locator("#view canvas").bounding_box(), self.page.locator("#tip"), {}
        for iy in range(12, 92, 5):
            for ix in range(10, 92, 4):
                self.page.mouse.move(box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100)
                if tip.is_visible():
                    seen[tip.inner_text().split(" ")[0]] = (box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100)
        self.assertGreaterEqual(len(seen), 8, sorted(seen))
        self.assertTrue(all(s[1] == "S" or s in ("Trachea", "Right", "Left") for s in seen), sorted(seen))
        self.shot("10-lungs")
        self.page.mouse.click(*seen["RS3"])
        card = self.page.locator("#card").inner_text()
        for text in ("RS3 anterior segment", "Where it lies", "About 8% of both lungs", "Superior vena cava", "Across a fissure", "Kumeda"):
            self.assertIn(text, card)
        self.assertNotIn("Shares a stem", card, "that belongs to the bronchus")
        self.page.locator("#list [data-id='RS10']").click()
        self.page.get_by_role("button", name="Back", exact=True).click()
        self.shot("11-lungs-RB10-back")
        self.page.get_by_role("radio", name="Bronchi").check()
        self.page.wait_for_selector("#view[data-shape=bronchi]")
        self.assertEqual(self.errors, [])

    def test_quiz_always_uses_the_bronchi(self):
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        self.tab("Quiz")
        self.page.wait_for_selector("#view[data-shape=bronchi]")
        self.assertFalse(self.page.get_by_role("radio", name="Lungs").is_visible())
        self.tab("Explore")
        self.page.wait_for_selector("#view[data-shape=lungs]")

    def test_opening_the_quiz_while_the_lungs_load_keeps_the_bronchi(self):
        def slow(route):
            self.page.wait_for_timeout(500)
            route.continue_()
        self.page.route("**/lungs.glb", slow)
        self.page.get_by_role("radio", name="Lungs").check()
        self.tab("Quiz")
        self.page.wait_for_timeout(2500)
        self.assertEqual(self.page.locator("#view").get_attribute("data-shape"), "bronchi")
        self.assertFalse(self.page.locator("#shapenote").is_visible())

    def test_lungs_recover_after_a_failed_load(self):
        self.page.route("**/lungs.glb", lambda r: r.fulfill(status=404))
        self.page.get_by_role("radio", name="Lungs").click()  # not check(): the app switches back to Bronchi at once
        self.page.get_by_text("could not be loaded").wait_for(timeout=5000)
        self.page.unroute("**/lungs.glb")
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        self.assertIn("estimated", self.page.locator("#shapenote").inner_text())
        self.assertNotIn("could not be loaded", self.page.locator("#view").inner_text())

    def pixels(self):
        """Average brightness of the 3D view, and how many pixels are clearly coloured."""
        self.page.wait_for_timeout(250)
        im = Image.open(io.BytesIO(self.page.screenshot(clip=self.page.locator("#view canvas").bounding_box()))).convert("HSV").resize((300, 240))
        px = list(im.getdata())
        return sum(v for _, _, v in px) / len(px), sum(s > 70 and v > 90 for _, s, v in px)

    def test_lungs_are_see_through_and_show_the_same_tree(self):
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        self.shot("12-lungs-seethrough")
        self.assertNotIn("not confirmed", self.page.locator("#view").inner_text())
        self.assertIn("Simulated lungs", self.page.locator("#shapenote").inner_text())

    def match(self):
        """Share of points on the lungs whose colour is nearest to the colour of the segment under the pointer."""
        colours = self.page.evaluate("import('./js/colours.js').then(m => m.SEGMENT_COLOURS)")
        hsv = lambda c: colorsys.rgb_to_hsv(*(v / 255 for v in c))
        want = {k: hsv([int(v[i:i + 2], 16) for i in (1, 3, 5)]) for k, v in colours.items()}
        self.page.mouse.move(5, 5)
        self.page.wait_for_timeout(250)
        box = self.page.locator("#view canvas").bounding_box()
        im = Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")
        tip, good, n = self.page.locator("#tip"), 0, 0
        for iy in range(26, 84, 4):
            for ix in range(20, 80, 3):
                x, y = box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100
                self.page.mouse.move(x, y)
                s = tip.inner_text().split(" ")[0].replace("S", "B") if tip.is_visible() else ""
                if s in want:
                    h, sat, _ = hsv(im.getpixel((round(x), round(y))))
                    near = min(want, key=lambda k: min(abs(h - want[k][0]), 1 - abs(h - want[k][0])) + 0.25 * abs(sat - want[k][1]))
                    good, n = good + (colours[near] == colours[s]), n + 1
        self.assertGreater(n, 80)
        return good / n

    def test_each_segment_shows_its_own_colour(self):
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        for side in ("Front", "Back", "Right", "Left"):
            self.page.get_by_role("button", name=side, exact=True).click()
            self.assertGreater(self.match(), 0.7, side)

    def test_the_lung_controls_do_not_cover_each_other_on_a_phone(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        self.shot("13-lungs-phone")
        a, b = (self.page.locator(s).bounding_box() for s in (".views", "#shape"))
        self.assertFalse(a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"])
        self.assertLessEqual(b["x"] + b["width"], 390)

    def test_every_view_button_can_be_clicked_at_any_width(self):
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        self.vessels()
        for w in (1440, 1100, 1017, 950, 901, 820, 390):
            self.page.set_viewport_size({"width": w, "height": 844})
            for name in ("front", "back", "right", "left"):
                hit = self.page.evaluate("""n => { const b = document.querySelector(`[data-view=${n}]`), r = b.getBoundingClientRect();
                    return [[.1, .5], [.5, .5], [.9, .5]].every(([x, y]) => b.contains(document.elementFromPoint(r.x + r.width * x, r.y + r.height * y))); }""", name)
                self.assertTrue(hit, f"{name} is covered at {w} px")
        self.page.set_viewport_size({"width": 1017, "height": 844})
        self.shot("14-lungs-1017")

    # ---- Arteries and veins

    def hues(self):
        """Clearly coloured pixels of the 3D view; other = green, used only for lobes and segments (shaded ivory looks yellowish)."""
        self.page.mouse.move(5, 5)
        self.page.wait_for_timeout(300)
        im = Image.open(io.BytesIO(self.page.screenshot(clip=self.page.locator("#view canvas").bounding_box()))).convert("RGB").resize((400, 320), Image.NEAREST).convert("HSV")
        n = dict(blue=0, red=0, other=0)
        for h, s, v in im.getdata():
            if s > 95 and v > 100:
                k = "blue" if 135 <= h <= 175 else "red" if h <= 12 or h >= 243 else "other" if 45 <= h <= 125 else None
                if k:
                    n[k] += 1
        return n

    def vessels(self, arteries=True, veins=True):
        for name, on in (("Arteries", arteries), ("Veins", veins)):
            self.page.get_by_label(name).set_checked(on)
        want = " ".join(k for k, on in (("artery", arteries), ("vein", veins)) if on)
        self.page.wait_for_selector(f"#view[data-vessels='{want}']", timeout=15000, state="attached")

    def test_vessels_are_off_at_first_and_coloured_by_structure_when_on(self):
        self.assertFalse(self.page.get_by_label("Arteries").is_checked() or self.page.get_by_label("Veins").is_checked())
        self.assertFalse(self.page.locator("#legend").is_visible())
        for shape in ("Bronchi", "Lungs"):
            self.page.get_by_role("radio", name=shape).check()
            self.page.wait_for_selector(f"#view[data-shape={shape.lower()}]", timeout=15000)
            self.vessels(True, False)
            a = self.hues()
            self.vessels(False, True)
            v = self.hues()
            self.vessels()
            both = self.hues()
            self.shot(f"15-vessels-{shape.lower()}")
            self.assertGreater(a["blue"], 800, shape)
            self.assertLess(a["red"], 60, shape)
            self.assertGreater(v["red"], 500, shape)
            self.assertLess(v["blue"], 60, shape)
            self.assertGreater(min(both["blue"], both["red"]), 400, shape)
            self.assertLess(both["other"], 60, f"{shape}: lobe or segment colours are still shown")
        self.assertIn("low in oxygen", self.page.locator("#legend").inner_text())
        self.vessels(False, False)
        self.page.get_by_role("button", name="Back", exact=True).click()  # RS2 is large and green from behind
        self.assertGreater(self.hues()["other"], 1000)  # segment colours are back
        self.assertFalse(self.page.locator("#legend").is_visible())
        self.assertEqual(self.errors, [])

    def test_choosing_a_segment_lights_its_bronchus_artery_and_vein(self):
        self.vessels()
        everything = self.hues()
        self.page.locator("#list [data-id='RB10']").click()
        one = self.hues()
        self.shot("16-vessels-RB10")
        self.assertTrue(30 < one["blue"] < everything["blue"] * 0.5, (one, everything))
        self.assertTrue(30 < one["red"] < everything["red"] * 0.6, (one, everything))

    def test_vessels_have_names_and_can_be_clicked(self):
        self.vessels()
        box, tip, seen = self.page.locator("#view canvas").bounding_box(), self.page.locator("#tip"), {}
        for iy in range(18, 90, 3):
            for ix in range(10, 90, 3):
                x, y = box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100
                self.page.mouse.move(x, y)
                if tip.is_visible():
                    seen.setdefault(tip.inner_text(), (x, y))
        self.assertGreater(len([s for s in seen if s.endswith("segmental artery")]), 6, sorted(seen))
        self.assertGreater(len([s for s in seen if s.endswith("segmental vein")]), 4, sorted(seen))
        self.assertTrue([s for s in seen if s in ("Pulmonary trunk", "Right pulmonary artery", "Left pulmonary artery")], sorted(seen))
        name, spot = next((s, p) for s, p in seen.items() if s.endswith("segmental artery"))
        self.page.mouse.click(*spot)
        self.assertEqual(name, self.page.locator("#card h2").inner_text())
        for text in ("Brings blood low in oxygen", "Its bronchus", "the plug ends at an open, black part"):
            self.assertIn(text, self.page.locator("#card").inner_text())

    def test_cards_give_ranges_where_studies_differ(self):
        self.page.locator("#list [data-id='RB6']").click()
        card = self.page.locator("#card").inner_text()
        for text in ("20% to 48%", "Nagashima"):
            self.assertIn(text, card)
        self.assertNotIn("44%", card)
        self.page.locator("#list [data-id='RB7']").click()
        card = self.page.locator("#card").inner_text()
        for text in ("6%", "A10", "cannot tell", "Nagashima"):
            self.assertIn(text, card)

    def test_missing_vessels_are_stated_on_the_card(self):
        for s, text in (("RB7", "no artery for RB7"), ("RB7", "no vein for RB7"), ("RB6", "in doubt"), ("RB8", "in doubt")):
            self.page.locator(f"#list [data-id='{s}']").click()
            self.assertIn(text, self.page.locator("#card").inner_text())
            self.page.locator(f"#list [data-id='{s}']").click()
        self.page.locator("#list [data-id='LB6']").click()
        self.assertNotIn("no vein", self.page.locator("#card").inner_text())

    def test_a_shared_vein_names_both_segments_and_lights_for_both(self):
        self.vessels(False, True)
        self.page.get_by_role("button", name="Right", exact=True).click()
        box, tip, spot = self.page.locator("#view canvas").bounding_box(), self.page.locator("#tip"), None
        for iy in range(20, 90, 2):
            for ix in range(15, 90, 2):
                x, y = box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100
                self.page.mouse.move(x, y)
                if tip.is_visible() and tip.inner_text().startswith("Vein between"):
                    spot, name = (x, y), tip.inner_text()
                    break
            if spot:
                break
        self.assertIsNotNone(spot)
        self.assertRegex(name, r"^Vein between [RL]S\S+ and [RL]S\S+ \(approximate\)$")
        both = [name.split(" ")[2], name.split(" ")[4]]
        self.page.mouse.click(*spot)
        self.assertEqual(self.page.locator("#card h2").inner_text(), f"Vein between {both[0]} and {both[1]}")
        self.shot("17-shared-vein")
        for s in both:
            self.assertIn(s, self.page.locator("#card dl").inner_text())
            self.page.locator(f"#list [data-id='{s.replace('S', 'B', 1)}']").click()  # with either of the two bronchi it is lit
            self.page.wait_for_timeout(250)
            im = Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")
            near = [im.getpixel((round(spot[0]) + i, round(spot[1]) + j)) for i in range(-10, 11) for j in range(-10, 11)]  # clicks beside a thin vein count
            r, g, b = max(near, key=lambda c: c[0] - c[1])
            self.assertTrue(r > 170 and r > 1.8 * g, (s, (r, g, b)))  # bright red, not dimmed
            self.page.locator(f"#list [data-id='{s.replace('S', 'B', 1)}']").click()
            self.page.mouse.click(*spot)

    def test_the_quiz_never_shows_vessels(self):
        def slow(route):
            self.page.wait_for_timeout(500)
            route.continue_()
        self.page.route("**/vessels.glb", slow)
        self.page.get_by_label("Arteries").check()
        self.tab("Quiz")
        self.page.wait_for_timeout(2000)
        self.assertEqual(self.page.locator("#view").get_attribute("data-vessels"), "")
        self.assertLess(self.hues()["blue"], 30)
        self.assertFalse(self.page.locator("#legend").is_visible())
        self.tab("Explore")
        self.page.wait_for_selector("#view[data-vessels=artery]", timeout=15000)

    def test_vessels_recover_after_a_failed_load(self):
        self.page.route("**/vessels.glb", lambda r: r.fulfill(status=404))
        self.page.get_by_label("Veins").click()
        self.page.get_by_text("vessels could not be loaded").wait_for(timeout=5000)
        self.assertFalse(self.page.get_by_label("Veins").is_checked())
        self.page.unroute("**/vessels.glb")
        self.vessels(False, True)
        self.assertFalse(self.page.get_by_text("vessels could not be loaded").is_visible())

    def test_transparency_can_be_changed(self):
        slider = self.page.get_by_label("See-through")
        self.assertFalse(slider.is_visible())
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        slider.fill("0")
        solid = self.pixels()[1]
        slider.fill("100")
        self.assertLess(self.pixels()[1], solid * 0.7)
        self.assertEqual(self.errors, [])

    def test_picking_a_segment_darkens_the_others(self):
        self.page.get_by_role("radio", name="Lungs").check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=15000)
        all_bright, all_coloured = self.pixels()
        self.page.locator("#list [data-id='RS3']").click()
        one_bright, one_coloured = self.pixels()
        self.assertLess(one_bright, all_bright * 0.85)
        self.assertLess(one_coloured, all_coloured * 0.5)
        self.assertGreater(one_coloured, 300)
        self.page.locator("#list [data-id='RS3']").click()
        self.assertAlmostEqual(self.pixels()[0], all_bright, delta=1)

    def test_clicking_the_background_brings_all_lobes_back(self):
        self.page.locator("#list").get_by_role("button", name="RB6 superior").click()
        box = self.page.locator("#view canvas").bounding_box()
        self.page.mouse.click(box["x"] + 20, box["y"] + box["height"] / 2)
        self.assertIn("Click a branch", self.page.locator("#card").inner_text())
        self.assertEqual(self.page.locator("#list [aria-pressed=true]").count(), 0)

    # ---- the large bronchi, from the trachea to the segments
    LOBAR = {"right_upper": ("Right upper lobe bronchus", "RB1 RB2 RB3"), "middle_lobe": ("Middle lobe bronchus", "RB4 RB5"), "right_lower": ("Right lower lobe bronchus", "RB6 RB7 RB8 RB9 RB10"),
             "left_upper": ("Left upper lobe bronchus", "LB1+2 LB3 LB4 LB5"), "left_lower": ("Left lower lobe bronchus", "LB6 LB7+8 LB9 LB10")}

    def test_each_lobar_bronchus_has_a_button_a_card_and_its_segments(self):
        for id, (name, segments) in self.LOBAR.items():
            self.page.locator(f"#list [data-id='{id}']").click()
            card = self.page.locator("#card").inner_text()
            for text in (name, *(s.replace("B", "S", 1) for s in segments.split()), "Arises from", "Divides into", "On horizontal CT slices", "Usual size", "If it is blocked", "Common variants", "Sources", "not yet checked by a radiologist"):
                self.assertIn(text, card, id)
            self.assertEqual(self.page.locator("#view .tag.mark").all_inner_texts(), [name])
            self.assertEqual(self.page.locator("#list [aria-pressed=true]").count(), 1)
            self.shot(f"28-{id}")
        self.assertEqual(self.errors, [])

    def test_large_bronchi_have_names_and_can_be_clicked(self):
        names = {"Trachea", "Right main bronchus", "Left main bronchus", "Right upper lobe bronchus", "Left upper lobe bronchus", "Left lower lobe bronchus"}
        seen = self.sweep(names)
        self.assertEqual(names - set(seen), set())
        self.page.mouse.click(*seen["Right upper lobe bronchus"])
        self.assertIn("Right upper lobe bronchus", self.page.locator("#card h2").inner_text())
        self.page.mouse.click(*seen["Right upper lobe bronchus"])  # again: everything back in colour
        self.assertIn("Click a branch", self.page.locator("#card").inner_text())

    def sweep(self, names, view="Front"):
        """Names shown while the pointer moves over the middle of the tree, each with one point well inside it."""
        self.page.get_by_role("button", name=view, exact=True).click()
        box, tip, seen = self.page.locator("#view canvas").bounding_box(), self.page.locator("#tip"), {}
        for iy in range(20, 72, 1):
            for ix in range(34, 67, 1):
                x, y = box["x"] + box["width"] * ix / 100, box["y"] + box["height"] * iy / 100
                self.page.mouse.move(x, y)
                if tip.is_visible() and tip.inner_text() in names:
                    seen.setdefault(tip.inner_text(), []).append((x, y))
        inside = lambda v, p: sum(abs(q[0] - p[0]) < 0.025 * box["width"] and abs(q[1] - p[1]) < 0.025 * box["height"] for q in v)  # a name also shows a few pixels beside a branch
        return {k: max(v, key=lambda p: inside(v, p)) for k, v in seen.items()}

    def colour_at(self, spot):
        """Mean colour of a few pixels, the pointer elsewhere."""
        self.page.mouse.move(5, 5)
        self.page.wait_for_timeout(150)
        im = Image.open(io.BytesIO(self.page.screenshot(clip={"x": spot[0] - 1, "y": spot[1] - 1, "width": 3, "height": 3}))).convert("RGB")
        px = list(im.getdata())
        return [sum(p[i] for p in px) / len(px) for i in range(3)]

    def on_branch(self, spot, reach=10):
        """A name also shows a few pixels beside a thin branch: go to the most colourful place nearby."""
        self.page.mouse.move(5, 5)
        self.page.wait_for_timeout(150)
        im = Image.open(io.BytesIO(self.page.screenshot(clip={"x": spot[0] - reach, "y": spot[1] - reach, "width": 2 * reach + 1, "height": 2 * reach + 1}))).convert("RGB")
        w, h = im.size
        x, y = max(((x, y) for x in range(2, w - 2) for y in range(2, h - 2)), key=lambda q: min(max(p) - min(p) for p in (im.getpixel((q[0] + i, q[1] + j)) for i in (-1, 0, 1) for j in (-1, 0, 1))))
        return spot[0] - reach + x * (2 * reach + 1) / w, spot[1] - reach + y * (2 * reach + 1) / h

    def test_all_lobar_bronchi_share_one_colour_and_the_central_ones_are_grey(self):
        spots = self.sweep({"Right main bronchus", "Left main bronchus", "Bronchus intermedius", "Right upper lobe bronchus", "Left upper lobe bronchus", "Left lower lobe bronchus"})
        hue = lambda n: colorsys.rgb_to_hsv(*(x / 255 for x in self.colour_at(spots[n])))
        for n in ("Right upper", "Left upper", "Left lower"):
            h, s, _ = hue(f"{n} lobe bronchus")
            self.assertTrue(0.09 < h < 0.15 and 0.27 < s < 0.45, f"{n}: sand {h:.2f} {s:.2f}")
        for n in ("Right main bronchus", "Left main bronchus", "Bronchus intermedius"):
            self.assertLess(hue(n)[1], 0.2, f"{n}: grey")
        strips = {id: self.page.locator(f"#list [data-id='{id}']").evaluate("b => getComputedStyle(b).borderLeftColor") for id in (*self.LOBAR, "right_basal", "lingula")}
        self.assertEqual(len(set(strips.values())), 1, strips)

    def test_choosing_a_lobar_bronchus_lights_the_whole_lobe(self):
        found = self.find_spots()
        spots = {s: self.on_branch(found[s]) for s in ("RB3", "LB3")}
        before = {s: self.colour_at(spots[s]) for s in spots}
        self.page.locator("#list [data-id='right_upper']").click()
        after = {s: self.colour_at(spots[s]) for s in before}
        self.assertLess(sum(abs(a - b) for a, b in zip(before["RB3"], after["RB3"])), 25, "its own segment keeps its colour")
        spread = lambda c: (max(c) - min(c)) / max(c)
        self.assertGreater(spread(before["LB3"]), 0.25)
        self.assertLess(spread(after["LB3"]), 0.2, "the others lose their colour")
        self.page.get_by_role("radio", name="Lungs", exact=True).check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=20000)
        self.assertEqual(self.page.locator("#view .tag.mark").all_inner_texts(), ["Right upper lobe"])  # the lobe instead of its bronchus
        self.assertIn("litres", self.page.locator("#card").inner_text())
        self.shot("29-right-upper-lobe-in-the-lungs")
        self.page.get_by_role("radio", name="Bronchi", exact=True).check()
        self.page.wait_for_selector("#view[data-shape=bronchi]")
        self.assertIn("Right upper lobe bronchus", self.page.locator("#card h2").inner_text())

    def test_cards_lead_up_and_down_the_tree(self):
        self.page.locator("#list [data-id='RB8']").click()
        self.page.locator("#from button").click()
        self.assertIn("Right basal trunk", self.page.locator("#card h2").inner_text())
        self.page.locator("#from button").click()
        self.page.locator("#from button").click()
        self.assertIn("Bronchus intermedius", self.page.locator("#card h2").inner_text())
        self.page.locator("#into").get_by_role("button", name="Middle lobe bronchus").click()
        self.page.locator("#into").get_by_role("button", name="RB4 lateral").click()
        self.assertIn("RB4", self.page.locator("#card h2").inner_text())
        self.page.locator("#list [data-id='trachea']").click()
        self.assertEqual(self.page.locator("#from").count(), 0, "nothing comes before the trachea")

    def test_patient_right_is_on_the_left_of_the_screen_from_the_front(self):
        spots = self.find_spots()
        self.assertLess(spots["RB3"][0], spots["LB3"][0])
        self.page.get_by_role("button", name="Back", exact=True).click()
        self.page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")  # let it redraw
        self.shot("8-back")
        r, l = (self.page.locator(f"#side-{s}").bounding_box()["x"] for s in "RL")
        self.assertGreater(r, l)

    # ---- Quiz

    def test_name_quiz_saves_right_and_wrong_answers(self):
        self.start_quiz("Name the branch")
        ask = self.asked()
        self.assertNotIn(ask, self.page.locator("#question").inner_text())
        self.shot("3-quiz-name")
        wrong = "LB3" if ask != "LB3" else "RB3"
        self.page.locator(f"#answers [data-id='{wrong}']").click()
        text = self.page.locator("#feedback").inner_text()
        self.assertIn(ask + " ", text)
        self.assertIn(wrong + " ", text)
        self.shot("4-quiz-name-wrong")
        self.page.locator("#answers [data-id='RB1']").click(force=True)  # a second answer must not count
        self.page.get_by_role("button", name="Next").click()
        second = self.asked()
        self.page.locator(f"#answers [data-id='{second}']").click()
        got = self.wait_saved(2)
        self.assertEqual([(a["seg"], a["given"], a["correct"], a["mode"], a["scope"]) for a in got],
                         [(ask, wrong, False, "name", "all"), (second, second, True, "name", "all")])
        self.assertEqual(self.errors, [])

    def test_find_quiz_saves_right_and_wrong_answers(self):
        self.find_spots()
        self.start_quiz("Find the branch")
        n = self.find_until("RB3")
        self.wait_saved(n)  # the last answers may still be on their way to the file
        self.page.mouse.click(*self.spots["LB3"])
        self.assertIn("LB3 anterior", self.page.locator("#feedback").inner_text())
        self.assertIn("RB3 anterior", self.page.locator("#feedback").inner_text())
        self.shot("5-quiz-find-wrong")
        last = self.wait_saved(n + 1)[-1]
        self.assertEqual((last["seg"], last["given"], last["correct"], last["mode"]), ("RB3", "LB3", False, "find"))

    def test_hovering_does_not_give_the_answer_away(self):
        self.find_spots()
        self.start_quiz("Find the branch")
        self.page.mouse.move(*self.spots["RB3"])
        self.assertFalse(self.page.locator("#tip").is_visible())

    def test_rotating_the_tree_is_not_an_answer(self):
        self.find_spots()
        self.start_quiz("Find the branch")
        x, y = self.spots["RB3"]
        self.page.mouse.move(x - 120, y)
        self.page.mouse.down()
        self.page.mouse.move(x, y, steps=8)
        self.page.mouse.up()
        self.assertEqual(self.page.locator("#feedback").inner_text().strip(), "")
        self.page.wait_for_timeout(200)
        self.assertEqual(self.saved(), [])

    def test_clicking_the_trachea_or_background_is_not_an_answer(self):
        self.find_spots()
        self.start_quiz("Find the branch")
        self.page.mouse.click(*self.spots["Trachea"])
        self.assertIn("further out", self.page.locator("#feedback").inner_text())
        box = self.page.locator("#view canvas").bounding_box()
        self.page.mouse.click(box["x"] + 20, box["y"] + box["height"] / 2)
        self.assertIn("No branch there", self.page.locator("#feedback").inner_text())
        self.assertIn("rotate", self.page.locator("#feedback").inner_text().lower())
        self.page.wait_for_timeout(200)
        self.assertEqual(self.saved(), [])

    def test_clicking_a_stem_shared_by_two_segments_is_not_an_answer(self):
        # from the front the middle lobe bronchus points at the viewer and is hidden by RB4 and RB5
        for name, view in (("Lingular", "Front"), ("Common", "Front"), ("Middle", "Right")):
            self.tab("Explore")
            self.assertIn(name, self.find_spots(view))
            self.start_quiz("Find the branch")
            self.page.mouse.click(*self.spots[name])
            self.assertIn("further out", self.page.locator("#feedback").inner_text(), name)
        self.page.wait_for_timeout(200)
        self.assertEqual(self.saved(), [])

    def test_left_lung_practice_only_asks_and_offers_left_segments(self):
        self.start_quiz("Name the branch", "Left lung")
        self.assertTrue(self.asked().startswith("L"))
        self.assertEqual(self.page.locator("#answers [data-id]").count(), 8)

    def test_quiz_continues_when_the_server_stops_and_saves_later(self):
        self.start_quiz("Name the branch")
        self.stop_server()
        self.page.locator("#answers [data-id='RB1']").click()
        self.page.locator("#unsaved").wait_for(state="visible")
        self.assertIn("not saved", self.page.locator("#unsaved").inner_text().lower())
        self.page.get_by_role("button", name="Next").click()
        self.start_server()
        self.page.locator("#answers [data-id='RB1']").click()
        self.wait_saved(2)
        self.page.locator("#unsaved").wait_for(state="hidden")

    # ---- Progress

    def seed(self, right, wrong):
        rows = [dict(id=f"s{i}", t="2026-12-20T10:00:00Z", mode="name", seg="RB4", given="RB4" if i >= wrong else "RB5",
                     correct=i >= wrong, scope="all") for i in range(right + wrong)]
        self.file.write_text("".join(json.dumps(r) + "\n" for r in rows) + "{damaged\n")
        self.open()

    def test_progress_shows_result_target_and_damaged_lines(self):
        self.seed(36, 4)
        self.tab("Progress")
        text = self.page.locator("#progress").inner_text()
        for t in ("90%", "36 of 40", "Target reached", "1 damaged line"):
            self.assertIn(t, text)
        self.assertIn("36/40", self.page.locator("#progress tr", has_text="RB4").inner_text())
        self.shot("6-progress")

    def test_progress_mentions_marks_only_when_there_are_some(self):
        self.seed(40, 8)  # 8 early mistakes, then 40 right
        self.tab("Progress")
        self.assertNotIn("practise", self.page.locator("#progress table").inner_text())
        self.assertNotIn("marked below", self.page.locator("#progress").inner_text())

    def test_empty_progress_invites_to_start(self):
        self.tab("Progress")
        self.assertIn("No answers yet", self.page.locator("#progress").inner_text())

    def test_fits_the_window_without_sideways_scrolling(self):
        for w, h in ((1440, 900), (820, 1100), (390, 844)):
            self.page.set_viewport_size({"width": w, "height": h})
            for t in ("Explore", "Quiz", "Progress"):
                self.tab(t)
                over = self.page.evaluate("document.documentElement.scrollWidth - innerWidth")
                self.assertLessEqual(over, 0, f"{t} at {w}")
                if t != "Progress":
                    self.assertGreater(self.page.locator("#view canvas").bounding_box()["height"], 350)
                self.shot(f"7-{t.lower()}-{w}")
        self.assertEqual(self.errors, [])

    # ---- Online version, served as plain files from a sub-folder like GitHub Pages

    def open_online(self, context):
        base = "https://trainer.example/mucus-plug-trainer/"

        def serve(route):
            url = route.request.url.split("?")[0]
            f = ROOT / "app/public" / (url[len(base):] or "index.html")
            if url.startswith(base) and route.request.method == "GET" and f.is_file():
                route.fulfill(path=str(f))
            else:
                self.outside.append(f"{route.request.method} {url}")
                route.fulfill(status=404)
        context.route("https://trainer.example/**", serve)
        page = context.new_page()
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.on("console", lambda m: self.errors.append(m.text) if m.type == "error" else None)
        page.goto(base)
        page.wait_for_selector("body[data-ready='true']", timeout=30000)
        return page

    def test_online_version_keeps_answers_in_the_browser(self):
        context = self.browser.new_context(viewport={"width": 1440, "height": 900})
        self.addCleanup(context.close)
        page = self.open_online(context)
        self.assertIn("saved only in this browser", page.locator("footer").inner_text())
        page.get_by_role("tab", name="Quiz").click()
        ask = page.locator("#question").get_attribute("data-ask")
        page.locator(f"#answers [data-id='{ask}']").click()
        page.reload()
        page.wait_for_selector("body[data-ready='true']", timeout=30000)
        page.get_by_role("tab", name="Progress").click()
        self.assertIn("1 of 1 right", page.locator("#progress").inner_text())
        self.assertFalse(page.locator("#unsaved").is_visible())
        self.assertEqual((self.errors, self.outside), ([], []))

    def test_local_version_does_not_claim_browser_storage(self):
        self.assertNotIn("saved only in this browser", self.page.locator("footer").inner_text())


if __name__ == "__main__":
    unittest.main()
