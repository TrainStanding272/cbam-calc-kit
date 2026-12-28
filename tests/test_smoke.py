"""Deterministic smoke, isolation, formula, and JS tests for CBAM Calc Kit."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
BANNED_TERMS = (
    "antigravity",
    "watch_new",
    "rework",
    "6-hour",
    "audited go",
    "uk finance",
    "ukfinancetemplates",
    "agent-rules-kit",
    "agentrules",
    "docs.google.com",
    "drive.google.com",
)
EXCEL_ERR_TOKENS = ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!", "Err:")
FORBIDDEN_FN_RE = re.compile(
    r"\b(XLOOKUP|XMATCH|IFS|MAXIFS|MINIFS|SWITCH|TEXTJOIN|LET|LAMBDA|FILTER|UNIQUE|SORT|ARRAYFORMULA)\s*\(",
    re.IGNORECASE,
)


class TestCbamCalcKitSmoke(unittest.TestCase):
    def test_required_static_files_exist(self) -> None:
        required = (
            "site/index.html",
            "site/styles.css",
            "site/app.js",
            "site/sitemap.xml",
            "site/robots.txt",
            "site/llms.txt",
            "site/4e9a2b7c8d1f43a59c6e0b1d2f4a8e3c.txt",
            "README.md",
            "PACK_README.md",
            "product_meta.json",
            "scripts/build_pack.py",
            "scripts/publish_gumroad.py",
            "scripts/indexnow_ping.py",
        )
        for rel in required:
            p = REPO_ROOT / rel
            self.assertTrue(p.exists(), f"Missing required file: {rel}")
            self.assertGreater(p.stat().st_size, 0, f"Empty required file: {rel}")

        sm_root = ET.parse(REPO_ROOT / "site" / "sitemap.xml").getroot()
        self.assertTrue(sm_root.tag.endswith("urlset"))

    def test_strict_isolation_and_no_banned_terms(self) -> None:
        scan_targets: list[Path] = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "PACK_README.md",
            REPO_ROOT / "product_meta.json",
            REPO_ROOT / "scripts" / "build_pack.py",
            REPO_ROOT / "scripts" / "publish_gumroad.py",
        ]
        scan_targets.extend(p for p in (REPO_ROOT / "site").rglob("*") if p.is_file())
        for path in scan_targets:
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for term in BANNED_TERMS:
                self.assertNotIn(term, text, f"Found banned term '{term}' in {path.relative_to(REPO_ROOT)}")

    def test_product_meta_locked_spec_and_clean_copy(self) -> None:
        meta = json.loads((REPO_ROOT / "product_meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["slug"], "eu-cbam-2026-1740-importer-calculator-pack")
        self.assertEqual(meta["name"], "EU CBAM 2026 Importer Emissions & Default-Value Calculator Pack")
        self.assertEqual(meta["price_pence"], 2499)
        self.assertEqual(meta["currency"], "gbp")
        self.assertEqual(len(meta["tags"]), 5)
        for tag in meta["tags"]:
            self.assertLessEqual(len(tag), 19, f"Tag too long: {tag}")
        for field in ("name", "custom_summary", "custom_receipt_text"):
            val = meta[field]
            self.assertNotIn("\u2014", val, f"Em-dash found in {field}")
            self.assertNotIn("\u2013", val, f"En-dash found in {field}")

    def test_js_cbam_calculator_all_sectors_and_csv(self) -> None:
        subprocess.check_call(["node", "--check", str(REPO_ROOT / "site" / "app.js")])
        js = (
            "const m = require('./site/app.js');"
            "const steel = m.calculateCbamLiability({cnCode:'7208 51 20', reportingYear:2026, quantity:250, dataMode:'default', applyDefaultMarkup:true, etsPriceEur:75});"
            "if (Math.abs(steel.netLiabilityEur - 16575) > 0.01) throw new Error('Steel net mismatch: ' + steel.netLiabilityEur);"
            "if (Math.abs(steel.potentialSupplierSavingEur - 3900) > 0.01) throw new Error('Saving mismatch: ' + steel.potentialSupplierSavingEur);"
            "const h2 = m.calculateCbamLiability({cnCode:'2804 10 00', reportingYear:2034, quantity:10, dataMode:'actual', applyDefaultMarkup:false, etsPriceEur:80});"
            "if (h2.deMinimisExempt) throw new Error('H2 must not be mass-exempt');"
            "if (Math.abs(h2.netLiabilityEur - 7880) > 0.01) throw new Error('H2 2034 mismatch: ' + h2.netLiabilityEur);"
            "const small = m.calculateCbamLiability({cnCode:'2523 10 00', reportingYear:2026, quantity:40, dataMode:'default'});"
            "if (!small.deMinimisExempt) throw new Error('40t cement should flag de minimis check');"
            "const csv = m.buildCsvExport(steel);"
            "if (!csv.includes('2034,100,0,30,')) throw new Error('CSV projection missing 2034 row');"
            "console.log('OK');"
        )
        out = subprocess.check_output(["node", "-e", js], cwd=REPO_ROOT, text=True).strip()
        self.assertEqual(out, "OK")

    def test_build_pack_xlsx_formulas_and_libreoffice_recalc(self) -> None:
        with tempfile.TemporaryDirectory(prefix="cbam_build_") as tmp:
            out_dir = Path(tmp) / "dist"
            subprocess.check_call(
                [sys.executable, str(REPO_ROOT / "scripts" / "build_pack.py"), "--out", str(out_dir)],
                cwd=REPO_ROOT,
            )
            xlsx_path = out_dir / "EU_CBAM_2026_1740_Importer_Calculator_Pack.xlsx"
            zip_path = out_dir / "eu-cbam-2026-1740-importer-calculator-pack-v1.0.zip"
            pdf_path = out_dir / "QuickStart_CBAM_Calc_Kit.pdf"
            self.assertTrue(xlsx_path.exists())
            self.assertTrue(zip_path.exists())
            self.assertTrue(pdf_path.exists())
            self.assertTrue((out_dir / "cover_main.jpg").exists())
            self.assertTrue((out_dir / "cover_preview.jpg").exists())
            self.assertTrue((out_dir / "thumb.jpg").exists())

            with zipfile.ZipFile(zip_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("README.md", names)
                self.assertIn(xlsx_path.name, names)
                self.assertIn(pdf_path.name, names)

            formula_count = 0
            with zipfile.ZipFile(xlsx_path, "r") as zf:
                self.assertIsNone(zf.testzip())
                names = set(zf.namelist())
                ws_files = sorted(n for n in names if n.startswith("xl/worksheets/") and n.endswith(".xml"))
                self.assertEqual(len(ws_files), 5)
                for ws in ws_files:
                    raw = zf.read(ws)
                    txt = raw.decode("utf-8", errors="ignore")
                    self.assertNotIn("_xlfn.", txt)
                    root = ET.fromstring(raw)
                    for el in root.iter():
                        tag = el.tag.rsplit("}", 1)[-1]
                        if tag == "f":
                            formula_count += 1
                            ftxt = "".join(el.itertext()).strip()
                            self.assertIsNone(FORBIDDEN_FN_RE.search(ftxt), f"Forbidden fn in {ws}: {ftxt}")
                        elif tag == "c":
                            cell_t = el.attrib.get("t", "")
                            self.assertNotEqual(cell_t, "e", f"Error cell in {ws}: {el.attrib.get('r')}")
            self.assertGreater(formula_count, 200)

            lo_bin = shutil.which("libreoffice") or shutil.which("soffice")
            if lo_bin:
                recalc_dir = Path(tmp) / "recalc"
                recalc_dir.mkdir()
                subprocess.check_call(
                    [lo_bin, "--headless", "--convert-to", "xlsx", "--outdir", str(recalc_dir), str(xlsx_path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                recalc_xlsx = recalc_dir / xlsx_path.name
                self.assertTrue(recalc_xlsx.exists())
                with zipfile.ZipFile(recalc_xlsx, "r") as zf:
                    for n in zf.namelist():
                        if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                            txt = zf.read(n).decode("utf-8", errors="ignore")
                            for tok in EXCEL_ERR_TOKENS:
                                self.assertNotIn(tok, txt, f"Recalc error {tok} in {n}")
                try:
                    import openpyxl
                    wb = openpyxl.load_workbook(recalc_xlsx, data_only=True)
                    total_mass = wb["Dashboard"]["C9"].value
                    net_eur = wb["Dashboard"]["C15"].value
                    sup_verified = wb["Dashboard"]["C16"].value
                    self.assertAlmostEqual(float(total_mass), 1050.0, places=2)
                    self.assertAlmostEqual(float(net_eur), 37771.33, places=1)
                    self.assertEqual(int(sup_verified), 1)
                except ImportError:
                    pass


if __name__ == "__main__":
    unittest.main()
