# STOCKSENTRY security audit and hardening report

Date: 2 December 2026. Scope: the code in this repository (FastAPI backend, React frontend, Dockerfile, render.yaml) and the GitHub history of `venkatasatwik20/STOCKSENTRY` up to commit `27ee5f9`. Tests were run in a local sandbox only; no tests were run against the deployed site.

By design, STOCKSENTRY has no login, accounts or passwords, and none were added. The hardening limits what an anonymous visitor can do (flooding, script injection, framing, file probing, data corruption). It does not control *who* can use the app.

---

## A. Overall security status

**No known critical or high vulnerabilities within the tested scope.** All the findings below were fixed and each fix has a test. The main remaining risk comes from the no-login design: anyone with the link can upload data, change alert statuses and, while `STOCKSENTRY_DEMO_CONTROLS=true`, reset or clear the demo data. Rate limits slow this down but do not prevent it.

---

## B. Security findings

Severity is for this app as deployed: a public, no-login demo holding synthetic data.

| # | Vulnerability | Severity | File | Root cause | Fix applied |
|---|---|---|---|---|---|
| 1 | No rate limiting. Anyone could flood uploads, re-scoring, exports or data resets and exhaust the free server | High | `app/main.py` | Not implemented | Per-visitor sliding-window limits, returning 429 with `Retry-After`. Uploads 10/min, exports 30/min, settings/re-run/reset/clear 20/min, alert updates 120/min, landing demo 120/min, other API 600/min. `/api/health` is not limited |
| 2 | Bodies sent without a `Content-Length` header (chunked) were read in full and spooled to disk before the size check. A 20 MB chunked body was accepted into a temp file | High | `app/main.py`, `routes/inventory.py` | The size check only looked at the declared length | FastAPI streaming `max_body_size` on every route: 2.25 MB for the upload, 64 KB for everything else. Verified on a real server: offered 20 MB, server buffered under 3 MB, answered 413 |
| 3 | No security headers: no CSP, framing allowed, MIME sniffing allowed, no HSTS | Medium | `app/main.py` | Not implemented | `app/security.py` adds CSP (`script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `base-uri`, `form-action`), `nosniff`, `X-Frame-Options: DENY`, Referrer-Policy, Permissions-Policy, COOP/CORP, HSTS in production, and `Cache-Control: no-store` on API responses. Headers are also on 413, 422, 429 and 500 responses |
| 4 | CORS allowed every method and header | Medium | `app/main.py` | `allow_methods=["*"]`, `allow_headers=["*"]` | Only GET, POST, PUT and PATCH, only the `Content-Type` header, no credentials. In production there are no allowed origins by default (the app is same-origin). `*` and non-https origins are refused at start-up |
| 5 | Configuration was not validated. A typo such as `STOCKSENTRY_SEED_DEMO=ture` silently became false; no production mode existed | Medium | `app/main.py`, `database.py`, `routes/dashboard.py` | `os.getenv` read in several places | New `app/config.py`: one validated settings object; invalid values stop start-up with a clear message. `STOCKSENTRY_ENV=production` turns off `/docs` and `/openapi.json`, adds HSTS and requires https CORS origins |
| 6 | API schema and Swagger UI were public in production | Low | `app/main.py` | FastAPI defaults | Disabled in production (`/docs` now returns the app shell, not the schema) |
| 7 | The static file server would have served dot-files, databases, logs, source maps or `.py` files if any were copied into the build folder | Low | `app/main.py` | Only path containment was checked | Deny list for dot-files and `.db`, `.sqlite`, `.env`, `.py`, `.log`, `.map`, `.bak` and similar, plus `..` segments; these return 404. Traversal (`/..%2f..`, `%2e%2e`) was already blocked and is now tested |
| 8 | Restoring the demo data was not atomic: it committed the wipe first, so a failure part-way left the database empty | Medium | `services/demo.py` | `clear_all()` committed before the new snapshots were written | Wipe and reload now run in one transaction with rollback on error. Tested by failing the third snapshot: the previous data survives |
| 9 | Upload filenames were stored as sent (full paths, control characters, up to 255 characters) and written to logs | Low | `routes/inventory.py` | No sanitising | Reduced to a printable base name of at most 120 characters (`../../etc/passwd.csv` → `passwd.csv`). Filenames are never used as file paths |
| 10 | Over-long CSV text was silently cut (product names), product IDs had no length limit, and control characters were accepted | Low | `services/csv_import.py` | Truncation instead of validation | Rows are rejected with a clear message: product_id ≤ 64, name ≤ 255, category ≤ 100 characters, no control characters. Binary files (NUL bytes, e.g. an `.exe` or `.png` renamed to `.csv`) are refused |
| 11 | JSON requests accepted unknown fields; currency accepted markup characters; the alert note accepted control characters; path IDs above SQLite's range caused a server error | Low | `schemas.py`, `routes/*.py` | Permissive models | `extra="forbid"` on request models, a currency pattern without `< > & " ' \``, control characters refused, `item_id`/`alert_id` limited to 1…2³¹−1, report filters limited to known values |
| 12 | Formula-injection guard let `-inf`-style text through unescaped and ignored a leading newline | Low | `routes/reports.py` | It used `float()` to detect numbers | Only plain numbers (`-12`, `3.50`) stay unescaped; all other text starting with `= + - @`, tab, CR or LF gets a leading `'` |
| 13 | SQLite file created with default permissions (world-readable on Linux) | Low | `database.py` | Default umask | The file is set to owner read/write only (`0600`) on Linux/macOS. No effect on Windows |
| 14 | The Docker container ran as root, shipped the tests and advertised the server version | Low | `Dockerfile` | Defaults | Runs as unprivileged user `stocksentry` (uid 10001), tests removed from the image, `--no-server-header`, `--proxy-headers` so rate limits see the visitor's address behind Render's proxy |
| 15 | `.gitignore` and `.dockerignore` did not cover `.env.*`, `*.sqlite`, `*.log`, keys or backups | Informational | root | Narrow patterns | Widened. No such file was ever committed (see E) |
| 16 | Data-changing actions left no trace | Informational | routes | Not implemented | `stocksentry.audit` log lines for imports, alert status changes, settings changes and data reset/clear, without note text |

Checked and found safe, with no change needed: no SQL is built from strings (all SQLAlchemy ORM; the only raw SQL is one constant `CREATE INDEX`). The frontend never uses `dangerouslySetInnerHTML`, `innerHTML` or `eval`. The frontend reads only `VITE_` variables. Error responses never contained stack traces. There are no secrets anywhere in the code or history.

---

## C. Checklist

**Implemented and verified (automated test or real-server check):**
- No secrets in source, build output or Git history (Gitleaks + regex test)
- `.env` and databases git-ignored; `.env.example` placeholders only
- Config validation and production defaults
- Debug off; no stack traces, paths or environment values in errors
- Input validation: CSV and JSON
- XSS: payloads stored as text, rendered as text (frontend test at three layouts), CSP without inline scripts
- Rate limiting with 429
- Streaming size limits
- CORS
- Security headers on real responses
- Exposed-file protection
- SQL injection
- Path traversal
- Spreadsheet formula injection
- Malformed requests
- Atomic imports and resets
- Database file permissions
- Dependency audit (pip-audit, npm audit)
- Full browser journey with CSP active in production mode (no console errors)

**Implemented but not fully verified:**
- The Dockerfile changes (non-root user, removed tests, proxy headers). There was no Docker daemon in the sandbox, so the image was not built. Render's build will be the first real build.
- HSTS: the header is sent, but browsers only honour it over HTTPS, which Render provides.
- Proxy-aware visitor IP for rate limits: correct only behind a trusted proxy (Render).

**Not applicable:**
- Password hashing, sessions, CSRF tokens and login rate limits: there is no login and no cookie. CSRF is also limited by CORS plus the JSON content type on writes.
- API key protection: the project uses no API keys.

**Not implemented:**
- Authentication or roles (excluded on purpose)
- A shared rate-limit store such as Redis: not needed with one worker
- CSP nonces for styles: `style-src` keeps `'unsafe-inline'` because React, Recharts and GSAP set inline styles
- OSV-Scanner results: it was installed, but the sandbox's network blocks `api.osv.dev`

**Requires external infrastructure:**
- Persistent encrypted backups
- A WAF or bot protection
- Centralised log storage
- Uptime monitoring

---

## D. Files modified

| File | Why |
|---|---|
| `backend/app/config.py` (new) | Validated settings, production mode, CORS origin checks |
| `backend/app/security.py` (new) | Security headers, rate limiter, static-file deny list, catch-all error response |
| `backend/app/main.py` | Uses config; CORS tightened; docs off in production; streaming body limits; headers middleware; JSON 413; static deny list |
| `backend/app/database.py` | Uses config; database file permissions |
| `backend/app/schemas.py` | Unknown fields refused; control characters refused; currency pattern |
| `backend/app/services/csv_import.py` | Text length and control-character validation; binary-file rejection |
| `backend/app/services/demo.py`, `services/analysis.py` | Atomic demo reload (`commit=False` path) |
| `backend/app/routes/inventory.py` | Filename sanitising, upload body limit, ID bounds, audit log |
| `backend/app/routes/alerts.py` | ID bounds, audit log |
| `backend/app/routes/dashboard.py` | Strict demo-controls switch, audit log |
| `backend/app/routes/reports.py` | Stricter formula guard; filter values validated |
| `backend/tests/conftest.py` | Test mode; rate limiter reset per test |
| `backend/tests/test_security.py` (new) | 80 security tests |
| `frontend/src/components/Xss.test.tsx` (new) | Frontend XSS rendering tests |
| `frontend/vite.config.ts` | Source maps off and `VITE_` prefix set explicitly |
| `Dockerfile`, `render.yaml` | Production mode, non-root user, proxy headers, demo-controls switch documented |
| `.gitignore`, `.dockerignore`, `.env.example` | Wider ignore rules; documented variables |
| `README.md`, `docs/*` | Security section and updated test counts |

---

## E. Security test results (all actually executed)

| Check | Result |
|---|---|
| Backend `pytest` | **145 / 145 passed** (65 earlier tests + 80 new security tests) |
| Frontend `vitest` | **17 / 17 passed** (3 new XSS tests) |
| `tsc -b` and `vite build` | Pass; no `.map` files in `dist` |
| Gitleaks 8.28.0, Git history (5 commits) | No leaks found |
| Gitleaks, working tree | No leaks found |
| `pip-audit -r requirements.txt` | No known vulnerabilities |
| `npm audit` | 0 vulnerabilities |
| OSV-Scanner 2.2.2 | Packages found (287 npm, 38 Python), but the vulnerability lookup was **blocked by the sandbox network**. Not verified |
| Real server, production mode | All headers present including HSTS; `/docs` and `/openapi.json` return the app shell, not the API |
| `/.env`, `/stocksentry.db`, `/.git/config`, `/..%2fbackend%2fstocksentry.db`, `/assets/x.map`, `/backend/app/main.py` | 404 for all |
| CORS preflight from `https://evil.example` | No `Access-Control-Allow-Origin` |
| 20 MB chunked upload | 413; server buffered under 3 MB |
| 12 uploads in a row | 9×200 then 429 (the earlier chunked attempt counted as the 10th) |
| Database file mode | `-rw-------` |
| Browser journey (15 steps, production mode, CSP on) | All steps passed: upload, reconciliation, detection, alerts, search/filter, status updates, restart persistence, export checked field by field. Console errors: none |
| Landing page and demo (GSAP, Lenis, live analysis) under CSP | All checks passed; console errors: none |
| Settings save and Restore demo data under the stricter schemas | Both succeeded (PUT 200, POST 200); console errors: none |

Mutation checks: each protection was temporarily disabled to confirm a test catches it. With the streaming body limits removed, the real-server test fails. With the static deny list removed, the deny-list test fails.

---

## F. Remaining vulnerabilities and risks

1. **No access control, by design (Medium).** Anyone with the link can upload, change alerts and reset or clear data. Set `STOCKSENTRY_DEMO_CONTROLS=false` after the presentation. Real store use would need sign-in.
2. **Rate limits live in memory (Low).** They reset when the server restarts and count per process. A distributed attacker with many IP addresses can still send a lot of traffic.
3. **`--forwarded-allow-ips='*'` (Low).** This is correct behind Render's proxy. If the container were exposed directly, a client could spoof its IP to dodge rate limits.
4. **`style-src 'unsafe-inline'` (Low).** It allows injected CSS but not scripts. Scripts are fully restricted.
5. **Ephemeral SQLite on Render's free plan (Informational).** Data resets on redeploy. There are no backups.
6. **Docker image not built locally (Informational).** Watch the first Render build log.
7. **OSV-Scanner not completed (Informational).** pip-audit and npm audit were clean.
8. **Not tested:** browsers other than Chrome; load testing beyond the rate-limit checks.

This does not mean the application is completely secure.

---

## G. Deployment recommendations

- Keep `STOCKSENTRY_ENV=production` on Render (the Dockerfile and `render.yaml` set it).
- After the presentation, set `STOCKSENTRY_DEMO_CONTROLS=false` in Render → Environment.
- Do not set `STOCKSENTRY_CORS_ORIGINS` unless another site must call the API, and then only with exact https origins.
- Run with one worker, which is the default command. Several workers need a shared rate-limit store.
- Before real use: add sign-in, persistent storage with backups, and centralised logs.
- Re-run `pip-audit`, `npm audit` and `gitleaks git .` before each release.

---

## H. Commands

```bash
# Tests
cd backend && python -m pytest -q            # 145 tests
cd frontend && npm test                      # 17 tests
cd frontend && npm run build

# Run locally (one window, serves the built site): Windows Command Prompt
cd frontend && npm install && npm run build
cd ..\backend && .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8010
# open http://localhost:8010

# Production-like run (Linux/macOS)
STOCKSENTRY_ENV=production python -m uvicorn app.main:app --port 8010 --proxy-headers --no-server-header

# Scanners
pip-audit -r backend/requirements.txt
(cd frontend && npm audit)
gitleaks git . --redact
```

---

## I. Final verdict

**No known critical or high vulnerabilities within the tested scope**, and **suitable for deployment as a public demo after one action**: set `STOCKSENTRY_DEMO_CONTROLS=false` once the presentation no longer needs the reset button. Running it for a real store would first require authentication, persistent backed-up storage and monitoring.
