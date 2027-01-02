"""Deterministic static site, JS syntax, SEO metadata, and script CLI checks."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"


class TestSiteAndSeo(unittest.TestCase):
    def test_required_seo_and_static_assets_exist(self):
        for fname in ("index.html", "app.js", "styles.css", "robots.txt", "sitemap.xml", "llms.txt"):
            path = SITE_DIR / fname
            self.assertTrue(path.is_file(), f"Missing site/{fname}")
            self.assertGreater(path.stat().st_size, 20, f"Empty site/{fname}")

    def test_index_html_meta_and_cookieless_hygiene(self):
        html = (SITE_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("<title>", html.lower())
        self.assertIn('name="description"', html.lower())
        self.assertNotIn("document.cookie", html.lower())
        self.assertNotIn("googletagmanager", html.lower())

    def test_sitemap_robots_llms_valid(self):
        sm = (SITE_DIR / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("<urlset", sm)
        self.assertIn("https://", sm)
        rb = (SITE_DIR / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Sitemap:", rb)
        ll = (SITE_DIR / "llms.txt").read_text(encoding="utf-8")
        self.assertGreater(len(ll.strip()), 30)

    def test_site_app_js_syntax(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        res = subprocess.run(["node", "--check", str(SITE_DIR / "app.js")], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, f"node --check failed: {res.stderr}")

    def test_build_pack_supports_out_flag(self):
        src = (REPO_ROOT / "scripts" / "build_pack.py").read_text(encoding="utf-8")
        self.assertIn("--out", src, "scripts/build_pack.py must support --out flag")


if __name__ == "__main__":
    unittest.main()
