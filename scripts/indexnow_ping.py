#!/usr/bin/env python3
"""Ping IndexNow API after GitHub Pages deploy for CBAM Calc Kit."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

HOST = "trainstanding272.github.io"
KEY = "4e9a2b7c8d1f43a59c6e0b1d2f4a8e3c"
URLS = [
    "https://trainstanding272.github.io/cbam-calc-kit/",
]


def main() -> None:
    payload = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": f"https://{HOST}/cbam-calc-kit/{KEY}.txt",
        "urlList": URLS,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/IndexNow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"IndexNow status: {resp.status}")
    except urllib.error.HTTPError as exc:
        print(f"IndexNow HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:200]}")
        sys.exit(0)
    except Exception as exc:
        print(f"IndexNow warning: {exc}")
        sys.exit(0)


if __name__ == "__main__":
    main()
