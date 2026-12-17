# STOCKSENTRY: the Phantom Stock-Out Detector (ZENITH'26, RT-01 / R1)

**Team Ze2k26040.** STOCKSENTRY tells each Saffron store manager, every morning, which 20 shelves to check first: the shelves where the system says stock is there but the shelf is probably empty. When the manager checks a shelf, STOCKSENTRY reads what they counted, corrects the stock record and suggests a reorder, so the nightly auto-reorder works again.

| Dev window, 13 labelled stores, official `evaluate.py` | |
|---|---|
| **precision@20 (primary)** | **0.520**, against 0.396 for the official baseline (+31%) |
| best possible (ceiling) | 0.866 |
| row recall / episode recall | 0.532 / 0.313 (baseline: 0.405 / 0.199) |
| flags wasted on delisted decoys | 0.24% (baseline: 5.2%) |
| stretch: type accuracy | 0.808 (phantom 0.90, misplaced 0.42, delisted 0.98) |
| margin recovered per year, whole chain | about Rs 29.6 lakh (revenue about Rs 1.96 crore), arithmetic in section 6 |
| no-look-ahead audit | lists rebuilt from as-of copies cut at 2026-09-02 and 2026-09-15 are **identical** to the submission |

The dev score is honest: each dev store is scored by a model that never saw that store, just as the hidden test stores are.

## 1. Quick start

**Requirements:** Python 3.12 or 3.13 (the pinned libraries need 3.12+), Node 22 for the web app.

**Data:** put the pack's files (`daily_sales_inventory.parquet`, `store_master.csv`, `sku_master.csv`, `promotion_calendar.csv`, `holiday_calendar.csv`, `dev_labels.csv`, `dev_truth.csv`) in `FULL_CODE/data/`. They are not in git. Or point `STOCKSENTRY_DATA` at the folder. There are no downloaded models: the two small LightGBM models are trained by the command below in about a minute.

**Reproduce the submission (one line):**

```bash
pip install -r FULL_CODE/detector/requirements.txt && python FULL_CODE/detector/run_pipeline.py
```

This writes `submission/R1_predictions.csv` (test window) and `submission/R1_predictions_dev.csv` (honest dev lists), in about 4.5 minutes (about 1 minute with `--no-dev`). With the pinned versions the output is byte-identical (checked on Python 3.12 and 3.13).

**Everything else:**

```bash
python FULL_CODE/detector/tools/evaluate.py --submission submission/R1_predictions_dev.csv --truth FULL_CODE/data/dev_truth.csv
python FULL_CODE/detector/tools/asof_check.py --asof 2026-09-15     # the jury's no-look-ahead test, automated
python FULL_CODE/detector/run_pipeline.py --asof 2026-09-20         # lists from an as-of copy of the main table
python FULL_CODE/detector/tools/dev_report.py                       # metrics.json + impact.json (rupees, arithmetic shown)
python FULL_CODE/detector/tools/plot_shelf.py --store STR-0XRP --date 2026-09-10 --rank 3   # sales-vs-stock chart
python FULL_CODE/detector/tools/build_bundle.py                     # refresh the web app's data bundle after a new run
python FULL_CODE/detector/tools/package_submission.py               # builds Ze2k26040_R1.zip from a fresh clone, with checks
python FULL_CODE/detector/tools/validate_ml.py                     # independent ML checks (about 6 minutes)
python -m pytest FULL_CODE/detector/tests -q                        # no-look-ahead, label isolation and format tests

# web app: API
cd FULL_CODE/backend && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000   # docs at /docs
python -m pytest -q                                                 # backend tests (STOCKSENTRY_TEST_DB_URL=postgresql://... runs them on PostgreSQL)
# web app: frontend (in another terminal)
cd FULL_CODE/frontend && npm ci && npm run dev                      # http://localhost:5173
```

