# AGENTS.md — CBAM Calc Kit

Repo-level rules for AI coding agents working in `TrainStanding272/cbam-calc-kit`.

## 1. Strict Industry & Brand Isolation
- Completely standalone venture repository. Zero links, emails, slugs, or references to unrelated brands or repositories.
- Support URL: `https://github.com/TrainStanding272/cbam-calc-kit/issues`.

## 2. Zero-PII & Security Guardrails
- 100% client-side static tool (`site/`); zero backend, zero uploads, zero cookies, privacy-first cookieless counts only, and zero personal emails, Drive/Docs/Sheets links, or API tokens committed to git.
- Keep the informational non-legal, non-customs, and non-tax planning disclaimer visible on the site, PDF guide, workbook, and Gumroad listing.

## 3. Workbook, Truth-Table & Formula Quality
- Build macro-free `.xlsx` only via stdlib `PureOoxmlBuilder` in `scripts/build_pack.py` (5 sheets: `Dashboard`, `CN_Code_Lookup`, `Shipment_Emissions`, `Phase_In_2026_2034`, `Supplier_Data_Log`).
- Assert zero `_xlfn.` prefixes, zero forbidden Excel 365 dynamic functions, and recalculate via LibreOffice headless (`libreoffice --headless --convert-to xlsx` / `soffice`) with zero error tokens (`#REF!`, `#NAME?`, `#VALUE!`, `#DIV/0!`, `#N/A`, `#NUM!`, `Err:`).
- Keep Reg. (EU) 2023/956, Reg. (EU) 2025/2083 (50-tonne / 50t cumulative mass de minimis threshold excluding Hydrogen and Electricity), and Reg. (EU) 2026/1740 (+10% 2026, +20% 2027, +30% 2028+ default-value mark-ups; 2026–2034 CBAM phase-in 2.5% to 100% and EU ETS free-allocation phase-out) aligned across `scripts/build_pack.py` (`CN_ROWS`, `PHASE_IN_ROWS`) and `site/app.js` (`CN_CATALOG`, `CBAM_PHASE_IN`).

## 4. Plain British English Copy & Listing Gate
- Write buyer-facing docs, site copy, and Gumroad metadata in plain British English.
- Zero em-dashes (`—`) or en-dashes (`–`) in Gumroad name, summary, or receipt text; all 5 Discover tags `<= 19` chars.

## 5. Token-Burn Hygiene & Verification
- Pipe verbose build/test output through `tail -n 30` or failure `grep`. Use `.antigravityignore`, `docs/CODEBASE_MAP.md`, and git-ignored `HANDOFF.md` (copied from `HANDOFF.md.example`).
- Verify before pushing: `python3 scripts/generate_codebase_map.py --check && python3 -m unittest discover -s tests -q | tail -n 20`.
