# Codebase Map — CBAM Calc Kit (cbam-calc-kit)

> Auto-generated deterministic index. Regenerate with `python3 scripts/generate_codebase_map.py`.

## Directory Overview

| Directory | Files | Key Files |
| --- | ---: | --- |
| `.` | 5 | `AGENTS.md`, `HANDOFF.md.example`, `PACK_README.md`, `README.md`, `product_meta.json` |
| `.github/workflows` | 3 | `ci.yml`, `deploy-pages.yml`, `publish-gumroad.yml` |
| `docs` | 1 | `DISTRIBUTION_COPY.md` |
| `scripts` | 7 | `build_pack.py`, `check_quiet.sh`, `ci_pre_triage.py`, `generate_codebase_map.py`, `indexnow_ping.py`, `inject_analytics.py`, +1 more |
| `site` | 7 | `4e9a2b7c8d1f43a59c6e0b1d2f4a8e3c.txt`, `app.js`, `index.html`, `llms.txt`, `robots.txt`, `sitemap.xml`, +1 more |
| `tests` | 6 | `test_app_js_behaviour.py`, `test_ci_pre_triage.py`, `test_isolation_and_copy.py`, `test_publish_gumroad.py`, `test_site_and_seo.py`, `test_smoke.py` |

## Python Modules & Scripts

| File | Lines | Key Symbols | CLI Flags |
| --- | ---: | --- | --- |
| `scripts/build_pack.py` | 582 | `class PureOoxmlBuilder` (L56), `build_workbook` (L257), `build_pdf_guide` (L424), `build_images` (L467), `build_all` (L543), `main` (L572) | `--out` |
| `scripts/ci_pre_triage.py` | 151 | `redact_sensitive_text` (L34), `extract_deterministic_triage` (L44), `main` (L94) | `--deterministic-first`, `--force-llm`, `--json`, `--lite`, `--log-file`, `--skip-if-no-key` |
| `scripts/generate_codebase_map.py` | 576 | `read_text_safe` (L69), `escape_md` (L77), `collect_repo_files` (L82), `detect_repo_title` (L131), `group_directories` (L148), `analyze_python` (L169), `analyze_javascript` (L248), `analyze_shell` (L273), `analyze_workflow` (L290), `build_verification_commands` (L338), +4 more | `--check`, `--output`, `--root` |
| `scripts/indexnow_ping.py` | 43 | `main` (L18) | — |
| `scripts/inject_analytics.py` | 48 | `main` (L12) | — |
| `scripts/publish_gumroad.py` | 271 | `class GumroadClient` (L44), `main` (L136) | `--draft-only`, `--dry-run` |
| `tests/test_app_js_behaviour.py` | 59 | `class CbamAppJsBehaviourTests` (L15, 2 tests) | — |
| `tests/test_ci_pre_triage.py` | 58 | `class TestCiPreTriage` (L16, 3 tests) | — |
| `tests/test_isolation_and_copy.py` | 57 | `class TestIsolationAndCopy` (L24, 2 tests) | — |
| `tests/test_publish_gumroad.py` | 74 | `class PublishGumroadAndParityTests` (L14, 3 tests) | — |
| `tests/test_site_and_seo.py` | 48 | `class TestSiteAndSeo` (L13, 5 tests) | — |
| `tests/test_smoke.py` | 185 | `class TestCbamCalcKitSmoke` (L37, 5 tests) | — |

## JavaScript Modules

| File | Lines | Exports | Functions |
| --- | ---: | --- | --- |
| `site/app.js` | 459 | `CBAM_PHASE_IN`, `CN_CATALOG`, `buildCsvExport`, `calculateCbamLiability` | `round2` (L179), `round3` (L183), `num` (L187), `findCnItem` (L192), `calculateCbamLiability` (L199), `buildCsvExport` (L286), `initBrowser` (L312), `fmtEur` (L326), `fmtNum` (L329), `setText` (L332), +2 more |

## Shell Scripts

| File | Lines | Functions | CLI Flags |
| --- | ---: | --- | --- |
| `scripts/check_quiet.sh` | 35 | — | — |

## CI Workflows

| Workflow | Name | Triggers |
| --- | --- | --- |
| `.github/workflows/ci.yml` | CI Smoke Tests | `pull_request`, `push` |
| `.github/workflows/deploy-pages.yml` | Deploy GitHub Pages | `push`, `workflow_dispatch` |
| `.github/workflows/publish-gumroad.yml` | Publish Gumroad Listing | `workflow_dispatch` |

## Verification Commands

```bash
python3 scripts/generate_codebase_map.py --check
bash scripts/check_quiet.sh
python3 -m unittest discover -s tests -q
node --check site/app.js
python3 scripts/build_pack.py --out /tmp/dist_check
```