On first start the API creates its tables (Alembic migrations in `FULL_CODE/backend/migrations/`) and loads the R1 bundle (`FULL_CODE/backend/r1_bundle`, 10 MB, built from the pack) in about a minute. GitHub Actions (`.github/workflows/checks.yml`) runs the backend tests on SQLite and PostgreSQL and the detector tests on every push; a manual run also downloads the pack and rebuilds the submission byte for byte. `.github/` is left out of the zip by `package_submission.py`, because the rules fix the zip's top level. Deployment (API on Render, frontend on Vercel) is in [`FULL_CODE/docs/DEPLOY.md`](FULL_CODE/docs/DEPLOY.md).

## 2. The problem in plain words

The store system reorders an item only when its *recorded* stock runs low. If units are stolen, damaged, never received or put on the wrong shelf, the record stays high. The item is never reordered, the shelf stays empty, and sales quietly drop to zero. Nobody notices, because nothing ever shows as out of stock.

The data has no cameras, RFID or staff records. It has only daily sales and the system's on-hand figure. So the task is to find, from those two series alone, the shelves whose record is almost certainly wrong, and to rank them within a budget of 20 checks per store per day.

**Assumptions we make (and test):**
1. A run of zero-sales days is only suspicious *relative to that item in that store*. One slow mover legitimately goes 20 days without a sale. A fast mover going 3 days without one is a red flag. We do not use one fixed N. The model learns how surprising each run is (see the survival and log-probability features).
2. Demand is roughly stable from week to week, except around promotions, festivals and store closures. These are modelled explicitly.
3. The monthly stock count (day 1 or 2 of each month) resets the system to the truth. A count that corrects a shelf downward is a measured shrink event, and shelves that lost stock before tend to lose it again.
4. A chain-wide stop of one SKU in many stores at once is a delisting decision, not a wrong shelf.
5. The manager can check 20 shelves a day. Every list respects that budget.


## 3. Architecture

```
FULL_CODE/data/ (pack files, not in git)
      |
      v
FULL_CODE/detector/   causal features -> LightGBM detector + type classifier -> ranked lists, reasons
      |  run_pipeline.py -> submission/R1_predictions.csv
      |  tools/build_bundle.py -> FULL_CODE/backend/r1_bundle/ (10 MB)
      v
FULL_CODE/backend/    FastAPI + SQLAlchemy (SQLite or PostgreSQL), sign-in with roles
      |  /api/r1/...   lists, chain view, shelf charts, shelf checks, stock entries, evidence reports
      |  /api/...      the original snapshot reconciliation (CSV import, alerts, reports)
      v
FULL_CODE/frontend/   React + TypeScript + Vite (deployed on Vercel)
```

**The detector decides where to look; the rule engine decides what a count means.** The detector ranks shelves from sales and system stock alone, because that is all R1 provides. When a manager counts a flagged shelf (shelf and backroom), the original STOCKSENTRY reconciliation engine (`backend/app/reconciliation.py`, `detection.py`) classifies the count. Nothing on the shelf or in the backroom means phantom: on-hand is set to the count and a reorder in whole cases is suggested. An empty shelf with a stocked backroom means misplaced: stock moves back to the shelf. A count that differs from the record is corrected with a stock entry.

## 4. Method

### 4.1 Features: what the store knows at the end of day d-1

For the list of day *d*, every feature is computed from rows up to and including *d-1*. The code reads the table into a dense day x shelf matrix and makes a single forward pass, so there are no whole-table statistics and no peeking. 74 features are computed for every shelf that shows stock, in five families:

