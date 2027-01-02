#!/usr/bin/env python3
"""Offline tests for product_meta.json, publish_gumroad.py, and CBAM JS/Python parity."""

import ast
import json
from pathlib import Path
import shutil
import subprocess
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent


class PublishGumroadAndParityTests(unittest.TestCase):
    def test_product_meta_copy_and_tags_gate(self) -> None:
        meta = json.loads((REPO_ROOT / "product_meta.json").read_text(encoding="utf-8"))
        for key in ("name", "custom_summary", "custom_receipt_text"):
            val = str(meta.get(key) or "")
            self.assertTrue(val.strip(), f"Missing product_meta.json[{key}]")
            self.assertNotIn("\u2014", val, f"Em-dash forbidden in {key}")
            self.assertNotIn("\u2013", val, f"En-dash forbidden in {key}")
        self.assertGreater(int(meta.get("price_pence") or 0), 0)
        tags = meta.get("tags") or []
        self.assertEqual(len(tags), 5)
        for tag in tags:
            self.assertLessEqual(len(tag), 19, f"Tag exceeds 19 chars: {tag!r}")
        blob = json.dumps(meta).lower()
        self.assertNotIn("ukfinancetemplates", blob)
        self.assertNotIn("eudr-geo-kit", blob)
        self.assertNotIn("pay-parity-eu-kit", blob)

    def test_publish_gumroad_script_static_safety(self) -> None:
        src = (REPO_ROOT / "scripts" / "publish_gumroad.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        classes = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
        self.assertIn("GumroadClient", classes)
        self.assertIn("DESCRIPTION_HTML", src)
        self.assertNotIn("ukfinancetemplates", src.lower())
        proc = subprocess.run(
            ["python3", str(REPO_ROOT / "scripts" / "publish_gumroad.py"), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        env = {k: v for k, v in __import__("os").environ.items() if k != "GUMROAD_ACCESS_TOKEN"}
        dry = subprocess.run(
            ["python3", str(REPO_ROOT / "scripts" / "publish_gumroad.py"), "--dry-run"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertEqual(json.loads(dry.stdout)["status"], "DRY_RUN_OK")

    @unittest.skipUnless(shutil.which("node") is not None, "node not available")
    def test_site_app_js_statutory_cbam_parity(self) -> None:
        js_path = REPO_ROOT / "site" / "app.js"
        proc = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        js_txt = js_path.read_text(encoding="utf-8")
        bp_txt = (REPO_ROOT / "scripts" / "build_pack.py").read_text(encoding="utf-8")
        for marker in ("CN_CATALOG", "CBAM_PHASE_IN", "2026", "2034", "50"):
            self.assertIn(marker, js_txt, f"Missing {marker} in site/app.js")
        for marker in ("CN_ROWS", "PHASE_IN_ROWS", "2026", "2034", "50"):
            self.assertIn(marker, bp_txt, f"Missing {marker} in scripts/build_pack.py")
        for rate in ("0.1", "0.2", "0.3"):
            self.assertIn(rate, js_txt)
            self.assertIn(rate, bp_txt)


if __name__ == "__main__":
    unittest.main()
