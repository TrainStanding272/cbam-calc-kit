#!/usr/bin/env python3
"""Idempotently publish or update CBAM Calc Kit on Gumroad via API v2."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent
API_BASE = "https://api.gumroad.com/v2"

DESCRIPTION_HTML = (
    "<p><strong>Convert bulky EU 2026/1740 CBAM PDF annexes into instant shipment cost estimates.</strong> "
    "Compare EU default values (+10% 2026 mark-up rising to +30% by 2028) vs verified actual "
    "installation emissions in an offline 5-sheet Excel workbook (&pound;24.99) built around "
    "Regulation (EU) 2023/956 and Implementing Regulation (EU) 2026/1740.</p>"
    "<h3>What Is Included</h3>"
    "<ul>"
    "<li><strong>Dashboard:</strong> Set Reporting Year (2026-2034), EU ETS carbon price, and "
    "default-value markup toggle with automatic 50-tonne de minimis scope check.</li>"
    "<li><strong>CN Code Lookup:</strong> Reference table covering 14 CBAM CN codes across "
    "Iron &amp; Steel, Aluminium, Cement, Fertilisers, Hydrogen, and Electricity.</li>"
    "<li><strong>Shipment Emissions:</strong> Compare supplier verified actuals against EU default "
    "values (+10% in 2026, +20% in 2027, +30% from 2028), free-allocation benchmark credits, and "
    "Article 9 origin carbon price deductions.</li>"
    "<li><strong>Phase In 2026 2034:</strong> 9-year certificate liability projection from 2.5% "
    "CBAM factor in 2026 up to 100% in 2034.</li>"
    "<li><strong>Supplier Data Log:</strong> Operator emissions report request tracker plus a "
    "1-page Quick-Start PDF guide.</li>"
    "</ul>"
    "<p>Zero VBA macros (works in Microsoft Excel, LibreOffice Calc, and Google Sheets). "
    "Informational cost-modelling tool only; not legal, customs, or tax advice. Support: "
    "<a href=\"https://github.com/TrainStanding272/cbam-calc-kit/issues\">GitHub Issues</a>.</p>"
)


class GumroadClient:
    def __init__(self, token: str):
        self.token = token

    def request(self, method: str, path: str, params=None) -> dict:
        url = path if path.startswith("http") else f"{API_BASE}{path}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "CBAMCalcKit-Publisher/1.0",
        }
        data = None
        if method == "GET" and params:
            qs = urllib.parse.urlencode(params, doseq=True)
            url = f"{url}{'&' if '?' in url else '?'}{qs}"
        elif params is not None:
            data = urllib.parse.urlencode(params, doseq=True).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"HTTP {exc.code} on {method} {path}: {body}") from exc

        parsed = json.loads(raw)
        if "success" in parsed and not parsed["success"]:
            raise RuntimeError(f"Gumroad API error on {method} {path}: {raw[:500]}")
        return parsed

    def list_all_products(self) -> list[dict]:
        out: list[dict] = []
        nxt: str | None = "/products"
        while nxt:
            r = self.request("GET", nxt)
            out.extend(r.get("products", []))
            u = r.get("next_page_url")
            nxt = u[3:] if (u and u.startswith("/v2")) else (u or None)
        return out

    def upload_downloadable_file(self, file_path: Path) -> str:
        raw = file_path.read_bytes()
        pre = self.request(
            "POST",
            "/files/presign",
            [("filename", file_path.name), ("file_size", str(len(raw)))],
        )
        parts = pre["parts"]
        assert len(parts) == 1, f"Expected single chunk upload, got {len(parts)}"
        put_req = urllib.request.Request(parts[0]["presigned_url"], data=raw, method="PUT")
        put_req.add_header("Content-Length", str(len(raw)))
        with urllib.request.urlopen(put_req, timeout=180) as s3_resp:
            etag = s3_resp.headers.get("ETag") or s3_resp.headers.get("etag")
        assert etag, "Missing ETag on S3 upload"
        done = self.request(
            "POST",
            "/files/complete",
            [
                ("upload_id", pre["upload_id"]),
                ("key", pre["key"]),
                ("parts[][part_number]", "1"),
                ("parts[][etag]", etag),
            ],
        )
        return done["file_url"]

    def upload_direct_image(self, image_path: Path) -> str:
        raw = image_path.read_bytes()
        ctype = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
        md5_b64 = base64.b64encode(hashlib.md5(raw).digest()).decode("ascii")
        du = self.request(
            "POST",
            "/direct_uploads",
            [
                ("blob[filename]", image_path.name),
                ("blob[byte_size]", str(len(raw))),
                ("blob[checksum]", md5_b64),
                ("blob[content_type]", ctype),
            ],
        )
        hdrs = dict(du["direct_upload"].get("headers") or {})
        hdrs.setdefault("Content-Type", ctype)
        hdrs.setdefault("Content-MD5", md5_b64)
        hdrs["Content-Length"] = str(len(raw))
        put_req = urllib.request.Request(du["direct_upload"]["url"], data=raw, headers=hdrs, method="PUT")
        with urllib.request.urlopen(put_req, timeout=180) as s3_resp:
            assert 200 <= s3_resp.status < 300
        return du["signed_id"]


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Publish or stage CBAM Calc Kit on Gumroad")
    ap.add_argument("--draft-only", action="store_true", help="Create/update as unpublished draft without enabling")
    ap.add_argument("--dry-run", action="store_true", help="Validate product_meta.json without token or network calls")
    args = ap.parse_args()

    meta = json.loads((REPO_ROOT / "product_meta.json").read_text(encoding="utf-8"))
    for field in ("name", "custom_summary", "custom_receipt_text"):
        val = meta[field]
        if "\u2014" in val or "\u2013" in val:
            raise ValueError(f"Em-dash or en-dash forbidden in {field}")
    for tag in meta["tags"]:
        if len(tag) > 19:
            raise ValueError(f"Tag exceeds 19 chars: {tag}")
    if int(meta.get("price_pence") or 0) <= 0:
        raise ValueError("price_pence must be positive")

    if args.dry_run:
        print(json.dumps({
            "status": "DRY_RUN_OK",
            "slug": meta.get("slug"),
            "name": meta["name"],
            "price_pence": int(meta["price_pence"]),
            "tags": meta["tags"],
        }))
        return

    token = os.environ.get("GUMROAD_ACCESS_TOKEN", "").strip().strip('"').strip("'")
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        raise RuntimeError("GUMROAD_ACCESS_TOKEN is not set")

    dist_dir = REPO_ROOT / "dist"
    zip_path = dist_dir / "eu-cbam-2026-1740-importer-calculator-pack-v1.0.zip"
    cover_main = dist_dir / "cover_main.jpg"
    cover_preview = dist_dir / "cover_preview.jpg"
    thumb_path = dist_dir / "thumb.jpg"
    for p in (zip_path, cover_main, cover_preview, thumb_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing build artifact: {p}. Run scripts/build_pack.py first.")

    client = GumroadClient(token)
    client.request("GET", "/user")
    existing = client.list_all_products()
    slug = meta["slug"]
    match = next((p for p in existing if p.get("custom_permalink") == slug), None)

    if match:
        pid = match["id"]
        update_params = [
            ("name", meta["name"]),
            ("price", str(meta["price_pence"])),
            ("price_currency_type", meta["currency"]),
            ("custom_summary", meta["custom_summary"]),
            ("description", DESCRIPTION_HTML),
            ("custom_receipt_text", meta["custom_receipt_text"]),
        ]
        for tag in meta["tags"]:
            update_params.append(("tags[]", tag))
        client.request("PUT", f"/products/{pid}", update_params)
        detail = client.request("GET", f"/products/{pid}")["product"]
        if not detail.get("files"):
            file_url = client.upload_downloadable_file(zip_path)
            client.request("PUT", f"/products/{pid}", [("files[][url]", file_url), ("files[][name]", zip_path.name)])
        if len(detail.get("covers", [])) < 2:
            for cp in (cover_main, cover_preview):
                client.request("POST", f"/products/{pid}/covers", [("signed_blob_id", client.upload_direct_image(cp))])
        if not detail.get("thumbnail_url"):
            client.request("POST", f"/products/{pid}/thumbnail", [("signed_blob_id", client.upload_direct_image(thumb_path))])
    else:
        file_url = client.upload_downloadable_file(zip_path)
        create_params = [
            ("draft", "true"),
            ("published", "false"),
            ("native_type", "digital"),
            ("name", meta["name"]),
            ("custom_permalink", slug),
            ("price", str(meta["price_pence"])),
            ("price_currency_type", meta["currency"]),
            ("category", meta["category"]),
            ("custom_summary", meta["custom_summary"]),
            ("description", DESCRIPTION_HTML),
            ("custom_receipt_text", meta["custom_receipt_text"]),
            ("files[][url]", file_url),
            ("files[][name]", zip_path.name),
        ]
        for tag in meta["tags"]:
            create_params.append(("tags[]", tag))
        created = client.request("POST", "/products", create_params)
        pid = created["product"]["id"]
        if created["product"].get("published"):
            client.request("PUT", f"/products/{pid}/disable")
        for cp in (cover_main, cover_preview):
            client.request("POST", f"/products/{pid}/covers", [("signed_blob_id", client.upload_direct_image(cp))])
        client.request("POST", f"/products/{pid}/thumbnail", [("signed_blob_id", client.upload_direct_image(thumb_path))])

    if args.draft_only:
        client.request("PUT", f"/products/{pid}/disable")
    else:
        client.request("PUT", f"/products/{pid}/enable")
    final = client.request("GET", f"/products/{pid}")["product"]

    if not args.draft_only:
        assert final.get("published") is True, "Product failed to publish"
    assert int(final.get("price", -1)) == int(meta["price_pence"]), f"Price mismatch: {final.get('price')}"
    assert final.get("currency") == meta["currency"], f"Currency mismatch: {final.get('currency')}"
    assert len(final.get("files", [])) >= 1, "No downloadable file attached"
    assert len(final.get("covers", [])) >= 2, f"Expected >=2 covers, got {len(final.get('covers', []))}"
    assert bool(final.get("thumbnail_url")), "Missing thumbnail"
    assert "\u2014" not in (final.get("name") or ""), "Em-dash found in live name"
    assert "\u2014" not in (final.get("custom_summary") or ""), "Em-dash found in live summary"

    print(json.dumps({
        "status": "DRAFT STAGED" if args.draft_only else "LIVE PASS",
        "id": pid,
        "slug": slug,
        "published": bool(final.get("published")),
        "name": final.get("name"),
        "price_pence": final.get("price"),
        "currency": final.get("currency"),
        "short_url": final.get("short_url"),
        "files": len(final.get("files", [])),
        "covers": len(final.get("covers", [])),
        "has_thumbnail": bool(final.get("thumbnail_url")),
        "tags": final.get("tags", []),
    }, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
