# STOCKSENTRY

**Detect the invisible. Recover the available.**

STOCKSENTRY finds **phantom stock-outs**: products the inventory system says are in stock, but that customers cannot find on the shelf. It shows a store manager which products to check first, explains why, and records what the check found.

**[Open the live demo →](https://stocksentry-1j7i.onrender.com)**  ·  [How it works](#how-detection-works)  ·  [Run it locally](#run-it-locally)

> Built for **ZENITH 2K26**, problem **RT-01: The Phantom Stock-Out Detector** (Retail Track). Everything in the demo is **synthetic** data; nothing comes from a real store.
>
> The live demo runs on Render's free plan. The first visit after a quiet spell can take up to a minute to load, and the data resets to the demo set whenever the server restarts.

![STOCKSENTRY overview dashboard: KPI cards, priority distribution, discrepancy trend, inventory health, the Verify first queue and flagged products](docs/screenshots/dashboard_desktop.png)

---

## Contents

- [The problem](#the-problem)
- [What STOCKSENTRY does](#what-stocksentry-does)
- [Try it in 2 minutes](#try-it-in-2-minutes)
- [Screenshots](#screenshots)
- [Features](#features)
- [How detection works](#how-detection-works)
- [Architecture and tech stack](#architecture-and-tech-stack)
- [Run it locally](#run-it-locally)
- [Using the app](#using-the-app)
- [CSV upload](#csv-upload)
- [Testing](#testing)
- [API reference](#api-reference)
- [Project structure](#project-structure)
- [Deploying online](#deploying-online-render-free)
- [Security](#security)
- [Limitations and next steps](#limitations-and-next-steps)
- [AI use and credits](#ai-use-and-credits)

---

## The problem

A supermarket's system shows **90 units of Toned Milk 1L**, but the shelf and the backroom are both empty. Because the record says 90, no reorder is triggered. The product sells about 14 units a day at ₹58, so the store loses roughly **₹800 a day** until someone notices. *(Illustrative figures.)*

This is a **phantom stock-out**: the stock exists only on paper. It happens because:

- **Records are not reconciled with physical counts often enough**, so wrong records keep driving replenishment.
- **Shelf and backroom stock are not tracked separately**, so an empty shelf with stock in the backroom looks the same as stock that is really missing.
- **Sales, returns, transfers and write-offs are posted late or wrongly**, so the record slowly drifts away from reality.

Most inventory screens show only one number, the system record, so an empty shelf still looks fine.

## What STOCKSENTRY does

For every product it compares **three numbers**:

| Number | Where it comes from |
|---|---|
| **System record** | What the inventory system believes is in stock |
| **Expected stock** | What the period's transactions say should be there |
| **Physical count** | Shelf + backroom, counted by staff |

From those three numbers it:

1. **Names the cause.** Each product gets one of 8 findings: suspected phantom stock-out, replenish from backroom, record error, unaccounted stock, ledger anomaly, genuine stock-out, low shelf cover or no discrepancy. Each finding comes with a recommended action, such as "move stock to the shelf", "fix the record" or "investigate a loss".
2. **Ranks what to count first** with a transparent 0–100 priority score built from five visible factors.
3. **Tracks every alert** from *open* to *investigating* to *resolved*, recording what the recount showed: stock found, record corrected, loss confirmed or no discrepancy.
4. **Keeps history.** Each uploaded count is a snapshot, so trends over weeks are visible and older alerts stay as a read-only audit trail.

Every result can be traced back to the rules and the numbers in the uploaded file. There is no black-box model.

## Try it in 2 minutes

On the [live demo](https://stocksentry-1j7i.onrender.com):

1. **Landing page → "Try it on one product".** Pick *Coffee 200g* or *Toned Milk 1L* and change the shelf or backroom counts with the − and + buttons. The result updates live from the same engine the dashboard uses.
2. **Open Dashboard.** The overview shows 44 synthetic products, 14 needing verification, 4 high-priority phantom suspects and about ₹29,554 of stock on record but not located.
3. **Click "Review" on Toned Milk 1L.** The panel shows the recommended action, where the stock is, why it was flagged, the score breakdown and the full reconciliation ledger.
4. **Start investigation, then Resolve** with what the recount found. The alert moves through the workflow and the KPIs update.
5. **Detection Centre** shows the formula, the 8 rules in order, the scoring table, and 10 labelled test scenarios with the finding each one was designed for and whether the engine produced it.
6. **Reports → Export** downloads the discrepancy report as a CSV.
7. **Inventory → Import new count** lets you upload your own CSV. Use the sample files from the import panel, including a deliberately broken one that shows every validation message.

## Screenshots

| Landing page | Interactive demo |
|---|---|
| ![Landing page with the headline "Your inventory says it's there. Is it really?" and a live dashboard preview](docs/screenshots/landing_page.png) | ![Demo: Coffee 200g with an empty shelf and 42 units in the backroom, analysed as unaccounted stock with a recommended action](docs/screenshots/demo.png) |
| **Product detail** | **Detection Centre** |
| ![Product detail panel for Toned Milk 1L: suspected phantom stock-out, High 100, recommended action, stock position and explanation](docs/screenshots/product_detail.png) | ![Detection Centre: the reconciliation formula and the 8 classification rules in order](docs/screenshots/detection_centre.png) |

The dashboard also works on tablets and phones:

<img src="docs/screenshots/dashboard_mobile.png" alt="Overview dashboard on a phone" width="260">

## Features

**Detection**
- Reconciles every product: expected stock from transactions vs the system record vs the physical count.
- Separates shelf and backroom, so an empty shelf with backroom stock becomes a *replenish* task, not a loss.
- 8 findings, checked in a fixed order, each with a plain-language explanation and recommended action.
- 0–100 priority score from five capped factors: empty shelf, stock not located, size of the gap, sales speed and value at risk.
- Adjustable tolerance and priority thresholds; changing them re-scores the current snapshot.

**Workflow**
- "Verify first" queue of the highest-priority alerts.
- Week-over-week change on the dashboard figures ("Up 7 flagged since 23 Nov").
- **Recurring** tag for products flagged in 3 of the last 4 snapshots, and **New** for products flagged for the first time since the previous count.
- A product history chart in every product panel: system record against counted stock across recent snapshots, so a one-off miscount is easy to tell from a real, ongoing gap.
- Alert lifecycle: open → investigating → resolved (with outcome and note) → reopen if needed.
- Weekly snapshots with a discrepancy trend chart; alerts on older snapshots are kept read-only as history.

**Data in and out**
- CSV import with strict validation: wrong file type, missing columns, empty files, bad values and duplicate product IDs are rejected with row numbers, never silently dropped.
- Flexible headers (`Product ID`, `product_id`, comma, semicolon or tab separated, UTF-8 or UTF-16).
- CSV exports: discrepancy report (filterable), all products, snapshot history, protected against spreadsheet formula injection.

**Interface**
- Overview, Inventory, Detection Centre, Alerts, Reports and Settings pages, plus a landing page with a live demo.
- Comfortable and Compact density, a collapsible menu, global search, keyboard-accessible dialogs, and reduced-motion support.
- Requests time out after 15 seconds with a clear "Try again" message instead of loading forever.
- Responsive from phone to wide desktop.

**Engineering**
- 157 backend tests (80 of them security tests) and 25 frontend tests.
- Security headers, rate limits, size limits and input validation, documented in `docs/SECURITY_REPORT.md`.
- Deployed as one Docker service: FastAPI serves both the API and the built React app.

## How detection works

**Reconcile**

```
Expected stock = opening + received + valid returns − sold − transfers out − recorded adjustments
```

**Classify** (checked in order, first match wins; `tolerance` from Settings, default 0):

1. Shelf = 0, backroom = 0, record > 0 → **Suspected phantom stock-out**
2. Record = 0 and count = 0 → **Genuine stock-out** (reorder, no alert)
3. Count ≠ record, but count = expected → **Record error** (stock is fine, record is wrong)
4. Count < record, not explained by transactions → **Unaccounted stock**
5. Count > record unexplained, or record ≠ expected, or expected < 0 → **Ledger anomaly**
6. Shelf = 0, backroom > 0 → **Replenish from backroom**
7. Shelf < one day of sales, backroom > 0 → **Low shelf cover**
8. Otherwise → **No discrepancy**

An empty shelf alone is never treated as missing stock. Every finding is a *possible* discrepancy until a person resolves the alert with the outcome of the physical check.

**Score** (0–100, the capped sum of five factors):

| Factor | Max | Awarded when |
|---|---|---|
| Shelf availability | 35 | Shelf empty while record > 0 (15 if under one day of cover) |
| Stock not located | 15 | Nothing in the backroom either |
| Discrepancy size | 25 | Largest of \|record − count\| and \|record − expected\|, relative to stock size |
| Sales velocity | 15 | Full at ≥ 10 units/day (only if another factor scored) |
| Value at risk | 10 | Full at ≥ 5,000 of stock on record but not located |

High ≥ 70, Medium ≥ 40, Low > 0 (editable in Settings). The score is a **ranking aid** for deciding what to count first. It is not a validated probability of loss.

**Worked example** (from the demo data):

| | Value |
|---|---|
| Input | Toned Milk 1L: opening 164, received 26, returns 2, sold 98, transfers 0, adjustments 4; record 90; shelf 0; backroom 0; ₹58 each |
| Expected | 164 + 26 + 2 − 98 − 0 − 4 = **90**, the same as the record, so the transactions agree |
| Count | 0 + 0 = **0**, so 90 units are on record but not located |
| Finding | Shelf and backroom empty, record > 0 → **Suspected phantom stock-out** |
| Score | 35 + 15 + 25 + 15 + 10 = **100 → High** |
| Action | Count every location. If nothing is found, set the record from 90 to 0 so replenishment triggers, then reorder. |

---

## Architecture and tech stack

```
 Browser (React app)  ──/api──▶  FastAPI  ──▶  reconciliation.py  (expected stock)
   landing page                      │          detection.py       (findings, score, explanation)
   dashboard pages                   │
                                     └──▶  SQLAlchemy ──▶ SQLite  (snapshots, items, alerts, settings)
 In production one Docker container serves both the built React app and the API from one URL.
```

| Layer | Tools | Why |
|---|---|---|
| Frontend | React 18 + TypeScript, Vite, Tailwind CSS, Recharts, React Router; GSAP and Lenis for the landing page | Typed UI, fast builds, consistent design tokens |
| Backend | Python 3.11+, FastAPI, Pydantic 2, Pandas, SQLAlchemy 2 | Validated API, robust CSV parsing, one language for the logic |
| Database | SQLite (one file, created automatically) | Zero setup for a prototype |
| Tests | Pytest, Vitest + React Testing Library | 157 backend + 25 frontend tests |
| Hosting | Docker on Render (free plan) | One service, one URL |

No paid APIs, no cloud services, no sign-in. More detail is in `docs/ARCHITECTURE.md`.

---

## Run it locally

The live demo is the quickest way to see STOCKSENTRY. Run it locally to review the code, run the tests, or keep your own data (the free hosting resets data on restart).

**You need:** Python 3.11+ (`python --version`) and Node.js 20.19+ with npm (`node --version`).

### Option A: one window (simplest)

The backend serves the built website, so only one server is needed.

**Windows (PowerShell):**
```powershell
cd STOCKSENTRY\frontend
npm install
npm run build
cd ..\backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

**macOS / Linux:**
```bash
cd STOCKSENTRY/frontend && npm install && npm run build
cd ../backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Open <http://localhost:8000>. On first start the database file `backend/stocksentry.db` is created and the synthetic demo data (four weekly snapshots) is loaded automatically. <http://localhost:8000/api/health> should return `{"status":"ok"}`, and the interactive API docs are at <http://localhost:8000/docs>.

### Option B: development mode (live reload)

Terminal 1, backend:
```bash
cd backend
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

Terminal 2, frontend:
```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite forwards every `/api/...` call to the backend on port 8000.

### Option C: Docker

```bash
docker build -t stocksentry .
docker run -p 8000:8000 stocksentry
```
Then open <http://localhost:8000>.

**Common problems on Windows**
- *"running scripts is disabled"* when activating the venv: run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
- *"pip is not recognised"*: use `python -m pip ...`.
- *"only one usage of each socket address"*: port 8000 is busy, so use `--port 8010` and open that port instead.

To start with an empty database, set `STOCKSENTRY_SEED_DEMO=false` before starting. All settings are listed under [Security](#security).

---

## Using the app

| Screen | What it does |
|---|---|
| **Landing page** (`/`) | Product introduction: live dashboard preview, the phantom stock-out problem, workflow, capabilities, interactive demo and tech stack. Details in `docs/LANDING_PAGE.md` |
| **Demo** (`/demo`) | The interactive demonstration on its own. Runs the real engine through `POST /api/analyse`; nothing is saved |
| **Overview** (`/overview`) | KPI strip, "Verify first" queue, priority distribution (click a bar to open the filtered alerts), discrepancy trend across snapshots, inventory health by finding, flagged products table |
| **Inventory** | Every product with search, finding and priority filters, the stock-position bar, CSV import and export |
| **Detection Centre** | The reconciliation formula, the classification rules in order, the scoring factors, the labelled test scenarios (pass/fail), snapshot history, re-run analysis |
| **Alerts** | Filter by status and priority, search, open a product to investigate and resolve |
| **Reports** | CSV exports: discrepancy report (filtered), all products, snapshot history |
| **Settings** | Count tolerance, priority thresholds, currency; restore demo data; clear all data |

Clicking any product opens the detail panel: recommended action, where the stock is, why it was flagged, the score breakdown, and the reconciliation ledger. From there you can **Start investigation**, **Resolve** (choose what the count showed: stock found, record corrected, loss confirmed, no discrepancy on recount), or **Reopen**.

There is **no login** in this prototype. Every visitor shares the same demo store.

---

## CSV upload

Inventory → **Import new count** → choose a `.csv` file → set the count date → **Upload and analyse**.

Required columns (header names are case-insensitive; spaces are fine, so `Product ID` works):

| Column | Meaning |
|---|---|
| `product_id` | Unique SKU (one row per product) |
| `product_name` | Display name |
| `opening_stock` | Units at the start of the period |
| `stock_received` | Units received |
| `units_sold` | Units sold |
| `returns` | Valid customer returns put back into stock |
| `transfers_out` | Units sent to other stores or warehouses |
| `recorded_stock` | What the inventory system shows now |
| `shelf_count` | Units counted on the shelf |
| `backroom_count` | Units counted in the backroom |

Optional: `category`, `unit_price` (for value-at-risk estimates), `adjustments` (recorded write-offs, positive numbers reduce stock), `period_days` (default 7), `scenario` (free-text label).

Validation rules:
- Wrong file type, empty file, or missing required columns → the whole file is rejected with a message.
- Missing values, text in number fields, fractions, negative counts → that row is rejected and listed with its row number.
- Duplicate `product_id` → **all** copies are rejected (the app cannot know which one is right).
- Valid rows are imported; rejected rows are reported, never silently dropped.
- The count date cannot be earlier than the current snapshot.

Sample files (download them from the import panel too):
- `backend/sample_inventory.csv`: latest synthetic snapshot, 44 products, includes test scenarios TS-01 to TS-10
- `backend/sample_data/week_1.csv` … `week_3.csv`: earlier synthetic snapshots for the trend chart
- `backend/sample_data/invalid_inventory.csv`: deliberately broken file that triggers every validation message

To regenerate the synthetic data: `cd backend && python scripts/generate_sample_data.py`.

---

## Testing

```bash
cd backend
pytest -q          # 157 backend tests (80 of them security tests)

cd ../frontend
npm test           # 25 frontend tests (Vitest + React Testing Library)
```

The backend tests cover: the reconciliation formula, normal stock, empty shelf with positive record, backroom-only stock, record mismatch, unaccounted stock, negative ledger, zero inventory, invalid CSV (type, columns, empty), missing and invalid values, duplicate product IDs, high-priority generation, score bounds, tolerance, alert investigate/resolve/reopen, outcome and note rules, locked alerts on old snapshots, CSV exports, settings re-scoring, and that every labelled demo scenario produces its designed finding.

Frontend checks: `npm test`, `npm run typecheck` and `npm run build`. A full audit report is in `docs/AUDIT_REPORT.md`, and the security audit is in `docs/SECURITY_REPORT.md`.

To test the detection engine by hand, open **Detection Centre → Labelled test scenarios**: each TS row shows the finding it was designed for and whether the engine produced it.

---

## Resetting demo data

- In the app: **Settings → Restore demo data** (or **Clear all data** for an empty start).
- From the API: `POST /api/demo/reset` or `POST /api/demo/clear`.
- Or delete `backend/stocksentry.db` and restart the backend.

---

## API reference

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness check |
| GET | `/api/summary` | KPIs and distributions for the current snapshot |
| GET | `/api/items` | All products of the current snapshot with results and alert state |
| GET | `/api/items/{id}` | One product |
| GET | `/api/items/{id}/history` | The same product in up to 8 snapshots, oldest first |
| GET | `/api/runs` | All snapshots with totals (trend chart) |
| POST | `/api/analyse` | Analyse one product row without saving (landing-page demo) |
| POST | `/api/upload` | Multipart `file` + `snapshot_date`; validates, analyses, stores |
| PATCH | `/api/alerts/{id}` | `{status, resolution?, note}` |
| POST | `/api/analysis/rerun` | Re-score the current snapshot |
| GET / PUT | `/api/settings` | Tolerance, thresholds, currency |
| GET | `/api/reports/discrepancies.csv` | `?priority=High&status=open&include_all=true` |
| GET | `/api/reports/runs.csv` | Snapshot history |
| GET | `/api/sample-csv`, `/api/sample-csv/invalid` | Sample downloads |
| POST | `/api/demo/reset`, `/api/demo/clear` | Demo data control |

---

## Project structure

```
STOCKSENTRY/
├── backend/
│   ├── app/
│   │   ├── main.py              FastAPI app, startup, error handlers, static site
│   │   ├── config.py            Validated settings from environment variables
│   │   ├── security.py          Security headers, rate limits, file protection
│   │   ├── database.py          SQLite engine and session
│   │   ├── models.py            AnalysisRun, InventoryItem, Alert, Setting
│   │   ├── schemas.py           Pydantic request/response models
│   │   ├── reconciliation.py    Expected-stock arithmetic (pure functions)
│   │   ├── detection.py         Classification, scoring, explanations
│   │   ├── routes/              inventory, alerts, dashboard, reports
│   │   └── services/            csv_import, analysis, demo
│   ├── scripts/generate_sample_data.py
│   ├── sample_data/             week_1..3.csv, invalid_inventory.csv
│   ├── sample_inventory.csv
│   ├── tests/                   test_detection, test_api, test_audit, test_security
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── landing/             Landing page sections and the interactive demo
│   │   ├── pages/               Overview, Inventory, DetectionCentre, Alerts, Reports, Settings
│   │   ├── components/          Badges, Charts, InventoryTable, ItemDrawer, StockBar, UploadPanel, Common
│   │   ├── hooks/               useInventoryData (single data store), useToast, usePersistentState
│   │   ├── layouts/AppLayout.tsx
│   │   ├── services/api.ts
│   │   ├── types/  utils/
│   └── package.json, vite.config.ts, tailwind.config.js
├── Dockerfile, render.yaml      One-service deployment
└── docs/                        Architecture, security and audit reports, presentation material, screenshots
```

## Deploying online (Render, free)

The `Dockerfile` builds the React app and serves it from FastAPI, so the whole product is **one web service with one URL**. The live demo above was deployed this way.

1. Push the repository to GitHub.
2. Sign in at <https://render.com>.
3. **New → Web Service.** Either connect GitHub and pick the repository, or open the **Public Git Repository** tab and paste the repository URL.
4. Settings: Language **Docker**, Branch `main`, Region of your choice, Instance type **Free**. Under **Advanced**, set Health Check Path to `/api/health`. (Or use **New → Blueprint**, which reads `render.yaml`.)
5. Click **Deploy Web Service**, wait about 5 minutes, and open the `https://….onrender.com` link.

Free-plan behaviour to know:
- The service sleeps after about 15 minutes without visits; the next visit takes about a minute to wake it.
- SQLite lives on the container's temporary disk. Each restart or redeploy starts again from the synthetic demo data, so uploads and alert changes do not persist. That's fine for a demo; real use needs a persistent disk or PostgreSQL.
- After a public demo, set the environment variable `STOCKSENTRY_DEMO_CONTROLS=false` so visitors cannot reset or clear the data.

## Security

STOCKSENTRY has no sign-in by design. What protects it (details and test evidence in `docs/SECURITY_REPORT.md`):

- Security headers on every response: Content-Security-Policy (no inline scripts, no framing), `nosniff`, Referrer-Policy, Permissions-Policy, HSTS in production.
- Per-visitor rate limits (HTTP 429): uploads 10/min, exports 30/min, settings and data resets 20/min, landing demo 120/min, other API reads 600/min.
- Size limits enforced while the body streams in: 2 MB per CSV, 64 KB for JSON requests.
- Strict validation of CSV files and JSON bodies (types, ranges, text length, control characters, unknown fields refused).
- Exported CSVs neutralise spreadsheet formulas (`=`, `+`, `-`, `@`).
- The web server never serves dot-files, databases, logs, source maps or source code.
- Configuration is validated at start-up; production mode turns off `/docs`, refuses `*` and non-https CORS origins, and the Docker image runs as a non-root user.

| Variable | Default | Purpose |
|---|---|---|
| `STOCKSENTRY_ENV` | `development` | `production` adds HSTS, hides `/docs`, requires https CORS origins (the Docker image sets this) |
| `STOCKSENTRY_DB_URL` | `backend/stocksentry.db` | SQLite file (must start with `sqlite:///`) |
| `STOCKSENTRY_SEED_DEMO` | `true` | Load synthetic demo data into an empty database |
| `STOCKSENTRY_DEMO_CONTROLS` | `true` | Allow "Restore demo data" and "Clear data"; set `false` on a public site |
| `STOCKSENTRY_CORS_ORIGINS` | Vite dev ports (none in production) | Other sites allowed to call the API; never `*` |
| `STOCKSENTRY_RATE_LIMIT` | `true` | Request limits per visitor |
| `STOCKSENTRY_API_DOCS` | on in development | Interactive API docs at `/docs` |

There are no API keys or passwords anywhere in the project. Set variables in your shell or on the host (Render → Environment); the app does not read a `.env` file itself.

## Limitations and next steps

**Limitations**
- Prototype only: no authentication by design, single store, single shared database. Anyone with the deployed link can upload, change alert statuses and (unless `STOCKSENTRY_DEMO_CONTROLS=false`) reset the demo data. Rate limits slow abuse but do not prevent it.
- Detection depends on a physical count being uploaded; it does not count stock itself.
- Thresholds and score weights are reasoned defaults, not calibrated on real store data.
- Alerts belong to one snapshot; a new upload starts a fresh set of alerts (older alerts stay as history and are read-only).

**Next steps**
- Pilot in one store with real weekly counts, record each alert outcome, and tune the score weights and thresholds from those outcomes.
- Read sales and receipts directly from the store's POS or ERP instead of CSV files.
- Add sign-in, multiple stores and roles before real use, plus persistent storage with backups.

## AI use and credits

Built by a two-person team for ZENITH 2K26. Claude (Anthropic) was used to generate the code, tests, synthetic data and documentation drafts. The team reviewed, ran and tested the output. All demo data is synthetic and generated by `backend/scripts/generate_sample_data.py`.
