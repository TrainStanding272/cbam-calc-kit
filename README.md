# CBAM Calc Kit

Convert bulky EU 2026/1740 CBAM PDF annexes into instant shipment cost estimates. Compare EU default values (+10% 2026 mark-up) vs verified actual installation emissions in your browser or an offline Excel workbook (£24.99).

- **Free Web Calculator:** https://trainstanding272.github.io/cbam-calc-kit/
- **Importer Excel Pack (£24.99 one-off):** https://gumroad.com/l/eu-cbam-2026-1740-importer-calculator-pack

## What Is Included

1. **Free Client-Side Web Calculator (`site/`):**
   - Covers all 6 CBAM sectors: Iron & Steel, Aluminium, Cement, Fertilisers, Hydrogen, and Electricity.
   - Compares supplier verified actual embedded emissions against EU default values with 2026-2028+ phase-in markups.
   - Models the 2026-2034 EU ETS free-allocation phase-out schedule (2.5% CBAM factor in 2026 rising to 100% in 2034), benchmark deductions, and third-country carbon price credits.
   - Checks the 50-tonne cumulative mass de minimis threshold (Reg. (EU) 2025/2083).
   - 100% client-side with instant CSV export, zero backend, and zero PII.

2. **Offline Multi-Sheet Excel Pack (`scripts/build_pack.py`):**
   - Zero-macro `.xlsx` workbook (`Dashboard`, `CN_Code_Lookup`, `Shipment_Emissions`, `Phase_In_2026_2034`, `Supplier_Data_Log`) plus 1-page Quick-Start PDF guide.

## Disclaimer

Informational cost-modelling and planning tool only; not legal, customs, or tax advice. Always verify official CN codes, benchmarks, default values, and quarterly/annual declarations against EUR-Lex and your National Competent Authority.
