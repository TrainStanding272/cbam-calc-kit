#!/usr/bin/env python3
"""0-token deterministic CI failure pre-triage with optional redacted Flash API fallback."""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.request

REPO_LABEL = "cbam-calc-kit"
DEFAULT_MODEL = "gemini-3.8-flash"
LITE_MODEL = "gemini-3.5-flash-lite"
API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

_PEM_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----")
_GH_TOKEN_RE = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")
_GOOGLE_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}", re.IGNORECASE)
_SECRET_ASSIGN_RE = re.compile(
    r"(\b(?:[A-Z0-9_]*(?:API_KEY|ACCESS_TOKEN|REFRESH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SECRET|PASSWORD|TOKEN))\s*[:=]\s*)(['\"]?)([^\s'\"]{4,})\2"
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

_UNITTEST_FAIL_RE = re.compile(r"^(FAIL|ERROR):\s+(.+)$", re.MULTILINE)
_PY_EXC_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception)):\s*(.+)$", re.MULTILINE)
_FORMULA_ERR_RE = re.compile(r"(#REF!|#NAME\?|#VALUE!|#DIV/0!|#N/A|#NUM!|Err:\d+)")
_NODE_SYNTAX_RE = re.compile(r"(SyntaxError:\s*.+)")
_YAML_LINT_RE = re.compile(r"(\d+:\d+\s+(?:error|warning)\s+.+)")


def redact_sensitive_text(raw_text: str) -> str:
    text = raw_text or ""
    text = _PEM_RE.sub("[REDACTED_PRIVATE_KEY]", text)
    text = _GH_TOKEN_RE.sub("[REDACTED_GH_TOKEN]", text)
    text = _GOOGLE_KEY_RE.sub("[REDACTED_GOOGLE_KEY]", text)
    text = _BEARER_RE.sub("Bearer [REDACTED_TOKEN]", text)
    text = _SECRET_ASSIGN_RE.sub(r"\1\2[REDACTED]\2", text)
    return _EMAIL_RE.sub("[REDACTED_EMAIL]", text)


def extract_deterministic_triage(raw_text: str) -> dict | None:
    """Parse known CI failure signatures locally at 0 API tokens."""
    redacted = redact_sensitive_text(raw_text or "")
    m_ut = _UNITTEST_FAIL_RE.search(redacted)
    if m_ut:
        exc_matches = _PY_EXC_RE.findall(redacted)
        detail = f"{exc_matches[-1][0]}: {exc_matches[-1][1][:140]}" if exc_matches else m_ut.group(2)[:160]
        return {
            "mode": "deterministic",
            "step": f"unittest {m_ut.group(2).split()[0][:80]}",
            "error_line": f"{m_ut.group(1)}: {detail}"[:220],
            "needs_code_fix": True,
        }
    m_fe = _FORMULA_ERR_RE.search(redacted)
    if m_fe:
        return {
            "mode": "deterministic",
            "step": "workbook_formula_check",
            "error_line": f"Formula error token detected: {m_fe.group(1)}",
            "needs_code_fix": True,
        }
    m_ns = _NODE_SYNTAX_RE.search(redacted)
    if m_ns:
        return {
            "mode": "deterministic",
            "step": "node_syntax_check",
            "error_line": m_ns.group(1)[:220],
            "needs_code_fix": True,
        }
    m_yl = _YAML_LINT_RE.search(redacted)
    if m_yl:
        return {
            "mode": "deterministic",
            "step": "yaml_or_ansible_lint",
            "error_line": m_yl.group(1)[:220],
            "needs_code_fix": True,
        }
    if "Traceback (most recent call last):" in redacted:
        exc_matches = _PY_EXC_RE.findall(redacted)
        if exc_matches:
            etype, emsg = exc_matches[-1]
            return {
                "mode": "deterministic",
                "step": "python_runtime",
                "error_line": f"{etype}: {emsg}"[:220],
                "needs_code_fix": etype not in ("URLError", "TimeoutError", "ConnectionError"),
            }
    return None


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="0-token deterministic CI failure pre-triage with optional Flash fallback")
    ap.add_argument("--log-file", required=True)
    ap.add_argument("--lite", action="store_true")
    ap.add_argument("--skip-if-no-key", action="store_true")
    ap.add_argument("--deterministic-first", dest="deterministic_first", action="store_true", default=True)
    ap.add_argument("--force-llm", dest="deterministic_first", action="store_false")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    with open(args.log_file, encoding="utf-8", errors="replace") as fh:
        raw_log = fh.read()

    if args.deterministic_first:
        det = extract_deterministic_triage(raw_log)
        if det is not None:
            print(json.dumps(det))
            return

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        if args.skip_if_no_key:
            print(json.dumps({"skipped": True, "mode": "none", "reason": "GEMINI_API_KEY unset"}))
            return
        raise RuntimeError("GEMINI_API_KEY unset")

    tail = "\n".join(redact_sensitive_text(raw_log).splitlines()[-120:])[-8000:]
    model = (os.environ.get("GEMINI_MODEL", "") or (LITE_MODEL if args.lite else DEFAULT_MODEL)).strip()
    prompt = (
        f"Triage this GitHub Actions failure log tail for {REPO_LABEL}. "
        "Return strict JSON with keys: step, error_line, needs_code_fix (boolean).\n\n"
        f"LOG TAIL:\n{tail}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "maxOutputTokens": 256,
            "temperature": 0.0,
        },
    }
    req = urllib.request.Request(
        f"{API_BASE}/{model}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        parts = ((raw.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        print("".join(str(p.get("text") or "") for p in parts).strip() or "{}")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        print(json.dumps({"warning": str(exc)[:200]}))


if __name__ == "__main__":
    main()
