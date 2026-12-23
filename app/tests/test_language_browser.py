"""Vietnamese in the real app: nothing stays in English, the switch keeps the place, and everything still fits."""
import unittest

from browser_base import URL, Browser


class LanguageTest(Browser):
    def vietnamese(self):
        self.page.get_by_role("button", name="Tiếng Việt").click()
        self.page.wait_for_selector("html[lang=vi] body[data-ready='true']", timeout=30000)

    def missing(self):
        return self.page.evaluate("import('/js/i18n.js').then(m => [...m.missing])")

    def test_switching_keeps_the_place_and_the_choice(self):
        self.page.locator("#list [data-id='RB6']").click()
        self.vietnamese()
        self.assertIn("đỉnh thuỳ dưới", self.page.locator("#card h2").inner_text())
        self.assertIn("Phế quản thuỳ dưới phải", self.page.locator("#from").inner_text())
        self.page.reload()
        self.page.wait_for_selector("html[lang=vi] body[data-ready='true']", timeout=30000)  # remembered
        self.tab("Trắc nghiệm")
        self.page.get_by_role("button", name="English").click()
        self.page.wait_for_selector("html[lang=en] body[data-ready='true']", timeout=30000)
        self.assertTrue(self.page.locator("#quiz").is_visible())
        self.assertEqual(self.errors, [])

    def test_a_link_can_ask_for_vietnamese(self):
        self.page.goto(URL + "?lang=vi")
        self.page.wait_for_selector("html[lang=vi] body[data-ready='true']", timeout=30000)
        self.assertEqual(self.page.get_by_role("tab").all_inner_texts(), ["Khám phá", "Trắc nghiệm", "CT", "Tiến độ"])

    def test_every_card_is_translated(self):
        self.vietnamese()
        for name in ("Động mạch", "Tĩnh mạch", "Tim", "Mạch máu lớn"):
            self.page.get_by_label(name, exact=True).check()
        self.page.wait_for_selector("#view[data-organs='heart great'][data-vessels='artery vein']", timeout=20000)
        seen = set()
        for shape in ("Phế quản", "Phổi"):
            self.page.get_by_role("radio", name=shape, exact=True).check()
            self.page.wait_for_selector(f"#view[data-shape={'lungs' if shape == 'Phổi' else 'bronchi'}]", timeout=20000)
            for id in [b.get_attribute("data-id") for b in self.page.locator("#list button").all()]:
                if id in seen:
                    continue
                seen.add(id)
                self.page.locator(f"#list [data-id='{id}']").evaluate("b => b.click()")
                text = self.page.locator("#card").inner_text()
                for word in (" the ", " of people", "Arises", "Usual", "bronchus", "lobe", "segment ", "artery", "vein"):
                    self.assertNotIn(word, text, id)
        self.assertGreater(len(seen), 90)
        self.shot("31-vi-card")
        self.assertEqual(self.missing(), [])

    def test_credits_open_and_close_in_both_languages(self):
        """Asked for by the licences: authors, licences and changes can be read in the app itself, on every tab."""
        box = self.page.locator("#credits")
        for language, button, words in (("en", "Credits and licences", ("BodyParts3D, © The Database Center for Life Science", "AeroPath", "LIDC-IDRI", "National Cancer Institute", "Sonoda", "Changed:", "three.js")),
                                        ("vi", "Nguồn và giấy phép", ("BodyParts3D, © The Database Center for Life Science", "AeroPath", "LIDC-IDRI", "Viện Ung thư Quốc gia", "Sonoda", "Đã chỉnh sửa:", "three.js"))):
            if language == "vi":
                self.vietnamese()
            for tab in ("explore", "ct"):
                self.page.locator(f"[role=tab][data-tab={tab}]").click()
                self.assertFalse(box.is_visible())
                self.page.locator("footer").get_by_role("button", name=button).click()
                for w in words:
                    self.assertIn(w, box.inner_text(), language)
                self.page.keyboard.press("Escape") if tab == "ct" else box.get_by_role("button").first.click()
                self.assertFalse(box.is_visible())
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.page.locator("footer").get_by_role("button", name="Nguồn và giấy phép").click()
        b = box.bounding_box()
        self.assertTrue(b["x"] >= 0 and b["x"] + b["width"] <= 390 and b["y"] >= 0 and b["y"] + b["height"] <= 844, b)
        self.assertLessEqual(box.evaluate("d => d.scrollWidth - d.clientWidth"), 0)
        self.shot("36-vi-credits-phone")
        link = box.locator("a[href='licences.txt']").last
        self.assertIn("Yuki Sonoda", self.page.evaluate("u => fetch(u).then(r => r.text())", link.get_attribute("href")))
        self.assertEqual(self.missing(), [])
        self.assertEqual(self.errors, [])

    def test_quiz_progress_and_messages(self):
        self.vietnamese()
        self.tab("Trắc nghiệm")
        self.assertIn("dẫn khí cho phân thuỳ nào", self.page.locator("#question").inner_text())
        ask = self.page.locator("#question").get_attribute("data-ask")
        self.page.locator(f"#answers button:not([data-id='{ask}'])").first.click()
        self.assertIn("Chưa đúng", self.page.locator("#feedback").inner_text())
        self.shot("32-vi-quiz")
        self.assertEqual(self.wait_saved(1)[0]["seg"], ask)  # the same data in both languages
        self.tab("Tiến độ")
        self.assertIn("cần luyện", self.page.locator("#progress td.weak").first.get_attribute("data-weak"))
        self.shot("33-vi-progress")
        self.assertEqual(self.missing(), [])

    def test_lungs_vessels_heart_and_cut(self):
        self.vietnamese()
        self.page.get_by_role("radio", name="Phổi", exact=True).check()
        self.page.wait_for_selector("#view[data-shape=lungs]", timeout=20000)
        for name in ("Động mạch", "Tim", "Mạch máu lớn", "Lát cắt ngang"):
            self.page.get_by_label(name, exact=True).check()
        self.page.wait_for_selector("#cut[data-level]", timeout=20000)
        self.assertIn("Dưới carina", self.page.locator("#cutlevel").inner_text())
        self.assertIn("Động mạch chủ", self.page.locator("#cutparts").inner_text())
        seen = set()
        for where, tip in (("#view canvas", "#tip"), ("#cut canvas", "#cuttip")):
            box = self.page.locator(where).bounding_box()
            for i in range(1, 22):
                for j in range(1, 22):
                    self.page.mouse.move(box["x"] + box["width"] * i / 22, box["y"] + box["height"] * j / 22)
                    if self.page.locator(tip).is_visible():
                        seen.add(self.page.locator(tip).inner_text())
        self.assertTrue({"Khí quản", "Động mạch chủ", "Tim"} <= seen, sorted(seen))
        self.shot("34-vi-cut")
        self.assertEqual(self.missing(), [])

    def test_fits_on_a_phone_and_on_the_desk(self):
        self.vietnamese()
        for width in (390, 1000, 1440):
            self.page.set_viewport_size({"width": width, "height": 860})
            for tab in ("Khám phá", "Trắc nghiệm", "Tiến độ"):
                self.tab(tab)
                self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), width, (width, tab))
            b = self.page.locator("#language").bounding_box()
            self.assertTrue(b["x"] >= 0 and b["x"] + b["width"] <= width, width)
            self.tab("Khám phá")
            self.shot(f"35-vi-{width}")


if __name__ == "__main__":
    unittest.main()
