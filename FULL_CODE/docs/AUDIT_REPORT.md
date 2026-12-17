# STOCKSENTRY technical audit, 2 December 2026

Scope: every frontend page, component and hook, every backend route, model, schema and service, dependencies and configuration. Each suspected defect was first reproduced with a failing test or a real browser run, then fixed and re-verified.

## A. Bug summary

| # | Bug | Severity | File(s) | Root cause | Fix |
|---|---|---|---|---|---|
| 1 | Known vulnerabilities in dependencies: python-multipart 0.0.19 (the upload parser), Starlette 0.41 via FastAPI 0.115, react-router 6, Vite 5 / esbuild (dev server) | High | `backend/requirements.txt`, `frontend/package.json` | Old pinned versions | Upgraded to FastAPI 0.165, python-multipart 0.0.34, pytest 9.2, uvicorn 0.55, react-router-dom 7.18.7, Vite 7.3.8. `pip-audit` and `npm audit` now report no known vulnerabilities |
| 2 | A quantity such as `1e20` passed validation, then the whole import failed with a 500 error | High | `services/csv_import.py` | No upper bound; the value overflowed SQLite's 64-bit integer | Quantities capped at 10,000,000 with a row-level message "… is too large" |
| 3 | Uploads were read fully into memory before the 2 MB check | High (resource use) | `routes/inventory.py`, `main.py` | `await file.read()` with no limit | Read at most 2 MB + 1 byte, return 413. Middleware rejects requests whose declared size is too large before reading the body |
| 4 | Price `nan` or `inf` accepted, then broke JSON responses | Medium | `services/csv_import.py` | `nan < 0` is False, so the non-negative check passed | Price must be a number from 0 to 10,000,000. `period_days` limited to 1–366 |
| 5 | CSV injection: a product name such as `=HYPERLINK(...)` was exported as a live spreadsheet formula | Medium (security) | `routes/reports.py` | Export wrote text cells unchanged | Text starting with `= + - @` (that is not a number) is prefixed with an apostrophe |
| 6 | Semicolon-separated CSV (common Excel export) rejected as "missing columns" | Medium | `services/csv_import.py` | Comma assumed | Delimiter detected from the header line (comma, semicolon or tab) |
| 7 | UTF-16 CSV (Excel "Unicode Text") decoded as garbage, misleading error | Low | `services/csv_import.py` | Only UTF-8 and cp1252 tried | Byte-order mark detected and decoded as UTF-16 |
| 8 | A count date far in the future was accepted and then blocked every later upload | Medium | `routes/inventory.py`, `UploadPanel.tsx` | No upper bound on the date | Server rejects dates after tomorrow; the date picker has `max=today` |
| 9 | Stale data race: a refresh requested while another was running reused the older response | Medium | `hooks/useInventoryData.tsx` | Concurrent refreshes collapsed into the in-flight one | One follow-up refresh is queued; callers wait for it. Proven by a test that fails on the old code |
| 10 | Anyone with the deployed link can wipe all data via Settings | Medium | `routes/dashboard.py` | Reset and clear endpoints have no protection (no sign-in exists) | `STOCKSENTRY_DEMO_CONTROLS=false` returns 403 for both. Default stays on for local demos |
| 11 | No database guarantee of one row per product per snapshot | Low | `models.py`, `database.py` | Only the importer prevented duplicates | Unique index added for new and existing databases (`CREATE UNIQUE INDEX IF NOT EXISTS`, non-destructive) |
| 12 | Keyboard focus could leave the product panel; the page behind it scrolled | Low (accessibility) | `components/ItemDrawer.tsx` | No focus trap or scroll lock | Tab and Shift+Tab cycle inside the dialog; body scroll locked while open |
| 13 | Oversized or empty files only rejected after uploading | Low | `components/UploadPanel.tsx` | No browser-side check | Rejected instantly with the same message as the server |
| 14 | Product table could flash the wrong layout before measuring | Low | `components/InventoryTable.tsx` | Width measured after paint | `useLayoutEffect` measures before paint |
| 15 | Demo value ignored the currency setting | Low | `landing/DemoSection.tsx` | Default currency used | Uses the configured currency |
| 16 | Tests used hard-coded future dates (would break as time passes) | Low | `tests/*.py` | Literal dates | Dates relative to today |

Fixed earlier on the same day, before this audit: the product table spilling out of its panel on laptop screens (container-width layout plus a scroll fallback).

Checked and found working (no change needed): rollback when the database fails half-way through an import, no stack traces in error responses, persistence after a server restart, ledger anomalies for impossible sales, extra CSV columns ignored, malformed rows reported, header-only files rejected, the static file route refusing path traversal, CORS limited to the configured origins, and no secrets in the repository.

## B. Files modified