| Family | Examples | Why |
|---|---|---|
| **A. Demand surprise** | days without a sale (store closures skipped), usual sales before the run began, `log P(zero run)` from the item's own share of zero days, **empirical survival**: the share of this shelf's past zero runs (last 365 days) that lasted this long, longest gap in the past 6 months, zero sales despite a promotion | A gap is only suspicious for *this* item |
| **B. Stock behaviour** | on-hand frozen for k days, days of cover, on-hand relative to the shelf's learned reorder point, **a delivery that arrived but has not sold a single unit since**, days since the last delivery vs the usual delivery cycle | Phantom stock above the reorder point never triggers a delivery. Misplaced stock looks like "delivery in, sales stop" |
| **C. Shrink memory** | units corrected down at past monthly counts (shelf and store), days since the last count, expected invisible gap since the count | Counts are free, measured shrink labels in the unlabelled history |
| **D. Peer comparison** | share of other stores where the same SKU has also stopped selling, the SKU's sales trend in other stores | A stop everywhere at once means delisted: do not waste a check on it |
| **E. Context** | store closed, store sales trend, day of week and month, holiday, price, margin, category, format | Calendar and catalogue facts, all known in advance |

### 4.2 Model

* **Detector:** LightGBM binary classifier (7-leaf trees, 1,200 rounds at learning rate 0.03), trained on the 667,940 dev-window shelf-days of the 13 labelled stores. Positives are phantom and misplaced; delisted counts as negative. The top 20 by probability are the list, and the probability is the `confidence` column. Its average (0.49 on the dev lists) is close to the measured precision (0.52), so the number means what it says.
* **Typer (stretch):** a 3-class LightGBM classifier on the labelled shelf-days writes `predicted_type`.
* **Why small trees:** in leave-stores-out validation, deeper or longer-trained models scored *worse* on unseen stores (0.50 to 0.51, against 0.52). They learned store quirks instead of shelf behaviour.
* **Reasons:** a deterministic template reads the same features. Example: *"No sales for 5 days while system shows 37 units; usually sells about 2.0 per day; a 24-unit delivery 4 days ago has not sold at all; longest earlier gap in 6 months was 4 days; check backroom and nearby aisles"*.

### 4.3 Validation

The leaderboard scores **different stores** from the ones with labels. So we validate the same way: the 13 dev stores are split into 5 groups, and each group is scored by a model trained on the other groups only. `submission/R1_predictions_dev.csv` holds exactly these out-of-store lists. Results by format: Hyper 0.542, Market 0.527, Express 0.486. Express stores are hardest because they have fewer and slower lines. The final test model is trained on all 13 stores.

A stricter check (`FULL_CODE/detector/tools/validate_ml.py`, results in `artifacts/ml_validation.json`) also cuts time: models trained only on the other stores' labels up to 2026-08-03 score the held-out stores on the 30 days after. That gives 0.502, against 0.511 for the normal leave-stores-out models on the same days, so the dev score is not inflated by information from later dates. The same script checks that the folds never share a store and prints the type confusion matrix: misplaced is the hard class (944 of 2,274 flagged misplaced shelves typed correctly, most of the rest called phantom), which matters little in the store because both mean "go and look".

### 4.4 No look-ahead (rules 6 to 8)

* Features for day *d* use rows up to *d-1* only. `FULL_CODE/detector/tests/test_no_lookahead.py` recomputes every feature on copies of the table cut at three dates and requires **bit-identical** values.
* `FULL_CODE/detector/tools/asof_check.py` does what the jury does. It cuts the main table, reruns the whole pipeline, and compares the lists. Cuts at 2026-09-02 and 2026-09-15 reproduce the submitted rows exactly: same SKUs, ranks, confidences, reasons and types (`FULL_CODE/detector/artifacts/asof_audit.json`).
* On a copy that ends earlier, the pipeline writes lists for every window day whose *d-1* is in the data, and an empty file with a header if there are none.
* Training is deterministic (fixed seed, `deterministic=True`, fixed thread count).
* Labels reach the models only through `load_labels()`. A test recomputes every feature with `dev_truth.csv` and `dev_labels.csv` removed from the data folder and requires identical values, and another checks that the 12 test stores have no labels at all.
* Holidays are a published calendar and the date is known in advance. Promotion flags are used up to *d-1* only.

