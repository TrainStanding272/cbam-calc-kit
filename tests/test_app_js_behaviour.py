#!/usr/bin/env python3
"""Real Node.js vm behavioural tests for cbam-calc-kit/site/app.js (Reg. 2023/956, 2025/2083, 2026/1740)."""

import json
from pathlib import Path
import shutil
import subprocess
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_JS = REPO_ROOT / "site" / "app.js"


@unittest.skipUnless(shutil.which("node") is not None, "node not available")
class CbamAppJsBehaviourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        script = r"""
const cbam = require(process.argv[1]);
const out = {
  steel49: cbam.calculateCbamLiability({ cnCode: "7208 51 20", quantity: 49, reportingYear: 2026, etsPriceEur: 80, dataMode: "default" }),
  steel51: cbam.calculateCbamLiability({ cnCode: "7208 51 20", quantity: 51, reportingYear: 2026, etsPriceEur: 80, dataMode: "default" }),
  h2_1t: cbam.calculateCbamLiability({ cnCode: "2804 10 00", quantity: 1, reportingYear: 2026, etsPriceEur: 80, dataMode: "default" }),
  elec_1mwh: cbam.calculateCbamLiability({ cnCode: "2716 00 00", quantity: 1, reportingYear: 2026, etsPriceEur: 80, dataMode: "default" }),
  steel60_2027: cbam.calculateCbamLiability({ cnCode: "7208 51 20", quantity: 60, reportingYear: 2027, etsPriceEur: 80, dataMode: "default" }),
  steel60_2028: cbam.calculateCbamLiability({ cnCode: "7208 51 20", quantity: 60, reportingYear: 2028, etsPriceEur: 80, dataMode: "default" }),
  steel60_2034: cbam.calculateCbamLiability({ cnCode: "7208 51 20", quantity: 60, reportingYear: 2034, etsPriceEur: 80, dataMode: "default" }),
};
process.stdout.write(JSON.stringify(out));
"""
        proc = subprocess.run(["node", "-e", script, str(APP_JS)], capture_output=True, text=True, check=True)
        cls.res = json.loads(proc.stdout)

    def test_de_minimis_50t_threshold_and_h2_electricity_exclusions(self) -> None:
        self.assertTrue(self.res["steel49"]["deMinimisExempt"])
        self.assertTrue(self.res["steel49"]["massExemptEligible"])
        self.assertGreater(self.res["steel49"]["netLiabilityEur"], 0)
        self.assertFalse(self.res["steel51"]["deMinimisExempt"])
        self.assertGreater(self.res["steel51"]["netLiabilityEur"], self.res["steel49"]["netLiabilityEur"])
        # Hydrogen & Electricity are NEVER exempt under the 50t mass rule
        self.assertFalse(self.res["h2_1t"]["massExemptEligible"])
        self.assertFalse(self.res["h2_1t"]["deMinimisExempt"])
        self.assertFalse(self.res["elec_1mwh"]["massExemptEligible"])
        self.assertFalse(self.res["elec_1mwh"]["deMinimisExempt"])

    def test_default_markup_and_phase_in_2026_to_2034(self) -> None:
        self.assertEqual(self.res["steel51"]["cbamFactorPct"], 2.5)
        self.assertEqual(self.res["steel51"]["defaultMarkupPct"], 10)
        self.assertEqual(self.res["steel60_2027"]["cbamFactorPct"], 5)
        self.assertEqual(self.res["steel60_2027"]["defaultMarkupPct"], 20)
        self.assertEqual(self.res["steel60_2028"]["cbamFactorPct"], 10)
        self.assertEqual(self.res["steel60_2028"]["defaultMarkupPct"], 30)
        self.assertEqual(self.res["steel60_2034"]["cbamFactorPct"], 100)
        self.assertEqual(self.res["steel60_2034"]["freeAllocPct"], 0)
        self.assertGreater(self.res["steel60_2034"]["netLiabilityEur"], self.res["steel60_2028"]["netLiabilityEur"])


if __name__ == "__main__":
    unittest.main()
