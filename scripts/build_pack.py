#!/usr/bin/env python3
"""Deterministically build the CBAM Calc Kit multi-sheet Excel workbook, PDF guide, ZIP, and Gumroad images."""

from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
import zipfile

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
ZIP_NAME = "eu-cbam-2026-1740-importer-calculator-pack-v1.0.zip"
XLSX_NAME = "EU_CBAM_2026_1740_Importer_Calculator_Pack.xlsx"
PDF_NAME = "QuickStart_CBAM_Calc_Kit.pdf"

CN_ROWS = [
    ("7207 11 14", "Iron & Steel", "Semi-finished carbon steel billets (<0.25% C)", "t", 1.92, 0.28, "No", 1.370),
    ("7208 51 20", "Iron & Steel", "Hot-rolled flat steel products (>10mm)", "t", 2.08, 0.32, "No", 1.440),
    ("7214 20 00", "Iron & Steel", "Concrete reinforcing bars (Rebar)", "t", 1.85, 0.35, "No", 1.310),
    ("7306 30 77", "Iron & Steel", "Welded circular steel tubes and pipes", "t", 2.15, 0.36, "No", 1.480),
    ("7601 10 00", "Aluminium", "Unwrought unalloyed primary aluminium", "t", 1.72, 6.45, "No", 1.464),
    ("7604 21 00", "Aluminium", "Aluminium alloy hollow profiles", "t", 2.12, 6.80, "No", 1.650),
    ("7606 12 92", "Aluminium", "Aluminium alloy plates, sheets and strip", "t", 2.05, 6.50, "No", 1.600),
    ("2523 10 00", "Cement", "Cement clinker", "t", 0.84, 0.08, "Yes", 0.766),
    ("2523 29 00", "Cement", "Grey Portland cement", "t", 0.78, 0.09, "Yes", 0.693),
    ("3102 10 10", "Fertilisers", "Urea (>45% nitrogen by weight)", "t", 1.88, 0.14, "Yes", 1.560),
    ("3102 30 90", "Fertilisers", "Ammonium nitrate", "t", 2.34, 0.16, "Yes", 1.920),
    ("3105 20 10", "Fertilisers", "Mineral NPK fertilisers (>10% N)", "t", 1.95, 0.15, "Yes", 1.620),
    ("2804 10 00", "Hydrogen", "Hydrogen (grey SMR default)", "t", 9.85, 0.45, "No", 6.840),
    ("2716 00 00", "Electricity", "Electrical energy (MWh grid default)", "MWh", 0.46, 0.00, "No", 0.376),
]

PHASE_IN_ROWS = [
    (2026, 0.025, 0.10),
    (2027, 0.050, 0.20),
    (2028, 0.100, 0.30),
    (2029, 0.225, 0.30),
    (2030, 0.485, 0.30),
    (2031, 0.610, 0.30),
    (2032, 0.735, 0.30),
    (2033, 0.860, 0.30),
    (2034, 1.000, 0.30),
]


def _col_letter(idx: int) -> str:
    out = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        out = chr(65 + rem) + out
    return out