## 5. How the list behaves from day to day

Labels persist until the shelf is fixed, so the official list repeats a shelf for as long as the evidence holds. On dev, 80% of today's list was also on yesterday's list, about 4 new shelves join each day, and a flagged shelf is listed for a median of 3 days. In real use a manager fixes a shelf once. So the API also offers a `fresh` list mode. Shelves already checked in the last 7 days are rotated out, ranks 21 to 40 (kept as a reserve) move up, and each row is marked `new_today`. The submission uses the official ranking, because that is what the metric measures.

## 6. Rupees recovered per year (from `FULL_CODE/detector/artifacts/impact.json`)

* Lost sales on a wrong shelf = the item's average daily units in the 28 days before the episode began, multiplied by the unit margin (or price).
* The leak in the dev window (13 stores, 91 days): 23,156 wrong shelf-days, Rs 43.2 lakh of revenue and Rs 6.68 lakh of margin.
* A shelf is "recovered" from the day after it first appears in that store's top 20. The flag day itself is not counted.
* StockSentry recovers Rs 3,84,284 of margin in the window. **Per year for the chain: Rs 3,84,284 x (365/91 days x 25/13 stores = 7.713) = about Rs 29.6 lakh of margin, or about Rs 1.96 crore of revenue.** That is 59% of the leak.
* The baseline recovers about Rs 23.1 lakh of margin per year, so StockSentry adds about Rs 6.6 lakh per year of margin over it.
* This covers only the 800 tracked packaged SKUs. It claims no basket or loyalty effects, and it assumes June to September is typical (festive months are probably higher).

## 7. Stretch: phantom vs misplaced vs delisted

The three have different signal shapes, and the typer learns them:
* **Phantom:** sales stop, on-hand freezes, often with a history of downward count corrections. It ends at a delivery or at the monthly count, when on-hand drops, often to 0.
* **Misplaced:** stock *arrives* (on-hand jumps by whole cases), then sales stop at once. It ends when sales resume with no delivery.
* **Delisted:** the same SKU stops in many stores on the same day, and no delivery follows. It ends with a write-off to 0.

Accuracy: phantom 0.90, delisted 0.98, misplaced 0.42 (misplaced is often confused with phantom while it is happening). Only 0.24% of flags are spent on delisted decoys.


## 8. Web app and API

**Database tables** (`backend/app/models_r1.py`, plus the original `models.py`): `stores`, `skus`, `daily_inventory` (keyed by store, SKU and date, so a shelf's history is one range read), `dev_labels` (public dev labels, shown on dev-store charts only), `model_runs`, `shelf_flags` (ranks 1-20 plus 20 reserve candidates), `stock_entries` (the on-hand ledger), `shelf_checks` (each verdict, with the rule engine's finding), `users`. The schema is created and changed by Alembic migrations (`backend/migrations/`), run at start-up; a database made before migrations existed is adopted in place without losing rows.

| Endpoint | Who | Purpose |
|---|---|---|
| `POST /api/auth/login`, `GET /api/auth/me` | anyone / signed in | sign in (JWT bearer token) |
| `GET/POST /api/auth/users`, `PATCH /api/auth/users/{id}` | admin | create accounts; change role or store, reset a password, switch an account off |
| `POST /api/auth/password`, `POST /api/auth/logout-all` | signed in | change your own password; sign out on every device |
| `GET /api/r1/stores/{id}/lists/{date}?mode=official\|fresh` | reader* | the morning list |
| `GET /api/r1/chain/{date}` | reader*, not store managers | one line per store |
| `GET /api/r1/stores/{id}/skus/{sku}/series?end=&days=` | reader* | sales-vs-stock chart data with deliveries, count corrections, flags, checks |
| `POST /api/r1/shelf-checks` | signed in | record counts or an outcome; corrects the record |
| `POST/GET /api/r1/stock-entries` | signed in | the stock-entry ledger |
| `GET /api/r1/reports/{dev-score\|impact\|asof-audit\|feature-importance\|ml-validation}` | reader* | evidence for the jury |
| `/api/summary`, `/api/items`, `/api/upload`, `/api/alerts/...`, `/api/reports/...` | reader* / signed in for writes | the original snapshot reconciliation |

