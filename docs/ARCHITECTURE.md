# STOCKSENTRY architecture

```
 Browser (React + TypeScript)                       FastAPI (Python)                         SQLite
 ┌───────────────────────────────┐   /api/*   ┌──────────────────────────────────┐   ┌───────────────────┐
 │ Pages: Overview, Inventory,   │──────────▶│ routes/  inventory, alerts,       │──▶│ analysis_runs     │
 │ Detection Centre, Alerts,     │◀──────────│          dashboard, reports       │◀──│ inventory_items   │
 │ Reports, Settings             │   JSON/CSV │ services/ csv_import → analysis   │   │ alerts            │
 │ useInventoryData (one store)  │            │ reconciliation.py → detection.py │   │ settings          │
 └───────────────────────────────┘            └──────────────────────────────────┘   └───────────────────┘
```

## Data flow for one upload

1. **Upload** (`POST /api/upload`): the browser sends the CSV and the count date.
2. **Validate** (`services/csv_import.py`): headers are normalised; each row is checked for missing values, non-numbers, fractions and negative counts; duplicate product IDs are rejected. Bad rows are returned with row numbers.
3. **Reconcile** (`reconciliation.py`): expected stock is computed from the transaction columns; record gap, physical stock and sales velocity follow.
4. **Detect and score** (`detection.py`): each row gets one finding, supporting flags, a 0–100 score with a five-factor breakdown, plain-language reasons and a recommended action.
5. **Store** (`services/analysis.py`): raw inputs *and* results are saved on the same `inventory_items` row; an `alerts` row is created for every product with a score above 0.
6. **Display**: the frontend reloads summary, items, runs and settings together, so every screen shows the same numbers.

## Design decisions

| Decision | Why |
|---|---|
| Rules, not machine learning, as the detection engine | Every alert must be explainable to a store manager and testable with known inputs. We have no labelled real-world data to train or validate a model. |
| Store computed results next to raw counts | One source of truth for dashboard, alerts and exports; re-scoring after a settings change updates them all at once. |
| Snapshots (`analysis_runs`) instead of overwriting | Gives the trend chart real history and keeps resolved alerts as an audit trail. |
| Frontend loads the whole current snapshot once | A store snapshot is hundreds of rows; local filtering is instant and avoids caching bugs. Mutations trigger one coordinated refresh. |
| Reject all copies of a duplicate product ID | Picking one silently could hide the real discrepancy. |
| Vite dev proxy for `/api` | No CORS issues and no hard-coded backend URL in browser code. |

## Main modules

- `backend/app/reconciliation.py`: pure arithmetic, no database (easy to unit test).
- `backend/app/detection.py`: classification order, scoring factors, explanation text.
- `backend/app/services/analysis.py`: applies the engine to rows, builds summaries.
- `frontend/src/hooks/useInventoryData.tsx`: single client-side store, refresh coordination, stale-on-focus reload.
- `frontend/src/components/StockBar.tsx`: the signature visual (shelf, backroom, unlocated units, expected marker).
- `frontend/src/components/ItemDrawer.tsx`: product explanation and alert workflow.
