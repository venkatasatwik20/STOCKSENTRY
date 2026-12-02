# STOCKSENTRY

**Detect the invisible. Recover the available.**

STOCKSENTRY finds *phantom stock-outs*: products the inventory system says are in stock but that customers cannot find on the shelf. For every product it compares three numbers:

1. **System record**: what the inventory system believes.
2. **Expected stock**: what transactions say should be there.
3. **Physical count**: shelf + backroom, counted by staff.

It then classifies each product (phantom, replenish from backroom, record error, unaccounted stock, ledger anomaly, genuine stock-out, low shelf, healthy), ranks it with a transparent 0–100 priority score, and tracks each alert from *open* to *resolved* with the outcome of the physical check.

> Built for ZENITH 2K26, problem RT-01 (The Phantom Stock-Out Detector, Retail Track). All sample data is **synthetic**: product IDs start with `SYN-` and do not come from a real store.

---

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide icons, React Router, GSAP and Lenis (landing page motion) |
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic 2, Pandas |
| Database | SQLite (single file, created automatically) |
| Tests | Pytest (145 backend tests, incl. 80 security tests), Vitest + React Testing Library (17 frontend tests) |

No paid APIs, no cloud services, no sign-in.

---

## Prerequisites

- **Python 3.11 or newer** (`python --version`)
- **Node.js 20.19 or newer** with npm (`node --version`). Vite 7 needs it.
- Git (optional)

---

## 1. Backend setup

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

On first start the database file `backend/stocksentry.db` is created and the synthetic demo data (four weekly snapshots) is loaded automatically. Check it is running: <http://localhost:8000/api/health> should return `{"status":"ok"}`. Interactive API docs: <http://localhost:8000/docs>.

To start with an empty database instead, set `STOCKSENTRY_SEED_DEMO=false` before starting. On a public deployment you can switch off the reset and clear buttons with `STOCKSENTRY_DEMO_CONTROLS=false`.

## 2. Frontend setup

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173> for the landing page; the dashboard is at <http://localhost:5173/overview>. Vite forwards every `/api/...` call to the backend on port 8000, so no extra configuration is needed.

Production build: `npm run build` then `npm run preview` (serves on port 4173 and still proxies `/api`).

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

---

## Testing

```bash
cd backend
pytest -q          # 145 backend tests (80 of them security tests)

cd ../frontend
npm test           # 17 frontend tests (Vitest + React Testing Library)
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
│   │   ├── main.py              FastAPI app, startup, error handlers
│   │   ├── database.py          SQLite engine and session
│   │   ├── models.py            AnalysisRun, InventoryItem, Alert, Setting
│   │   ├── schemas.py           Pydantic response/request models
│   │   ├── reconciliation.py    Expected-stock arithmetic (pure functions)
│   │   ├── detection.py         Classification, scoring, explanations
│   │   ├── routes/              inventory, alerts, dashboard, reports
│   │   └── services/            csv_import, analysis, demo
│   ├── scripts/generate_sample_data.py
│   ├── sample_data/             week_1..3.csv, invalid_inventory.csv
│   ├── sample_inventory.csv
│   ├── tests/                   test_detection.py, test_api.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          Badges, Charts, InventoryTable, ItemDrawer, StockBar, UploadPanel, Common
│   │   ├── hooks/               useInventoryData (single data store), useToast, usePersistentState
│   │   ├── layouts/AppLayout.tsx
│   │   ├── pages/               Overview, Inventory, DetectionCentre, Alerts, Reports, Settings
│   │   ├── services/api.ts
│   │   ├── types/index.ts
│   │   └── utils/               format, labels
│   └── package.json, vite.config.ts, tailwind.config.js
└── docs/                        architecture, presentation script, judge Q&A, team plan, slide copy
```

## Deploying online (Render, free)

The repository includes a `Dockerfile` that builds the React app and serves it from FastAPI, so the whole product is **one web service with one URL**.

1. Push this repository to GitHub.
2. Sign in at <https://render.com> with GitHub.
3. **New → Blueprint**, pick the repository. Render reads `render.yaml` and creates a free Docker web service called `stocksentry`. (Or **New → Web Service**, pick the repo, Runtime **Docker**, Instance type **Free**.)
4. Wait for the build (about 5 minutes) and open the `https://….onrender.com` link.

Free-plan behaviour to know:
- The service sleeps after about 15 minutes without visits; the next visit takes about a minute to wake it.
- SQLite lives on the container's temporary disk. Each restart or redeploy starts again from the synthetic demo data, so uploads and alert changes do not persist. Fine for a demo; use a paid disk or PostgreSQL for real use.

Run the same container locally: `docker build -t stocksentry .` then `docker run -p 8000:8000 stocksentry`, and open <http://localhost:8000>.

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

## Known limitations

- Prototype only: no authentication by design, single store, single shared database. Anyone with the deployed link can upload, change alert statuses and (unless `STOCKSENTRY_DEMO_CONTROLS=false`) reset the demo data. Rate limits slow abuse but do not prevent it.
- Detection depends on a physical count being uploaded; it does not count stock itself.
- Thresholds and score weights are reasoned defaults, not calibrated on real store data.
- Alerts belong to one snapshot; a new upload starts a fresh set of alerts (older alerts stay as history and are read-only).
