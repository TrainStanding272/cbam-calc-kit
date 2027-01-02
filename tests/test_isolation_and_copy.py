"""Deterministic PII, brand isolation, and Gumroad copy humanisation tests."""

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
FORBIDDEN_PII = (
    "docs.google.com/spreadsheets",
    "drive.google.com",
    "docs.google.com/document",
    "proton.me",
)
EM_DASH_RE = re.compile(r"\u2014| -- ")
SECRET_RE = re.compile(r"(?:sk-ant-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,})")
AI_BUZZ_RE = re.compile(
    r"\b(?:delve|leverage|seamless(?:ly)?|unlock your|streamline|empower(?:s|ing)?|game[- ]?changer|synergy)\b",
    re.I,
)


class TestIsolationAndCopy(unittest.TestCase):
    def test_product_meta_copy_and_tags(self):
        meta = json.loads((REPO_ROOT / "product_meta.json").read_text(encoding="utf-8"))
        for key in ("name", "custom_summary", "custom_receipt_text", "support_url", "site_url"):
            self.assertTrue(meta.get(key), f"Missing product_meta.{key}")
        self.assertIsNone(EM_DASH_RE.search(meta["name"]), "Em-dash in name")
        self.assertIsNone(EM_DASH_RE.search(meta["custom_summary"]), "Em-dash in custom_summary")
        self.assertIsNone(AI_BUZZ_RE.search(meta["custom_summary"]), "AI buzzword in custom_summary")
        tags = meta.get("tags", [])
        self.assertLessEqual(len(tags), 5, "Expected <= 5 Discover tags")
        for tag in tags:
            self.assertLessEqual(len(tag), 19, f"Tag too long (>19 chars): {tag!r}")
        self.assertIn("github.com/TrainStanding272/", meta["support_url"])
        self.assertTrue(meta["support_url"].endswith("/issues"))

    def test_zero_pii_or_secrets_in_tracked_sources(self):
        for p in sorted(REPO_ROOT.rglob("*")):
            if not p.is_file() or any(part in (".git", "dist", "build", "__pycache__", "tests") for part in p.parts):
                continue
            if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".zip", ".xlsx", ".pdf", ".svg", ".ico"):
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            low = text.lower()
            for tok in FORBIDDEN_PII:
                self.assertNotIn(tok, low, f"Forbidden token {tok!r} in {p.relative_to(REPO_ROOT)}")
            self.assertIsNone(SECRET_RE.search(text), f"Secret token pattern in {p.relative_to(REPO_ROOT)}")
            for em in EMAIL_RE.findall(text):
                self.assertNotIn("@gmail.com", em.lower(), f"Personal email in {p.relative_to(REPO_ROOT)}: {em}")
                self.assertNotIn("@hotmail.", em.lower(), f"Personal email in {p.relative_to(REPO_ROOT)}: {em}")
                self.assertNotIn("@yahoo.", em.lower(), f"Personal email in {p.relative_to(REPO_ROOT)}: {em}")


if __name__ == "__main__":
    unittest.main()