class PureOoxmlBuilder:
    """Minimal deterministic stdlib OOXML .xlsx builder supporting formulas & styles."""

    def __init__(self) -> None:
        self.sheets: list[tuple[str, dict[tuple[int, int], tuple[str, object, int]], dict[int, float]]] = []

    def add_sheet(self, name: str, widths: dict[int, float] | None = None) -> int:
        self.sheets.append((name, {}, widths or {}))
        return len(self.sheets) - 1

    def set_cell(self, sheet_idx: int, row: int, col: int, value: object, style: int = 0) -> None:
        _, cells, _ = self.sheets[sheet_idx]
        if isinstance(value, str) and value.startswith("="):
            cells[(row, col)] = ("f", value[1:], style)
        elif isinstance(value, bool):
            cells[(row, col)] = ("n", 1 if value else 0, style)
        elif isinstance(value, (int, float)):
            cells[(row, col)] = ("n", value, style)
        else:
            cells[(row, col)] = ("s", str(value), style)

    def write(self, out_path: Path) -> Path:
        shared_strings: list[str] = []
        ss_map: dict[str, int] = {}

        def intern(s: str) -> int:
            if s not in ss_map:
                ss_map[s] = len(shared_strings)
                shared_strings.append(s)
            return ss_map[s]

        ws_xmls: list[str] = []
        for _, cells, widths in self.sheets:
            max_row = max((r for r, _ in cells), default=1)
            cols_xml = ""
            if widths:
                col_defs = "".join(
                    f'<col min="{c}" max="{c}" width="{w:.2f}" customWidth="1"/>'
                    for c, w in sorted(widths.items())
                )
                cols_xml = f"<cols>{col_defs}</cols>"

            by_row: dict[int, list[tuple[int, tuple[str, object, int]]]] = {}
            for (r, c), payload in cells.items():
                by_row.setdefault(r, []).append((c, payload))

            row_parts: list[str] = []
            for r in range(1, max_row + 1):
                items = sorted(by_row.get(r, []), key=lambda x: x[0])
                if not items:
                    continue
                c_parts: list[str] = []
                for c, (kind, val, style) in items:
                    ref = f"{_col_letter(c)}{r}"
                    s_attr = f' s="{style}"' if style else ""
                    if kind == "f":
                        c_parts.append(f'<c r="{ref}"{s_attr}><f>{xml_escape(str(val))}</f></c>')
                    elif kind == "n":
                        c_parts.append(f'<c r="{ref}"{s_attr}><v>{val}</v></c>')
                    else:
                        idx = intern(str(val))
                        c_parts.append(f'<c r="{ref}" t="s"{s_attr}><v>{idx}</v></c>')
                row_parts.append(f'<row r="{r}">{"".join(c_parts)}</row>')

            ws_xmls.append(
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'{cols_xml}<sheetData>{"".join(row_parts)}</sheetData></worksheet>'
            )

        ss_items = "".join(f"<si><t>{xml_escape(s)}</t></si>" for s in shared_strings)
        shared_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            f'count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">{ss_items}</sst>'
        )

        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<numFmts count="3">'
            '<numFmt numFmtId="164" formatCode="€#,##0.00"/>'
            '<numFmt numFmtId="165" formatCode="0.0%"/>'
            '<numFmt numFmtId="166" formatCode="#,##0.000"/>'
            '</numFmts>'
            '<fonts count="3">'
            '<font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '<font><b/><sz val="14"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'
            '</fonts>'
            '<fills count="4">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF0F766E"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFF0FDFA"/></patternFill></fill>'
            '</fills>'
            '<borders count="2">'
            '<border><left/><right/><top/><bottom/><diagonal/></border>'
            '<border><left style="thin"><color rgb="FFCBD5E1"/></left><right style="thin"><color rgb="FFCBD5E1"/></right>'
            '<top style="thin"><color rgb="FFCBD5E1"/></top><bottom style="thin"><color rgb="FFCBD5E1"/></bottom><diagonal/></border>'
            '</borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="7">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'  # 0 default
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>'  # 1 header
            '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>'  # 2 title
            '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'  # 3 EUR
            '<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'  # 4 %
            '<xf numFmtId="166" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'  # 5 3dp
            '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1"/>'  # 6 highlight
            '</cellXfs>'
            '</styleSheet>'
        )

        wb_sheets = "".join(
            f'<sheet name="{xml_escape(name)}" sheetId="{idx + 1}" r:id="rId{idx + 1}"/>'
            for idx, (name, _, _) in enumerate(self.sheets)
        )
        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{wb_sheets}</sheets>'
            '<calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>'
        )

        wb_rels = "".join(
            f'<Relationship Id="rId{idx + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx + 1}.xml"/>'
            for idx in range(len(self.sheets))
        )
        n = len(self.sheets)
        wb_rels += (
            f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            f'<Relationship Id="rId{n + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
        )
        wb_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{wb_rels}</Relationships>'
        )

        root_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            '</Relationships>'
        )

        ws_overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{idx + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for idx in range(len(self.sheets))
        )
        content_types_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            f'{ws_overrides}'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
            '</Types>'
        )

        core_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            '<dc:title>EU CBAM 2026/1740 Importer Emissions &amp; Default-Value Calculator Pack</dc:title>'
            '<dc:creator>CBAM Calc Kit</dc:creator>'
            '</cp:coreProperties>'
        )
        app_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            '<Application>CBAM Calc Kit</Application></Properties>'
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            def put(arc: str, txt: str) -> None:
                info = zipfile.ZipInfo(arc, date_time=(2026, 12, 28, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, txt.encode("utf-8"))

            put("[Content_Types].xml", content_types_xml)
            put("_rels/.rels", root_rels_xml)
            put("docProps/core.xml", core_xml)
            put("docProps/app.xml", app_xml)
            put("xl/workbook.xml", workbook_xml)
            put("xl/_rels/workbook.xml.rels", wb_rels_xml)
            put("xl/styles.xml", styles_xml)
            put("xl/sharedStrings.xml", shared_xml)
            for idx, ws_xml in enumerate(ws_xmls):
                put(f"xl/worksheets/sheet{idx + 1}.xml", ws_xml)
        return out_path


def build_workbook(out_path: Path) -> Path:
    wb = PureOoxmlBuilder()
    s_dash = wb.add_sheet("Dashboard", {1: 4, 2: 40, 3: 28, 4: 34})
    s_cn = wb.add_sheet("CN_Code_Lookup", {1: 14, 2: 16, 3: 44, 4: 8, 5: 18, 6: 18, 7: 16, 8: 18})
    s_ship = wb.add_sheet("Shipment_Emissions", {i: 16 for i in range(1, 19)})
    s_phase = wb.add_sheet("Phase_In_2026_2034", {1: 10, 2: 16, 3: 18, 4: 18, 5: 22, 6: 22})
    s_sup = wb.add_sheet("Supplier_Data_Log", {i: 20 for i in range(1, 10)})

    # 1. Dashboard
    wb.set_cell(s_dash, 1, 2, "EU CBAM 2026/1740 Importer Emissions & Certificate Calculator", 2)
    wb.set_cell(s_dash, 2, 2, "Informational planning model only; not legal, customs, or tax advice. Reg. (EU) 2023/956 & 2026/1740.", 0)
    wb.set_cell(s_dash, 3, 2, "Assumptions & Global Controls", 1)
    wb.set_cell(s_dash, 3, 3, "Value", 1)
    wb.set_cell(s_dash, 3, 4, "Notes", 1)

    wb.set_cell(s_dash, 4, 2, "Reporting Year (2026-2034)", 6)
    wb.set_cell(s_dash, 4, 3, 2026, 6)
    wb.set_cell(s_dash, 4, 4, "Select 2026 to 2034 for CBAM phase-in factor", 0)

    wb.set_cell(s_dash, 5, 2, "EU ETS Carbon Price (EUR/tCO2e)", 6)
    wb.set_cell(s_dash, 5, 3, 75, 3)
    wb.set_cell(s_dash, 5, 4, "Weekly/quarterly EU ETS reference price", 0)

    wb.set_cell(s_dash, 6, 2, "Apply Reg. 2026/1740 Default Markup", 6)
    wb.set_cell(s_dash, 6, 3, "Yes", 6)
    wb.set_cell(s_dash, 6, 4, "+10% in 2026, +20% in 2027, +30% from 2028", 0)

    wb.set_cell(s_dash, 8, 2, "Portfolio KPI Summary", 1)
    wb.set_cell(s_dash, 8, 3, "Output", 1)
    wb.set_cell(s_dash, 8, 4, "Basis", 1)

    kpis = [
        (9, "Total Imported Mass (t / MWh)", "=SUM(Shipment_Emissions!D5:D24)", 5, "Sum of Shipment_Emissions quantities"),
        (10, "50-Tonne De Minimis Check (Reg. 2025/2083)", '=IF(C9<50,"Under 50t Mass Threshold (Check Scope)","In CBAM Scope (>=50t)")', 0, "Excludes Hydrogen & Electricity"),
        (11, "Total Embedded Emissions (tCO2e)", "=SUM(Shipment_Emissions!L5:L24)", 5, "Quantity x Effective Specific Intensity"),
        (12, "Total CBAM Certificates Required", "=SUM(Shipment_Emissions!O5:O24)", 5, "After EU ETS free-allocation benchmark credit"),
        (13, "Gross Certificate Cost (EUR)", "=SUM(Shipment_Emissions!P5:P24)", 3, "Certificates x EU ETS Carbon Price"),
        (14, "Origin Carbon Price Credits (EUR)", "=SUM(Shipment_Emissions!Q5:Q24)", 3, "Art. 9 deductible carbon price paid"),
        (15, "Net Estimated CBAM Liability (EUR)", "=SUM(Shipment_Emissions!R5:R24)", 3, "Gross Cost minus Origin Credits"),
        (16, "Suppliers Verified Count", '=COUNTIF(Supplier_Data_Log!F5:F24,"Verified")', 0, "Verified installation operator reports"),
        (17, "Suppliers Pending Data Count", '=COUNTIF(Supplier_Data_Log!F5:F24,"Pending")', 0, "Awaiting supplier actual emissions data"),
    ]
    for row, lbl, formula, st, note in kpis:
        wb.set_cell(s_dash, row, 2, lbl, 6)
        wb.set_cell(s_dash, row, 3, formula, st)
        wb.set_cell(s_dash, row, 4, note, 0)

    # 2. CN_Code_Lookup
    wb.set_cell(s_cn, 1, 1, "CBAM CN Code Reference Table (Indicative Defaults & EU ETS Benchmarks)", 2)
    cn_headers = ["CN Code", "Sector", "Description", "Unit", "Default Direct", "Default Indirect", "Include Indirect", "ETS Benchmark"]
    for idx, h in enumerate(cn_headers, start=1):
        wb.set_cell(s_cn, 4, idx, h, 1)
    for r_off, row_vals in enumerate(CN_ROWS, start=5):
        for c_off, val in enumerate(row_vals, start=1):
            st = 5 if c_off in (5, 6, 8) else 0
            wb.set_cell(s_cn, r_off, c_off, val, st)

    # 3. Shipment_Emissions
    wb.set_cell(s_ship, 1, 1, "CBAM Shipment Embedded Emissions & Certificate Liability Log", 2)
    ship_headers = [
        "Shipment Ref", "CN Code", "Data Basis", "Quantity", "Sector",
        "Override Direct", "Override Indirect", "ETS Benchmark", "Markup %", "Effective Intensity",
        "Free Alloc %", "Total tCO2e", "Free Alloc Credit/u", "Origin Price EUR/t",
        "Certificates Req", "Gross Cost EUR", "Origin Credit EUR", "Net Liability EUR",
    ]
    for idx, h in enumerate(ship_headers, start=1):
        wb.set_cell(s_ship, 4, idx, h, 1)

    sample_shipments = [
        ("SHP-001", "7208 51 20", "Default", 250, 0, 0, 0),
        ("SHP-002", "7601 10 00", "Actual", 120, 1.65, 6.10, 8),
        ("SHP-003", "2523 10 00", "Default", 500, 0, 0, 0),
        ("SHP-004", "3102 10 10", "Default", 180, 0, 0, 0),
    ]
    for r in range(5, 25):
        idx = r - 5
        if idx < len(sample_shipments):
            ref, cn, basis, qty, ov_d, ov_i, orig_p = sample_shipments[idx]
            wb.set_cell(s_ship, r, 1, ref, 0)
            wb.set_cell(s_ship, r, 2, cn, 0)
            wb.set_cell(s_ship, r, 3, basis, 0)
            wb.set_cell(s_ship, r, 4, qty, 5)
            wb.set_cell(s_ship, r, 6, ov_d, 5)
            wb.set_cell(s_ship, r, 7, ov_i, 5)
            wb.set_cell(s_ship, r, 14, orig_p, 3)
        else:
            wb.set_cell(s_ship, r, 1, "", 0)
            wb.set_cell(s_ship, r, 2, "", 0)
            wb.set_cell(s_ship, r, 3, "Default", 0)
            wb.set_cell(s_ship, r, 4, 0, 5)
            wb.set_cell(s_ship, r, 6, 0, 5)
            wb.set_cell(s_ship, r, 7, 0, 5)
            wb.set_cell(s_ship, r, 14, 0, 3)

        wb.set_cell(s_ship, r, 5, f'=IF(B{r}="","",VLOOKUP(B{r},CN_Code_Lookup!$A$5:$H$18,2,FALSE))', 0)
        wb.set_cell(s_ship, r, 8, f'=IF(B{r}="",0,VLOOKUP(B{r},CN_Code_Lookup!$A$5:$H$18,8,FALSE))', 5)
        wb.set_cell(s_ship, r, 9, f'=IF(B{r}="",0,IF(AND(C{r}="Default",Dashboard!$C$6="Yes"),VLOOKUP(Dashboard!$C$4,Phase_In_2026_2034!$A$5:$D$13,4,FALSE),0))', 4)
        wb.set_cell(
            s_ship,
            r,
            10,
            f'=IF(B{r}="",0,(IF(F{r}>0,F{r},VLOOKUP(B{r},CN_Code_Lookup!$A$5:$H$18,5,FALSE))+IF(VLOOKUP(B{r},CN_Code_Lookup!$A$5:$H$18,7,FALSE)="Yes",IF(G{r}>0,G{r},VLOOKUP(B{r},CN_Code_Lookup!$A$5:$H$18,6,FALSE)),0))*(1+I{r}))',
            5,
        )
        wb.set_cell(s_ship, r, 11, f'=IF(B{r}="",0,VLOOKUP(Dashboard!$C$4,Phase_In_2026_2034!$A$5:$D$13,3,FALSE))', 4)
        wb.set_cell(s_ship, r, 12, f'=IF(B{r}="",0,D{r}*J{r})', 5)
        wb.set_cell(s_ship, r, 13, f'=IF(B{r}="",0,H{r}*K{r})', 5)
        wb.set_cell(s_ship, r, 15, f'=IF(B{r}="",0,D{r}*MAX(0,J{r}-M{r}))', 5)
        wb.set_cell(s_ship, r, 16, f'=IF(B{r}="",0,O{r}*Dashboard!$C$5)', 3)
        wb.set_cell(s_ship, r, 17, f'=IF(B{r}="",0,MIN(P{r},O{r}*N{r}))', 3)
        wb.set_cell(s_ship, r, 18, f'=IF(B{r}="",0,MAX(0,P{r}-Q{r}))', 3)

    # 4. Phase_In_2026_2034
    wb.set_cell(s_phase, 1, 1, "2026-2034 EU ETS Free-Allocation Phase-Out & CBAM Cost Projection", 2)
    phase_headers = ["Year", "CBAM Factor", "Free Allocation", "Default Markup", "Est. Certificates", "Est. Gross Cost EUR"]
    for idx, h in enumerate(phase_headers, start=1):
        wb.set_cell(s_phase, 4, idx, h, 1)
    for r_off, (yr, factor, markup) in enumerate(PHASE_IN_ROWS, start=5):
        wb.set_cell(s_phase, r_off, 1, yr, 0)
        wb.set_cell(s_phase, r_off, 2, factor, 4)
        wb.set_cell(s_phase, r_off, 3, f"=1-B{r_off}", 4)
        wb.set_cell(s_phase, r_off, 4, markup, 4)
        wb.set_cell(
            s_phase,
            r_off,
            5,
            f"=MAX(0,SUM(Shipment_Emissions!$L$5:$L$24)-SUMPRODUCT(Shipment_Emissions!$D$5:$D$24,Shipment_Emissions!$H$5:$H$24)*C{r_off})",
            5,
        )
        wb.set_cell(s_phase, r_off, 6, f"=E{r_off}*Dashboard!$C$5", 3)

    # 5. Supplier_Data_Log
    wb.set_cell(s_sup, 1, 1, "Supplier Operator Emissions Report Request & Verification Log", 2)
    sup_headers = [
        "Supplier ID", "Installation Name", "Country", "CN Code",
        "Requested Date", "Status", "Verified Direct tCO2e", "Origin Price EUR/t", "Notes",
    ]
    for idx, h in enumerate(sup_headers, start=1):
        wb.set_cell(s_sup, 4, idx, h, 1)
    sup_samples = [
        ("SUP-01", "Anatolia Steel Mill A", "TR", "7208 51 20", "2026-12-01", "Pending", 0, 0, "Awaiting EC operator template"),
        ("SUP-02", "Nordic Hydro Smelter", "NO", "7601 10 00", "2026-12-05", "Verified", 1.65, 8, "Verified EEA installation report"),
        ("SUP-03", "Med Cement Plant B", "EG", "2523 10 00", "2026-12-10", "Pending", 0, 0, "Using EU default value + markup"),
    ]
    for r in range(5, 25):
        idx = r - 5
        if idx < len(sup_samples):
            for c_off, val in enumerate(sup_samples[idx], start=1):
                st = 5 if c_off == 7 else (3 if c_off == 8 else 0)
                wb.set_cell(s_sup, r, c_off, val, st)
        else:
            wb.set_cell(s_sup, r, 6, "", 0)

    return wb.write(out_path)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
        f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_pdf_guide(out_path: Path) -> Path:
    img = Image.new("RGB", (1240, 1754), "#FFFFFF")
    d = ImageDraw.Draw(img)
    d.rectangle([(0, 0), (1240, 140)], fill="#0F172A")
    d.text((70, 38), "CBAM Calc Kit  |  Quick-Start Guide", fill="#FFFFFF", font=_font(36, True))
    d.text((70, 88), "EU CBAM Definitive Period (Reg. (EU) 2023/956 & 2026/1740)", fill="#5EEAD4", font=_font(20, False))

    sections = [
        ("1. Set Global Assumptions (Dashboard)", [
            "Open Dashboard and set Reporting Year (2026-2034) in cell C4.",
            "Enter the current EU ETS carbon price (EUR/tCO2e) in cell C5.",
            "Toggle Reg. 2026/1740 default-value markup (Yes/No) in cell C6.",
        ]),
        ("2. Log Imported Shipments (Shipment_Emissions)", [
            "Enter each shipment reference, 8-digit CN code, Data Basis (Default/Actual), and quantity.",
            "For Actual data, enter verified supplier direct/indirect tCO2e in columns F and G.",
            "Leave F/G at 0 when using Default basis to pull CN_Code_Lookup defaults automatically.",
        ]),
        ("3. Track Supplier Evidence (Supplier_Data_Log)", [
            "Record operator emissions report requests and switch Status to Verified once received.",
            "Enter any verified origin carbon price paid (EUR/tCO2e) in Shipment_Emissions col N.",
        ]),
        ("4. Review 2026-2034 Phase-In (Phase_In_2026_2034)", [
            "See how certificates scale from 2.5% in 2026 to 100% in 2034 as free allocation ends.",
            "Disclaimer: Informational cost-modelling tool only; not legal, customs, or tax advice.",
        ]),
    ]
    y = 200
    for title, bullets in sections:
        d.text((70, y), title, fill="#0F766E", font=_font(28, True))
        y += 46
        for b in bullets:
            d.text((92, y), f"-  {b}", fill="#1E293B", font=_font(22, False))
            y += 38
        y += 34

    d.line([(70, 1640), (1170, 1640)], fill="#CBD5E1", width=2)
    d.text((70, 1665), "Support & Updates: https://github.com/TrainStanding272/cbam-calc-kit/issues", fill="#475569", font=_font(18, False))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PDF", resolution=150.0)
    return out_path


def build_images(out_dir: Path) -> tuple[Path, Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Cover Main (1280x720)
    cov = Image.new("RGB", (1280, 720), "#0F172A")
    d = ImageDraw.Draw(cov)
    d.rectangle([(0, 0), (1280, 12)], fill="#0F766E")
    d.rounded_rectangle([(56, 56), (1224, 664)], radius=24, fill="#111C32", outline="#1E293B", width=2)
    d.rounded_rectangle([(96, 102), (480, 146)], radius=8, fill="#134E4A", outline="#14B8A6", width=1)
    d.text((116, 113), "CBAM CALC KIT  |  REG. (EU) 2026/1740", fill="#99F6E4", font=_font(16, True))
    d.text((96, 178), "EU CBAM 2026 Importer", fill="#F8FAFC", font=_font(56, True))
    d.text((96, 246), "Emissions & Default-Value Pack", fill="#14B8A6", font=_font(50, True))
    d.text((96, 326), "Model embedded emissions, default-value markups, and 2026-2034 certificate costs offline.", fill="#94A3B8", font=_font(22, False))

    chips = ["Iron & Steel", "Aluminium", "Cement", "Fertilisers", "H2 & Power"]
    cx = 96
    for ch in chips:
        w = int(len(ch) * 12) + 36
        d.rounded_rectangle([(cx, 392), (cx + w, 440)], radius=10, fill="#1E293B", outline="#334155", width=1)
        d.text((cx + 16, 405), ch, fill="#E2E8F0", font=_font(18, True))
        cx += w + 12

    for idx, line in enumerate([
        "5-sheet zero-macro Excel workbook (Dashboard, CN Lookup, Shipments, Phase-In, Suppliers)",
        "Reg. 2026/1740 +10%/+20%/+30% default markup vs verified supplier actuals",
        "2026-2034 free-allocation schedule, Art. 9 origin carbon credit & 50t threshold check",
    ]):
        d.text((96, 482 + idx * 36), f"+  {line}", fill="#CBD5E1", font=_font(20, False))

    d.rounded_rectangle([(1020, 562), (1180, 622)], radius=12, fill="#14B8A6")
    d.text((1048, 576), "£24.99", fill="#0F172A", font=_font(28, True))
    cover_main = out_dir / "cover_main.jpg"
    cov.save(cover_main, "JPEG", quality=92)

    # 2. Cover Preview (1280x720)
    prev = Image.new("RGB", (1280, 720), "#0F172A")
    dp = ImageDraw.Draw(prev)
    dp.rectangle([(0, 0), (1280, 12)], fill="#0F766E")
    dp.text((76, 56), "Inside the 5-Sheet EU CBAM Excel Pack", fill="#F8FAFC", font=_font(40, True))
    dp.text((76, 110), "Zero VBA macros. Works in Excel, LibreOffice Calc, and Google Sheets.", fill="#94A3B8", font=_font(20, False))

    sheets = [
        ("1. Dashboard", "Global ETS price, year selector (2026-2034),\n50t de minimis check, total liability KPIs."),
        ("2. CN_Code_Lookup", "14 CBAM CN codes across all 6 sectors\nwith default intensities & ETS benchmarks."),
        ("3. Shipment_Emissions", "Log actual vs default emissions, markups,\nfree allocations & Art. 9 carbon credits."),
        ("4. Phase_In_2026_2034", "9-year CBAM certificate factor projection\nfrom 2.5% (2026) up to 100% (2034)."),
        ("5. Supplier_Data_Log", "Track operator emissions report requests\nand verification status per installation."),
    ]
    y = 175
    for title, desc in sheets:
        dp.rounded_rectangle([(76, y), (1204, y + 86)], radius=12, fill="#111C32", outline="#334155", width=1)
        dp.text((104, y + 14), title, fill="#14B8A6", font=_font(22, True))
        dp.text((430, y + 16), desc, fill="#CBD5E1", font=_font(18, False))
        y += 100
    cover_preview = out_dir / "cover_preview.jpg"
    prev.save(cover_preview, "JPEG", quality=92)

    # 3. Thumb (600x600)
    th = Image.new("RGB", (600, 600), "#0F766E")
    dt = ImageDraw.Draw(th)
    dt.rounded_rectangle([(22, 22), (578, 578)], radius=24, fill="#0F172A")
    dt.rounded_rectangle([(56, 56), (318, 98)], radius=8, fill="#134E4A")
    dt.text((74, 67), "CBAM CALC KIT", fill="#99F6E4", font=_font(18, True))
    dt.text((56, 140), "EU CBAM", fill="#F8FAFC", font=_font(52, True))
    dt.text((56, 206), "2026/1740", fill="#14B8A6", font=_font(52, True))
    dt.text((56, 276), "Importer Pack", fill="#E2E8F0", font=_font(42, True))
    dt.text((56, 354), "6 Sectors | 2026-2034 Phase-In", fill="#94A3B8", font=_font(22, False))
    dt.text((56, 388), "5-Sheet Excel + Quick-Start PDF", fill="#94A3B8", font=_font(20, False))
    dt.rounded_rectangle([(56, 466), (228, 534)], radius=12, fill="#14B8A6")
    dt.text((84, 483), "£24.99", fill="#0F172A", font=_font(30, True))
    thumb = out_dir / "thumb.jpg"
    th.save(thumb, "JPEG", quality=92)

    return cover_main, cover_preview, thumb


def build_all(out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = build_workbook(out_dir / XLSX_NAME)
    pdf_path = build_pdf_guide(out_dir / PDF_NAME)
    zip_path = out_dir / ZIP_NAME

    entries = [
        (REPO_ROOT / "PACK_README.md", "README.md"),
        (xlsx_path, XLSX_NAME),
        (pdf_path, PDF_NAME),
    ]
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src, arcname in entries:
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 28, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100000 | 0o644) << 16
            zf.writestr(info, src.read_bytes())

    cover_main, cover_preview, thumb = build_images(out_dir)
    return {
        "xlsx": xlsx_path,
        "pdf": pdf_path,
        "zip": zip_path,
        "cover_main": cover_main,
        "cover_preview": cover_preview,
        "thumb": thumb,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Build CBAM Calc Kit Excel pack, PDF guide, ZIP, and Gumroad images")
    ap.add_argument("--out", default=str(REPO_ROOT / "dist"), help="Output directory")
    args = ap.parse_args()
    res = build_all(Path(args.out).resolve())
    for k, v in res.items():
        print(f"{k.upper()}: {v} ({v.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