*reader: signed-in users, or anyone when `STOCKSENTRY_PUBLIC_READ=true` (on for the judge demo, off by default in production). Store managers only see and change their own store.

## 9. Security

* **Sign-in:** passwords hashed with scrypt and a per-user salt. Short-lived JWT bearer tokens (8 hours by default); a header rather than a cookie, because the frontend and the API are on different sites. A wrong email and a wrong password get the same answer in the same time.
* **Tokens end when they should:** changing a password, role, store or active state, or "sign out everywhere", ends every older token of that account. Tokens carry an issuer and audience, and the server refuses expired, unsigned (`alg: none`) or foreign tokens. Password changes share the sign-in rate limit.
* **Roles:** admin, area manager, store manager (one store only). Every write needs a signed-in user. Clearing data and changing settings need an admin. An admin cannot remove their own admin access.
* **Stock ledger:** entries are added in date order and never dated in the future, so each entry's "before" figure stays true. Saves on the same shelf take turns (a PostgreSQL advisory lock, or a lock in the process on SQLite), so two people saving at once cannot lose an update.
* **Dependencies:** checked with pip-audit (no known vulnerabilities in either requirements file on 2026-12-17).
* **Production start-up refuses unsafe settings:** a missing or short `STOCKSENTRY_JWT_SECRET`, a CORS origin of `*` or plain http, or a short admin password.
* **Kept from the original app:** security headers (CSP, HSTS, nosniff, frame-ancestors none), per-visitor rate limits (sign-in: 10 tries per 5 minutes), body size limits, strict input validation (ids are pattern-checked before any query), formula-safe CSV exports, no stack traces, a non-root container.
* **Data:** all data is synthetic. Hidden test labels are never used, and the API never serves labels for test stores. Reasons describe stock, never people: "units missing" is never phrased as theft.

## 10. Responsibility and limits

* The budget is respected (never more than 20 checks a day), and every flag carries a reason the manager can check against the chart and overrule.
* Fairness across formats is reported: Express stores score lower (0.49 against 0.54 for Hypers), so managers there should expect more false alarms.
* The model learned from 3 months of summer labels. Retrain after the festive season. Confidence is a ranking score that is roughly calibrated on dev (mean 0.49 against a measured precision of 0.52), not a guarantee.
* The free hosting tier sleeps when idle and does not keep data written there across restarts unless `STOCKSENTRY_DB_URL` points to PostgreSQL (see DEPLOY.md).

## 11. Project layout

```
README.md
submission/R1_predictions.csv          test lists (the scored file)
submission/R1_predictions_dev.csv      honest dev lists (leave-stores-out)
FULL_CODE/
  detector/     stocksentry package, run_pipeline.py, tools/ (official evaluate.py and baseline.py unchanged), tests/, artifacts/
  backend/      FastAPI app (app/), migrations/ (Alembic), r1_bundle/ (data for the web app), tests/
  frontend/     React app, vercel.json
  deploy/       Dockerfile for Render, render.yaml
  docs/         DEPLOY.md, earlier design docs (APP_README_v1.md describes the first, snapshot-only version)
  data/         (not in git) put the pack's data files here
```

## 12. AI use and credits

Built by team Ze2k26040 for ZENITH'26. Claude (Anthropic) was used to write code, tests and documentation drafts for both the original snapshot app and the R1 detector and merge. The team reviewed, ran and tested the output. All data is synthetic (TalentAP Mega Hackathon 2026); Saffron Retail Group and its brands are fictional.
