#!/usr/bin/env bash
set -uo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

TMP_LOG="$(mktemp)"
trap 'rm -f "${TMP_LOG}"' EXIT

JS_COUNT=0
if command -v node >/dev/null 2>&1; then
  for js in site/*.js assets/*.js; do
    [ -f "$js" ] || continue
    JS_COUNT=$((JS_COUNT + 1))
    if ! node --check "$js" >>"${TMP_LOG}" 2>&1; then
      echo "FAIL: node --check $js"
      cat "${TMP_LOG}"
      exit 1
    fi
  done
fi

if ! python3 scripts/generate_codebase_map.py --check >>"${TMP_LOG}" 2>&1; then
  echo "FAIL: docs/CODEBASE_MAP.md is stale"
  cat "${TMP_LOG}"
  exit 1
fi

if ! python3 -m unittest discover -s tests -q >>"${TMP_LOG}" 2>&1; then
  echo "FAIL: unit tests failed"
  cat "${TMP_LOG}"
  exit 1
fi

TEST_SUMMARY="$(grep -E '^Ran [0-9]+ test' "${TMP_LOG}" | tail -n 1)"
echo "OK: js=${JS_COUNT} | map=fresh | ${TEST_SUMMARY:-tests=ok}"
