"""The site carries no Perseus mark: the header shows a plain block in its place (README, "Changes made to the
upstream app", 17), and nothing in the frontend sources names the image."""
import os

from django.test import TestCase

import pinax_theme_bootstrap.conf  # noqa: F401  the theme's AppConf defaults, loaded before the page renders

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "static", "src")


class SiteBrandTests(TestCase):
    def test_the_header_shows_a_plain_block_and_no_image(self):
        for url in ("/library/", "/corpora/"):              # the home page hides the brand behind its own hero
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            header = r.content.decode().split("<header>")[1].split("</header>")[0]
            self.assertIn('class="brand-mark"', header, url)
            self.assertNotIn("<img", header, url)
            self.assertNotIn("running_man", header, url)
        home = self.client.get("/").content.decode()
        self.assertNotIn("running_man", home); self.assertNotIn("<img", home.split("<header>")[1].split("</header>")[0])

    def test_no_frontend_source_names_the_image(self):
        if not os.path.isdir(SRC):
            self.skipTest("frontend sources are not in this image")
        for root, _, files in os.walk(SRC):
            for f in files:
                self.assertFalse("running_man" in f, f)
                if f.endswith((".js", ".vue", ".scss", ".html")):
                    with open(os.path.join(root, f), encoding="utf-8", errors="replace") as fh:
                        self.assertNotIn("running_man", fh.read(), os.path.join(root, f))