| File | Why |
|---|---|
| `backend/requirements.txt` | Patched dependency versions |
| `backend/app/services/csv_import.py` | Bugs 2, 4, 6, 7 |
| `backend/app/routes/inventory.py` | Bugs 3, 8 |
| `backend/app/main.py` | Bug 3 (declared-size check) |
| `backend/app/routes/reports.py` | Bug 5 |
| `backend/app/routes/dashboard.py` | Bug 10 |
| `backend/app/models.py`, `backend/app/database.py` | Bug 11 |
| `backend/tests/conftest.py`, `tests/test_api.py` | Relative dates, future-date test |
| `backend/tests/test_audit.py` (new) | 25 regression tests for this audit |
| `frontend/package.json`, `package-lock.json` | Patched versions; Vitest, jsdom, Testing Library; `npm test` |
| `frontend/vitest.config.ts`, `src/test/setup.ts`, `src/test/fixtures.ts` (new) | Test setup |
| `frontend/src/**/*.test.ts(x)` (5 new files) | Frontend tests |
| `frontend/tsconfig.json` | Type-check the Vitest config |
| `frontend/src/hooks/useInventoryData.tsx` | Bug 9 |
| `frontend/src/components/ItemDrawer.tsx` | Bug 12 |
| `frontend/src/components/UploadPanel.tsx` | Bugs 8, 13 |
| `frontend/src/components/InventoryTable.tsx` | Bug 14 |
| `frontend/src/landing/DemoSection.tsx` | Bug 15 |
| `frontend/src/landing/TechSection.tsx`, `README.md`, `docs/*.md`, `.env.example`, slide deck | Accurate test counts, Node version, new setting |

## C. Tests performed (all actually executed)

| Test | Result | Details |
|---|---|---|
| Backend pytest | 65 / 65 passed | 40 existing + 25 audit tests, including hand-calculated reconciliation, CSV edge cases, rollback, persistence after engine restart, CSV injection, path traversal, DB uniqueness |
| Frontend Vitest + RTL | 14 / 14 passed | Formatting, API error mapping, stale-refresh fix (fails on the old code), table sorting and layouts, upload rejections and double-submit protection |
| TypeScript `tsc --noEmit` | Pass | Including test files |
| Production build | Pass | Tests are not bundled |
| `npm audit` / `pip-audit` | 0 known vulnerabilities | At the time of the audit |
| 15-step journey (real Chrome, production server) | 15 / 15 | Includes a real server restart; export compared field by field with the API |
| Refresh on nested route, back and forward | Pass | |
| Dashboard browser test | Pass | No console errors; 390px without overflow |
| Landing browser test (motion on) | Pass | Anchors land at 80px, no hidden content, Lenis removed on dashboard |
| Responsive sweep 1024–1920px, 16px steps | 0 problems | Menu expanded and collapsed, both densities |
| Landing at 1440 / 1024 / 390 | Pass | No overflow, no console messages |
| Existing-database upgrade | Pass | 176 rows kept, index added |

## D. Remaining issues and risks

- **No authentication or rate limiting.** Anyone with a deployed link can upload, change alerts and (unless `STOCKSENTRY_DEMO_CONTROLS=false`) reset data. Appropriate for a demo only.
- **Chunked uploads without a declared size** are still saved to a temporary file by the multipart parser before the route rejects them. Memory use is bounded; disk use is not.
- **Render free plan:** SQLite on a temporary disk resets on restart or redeploy; the service sleeps when idle.
- **Docker image not built in the audit environment** (no Docker daemon). Its two steps, `npm ci && npm run build` and `pip install`, were run and pass separately.
- **Test warning:** Starlette's test client reports that using `httpx` is deprecated. This is harmless and upstream; switching to an unfamiliar replacement package was deliberately not done without review.
- **Score weights are not calibrated** on real store data; the score is presented as a ranking aid, not a probability.
- **Browser coverage:** automated checks used Chrome only.
- **Node.js 20.19+** is now required (Vite 7).

## E. Application status

| Area | Status |
|---|---|
| Frontend build | Passing |
| Backend startup | Clean, no warnings in the server log |
| Database | Persists across restarts; uniqueness enforced |
| API integration | Every frontend call matches a backend route |
| CSV upload | Validates, reports per row, never partially saves |
| Inventory reconciliation | Matches hand calculations |
| Detection engine | 10 / 10 labelled scenarios as designed |
| Alerts | Investigate, resolve and reopen; persist |
| Reports | Export matches the API; formula-safe |
| Responsive layout | 390px to 1920px without overflow |

## G. Verdict

**Ready for demonstration, with known limitations** (no sign-in, synthetic data, uncalibrated score weights, temporary storage on the free hosting plan). These limitations do not affect a hackathon demo.
