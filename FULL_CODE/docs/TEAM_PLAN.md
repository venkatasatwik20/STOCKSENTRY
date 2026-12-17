# Two-member plan (10 days)

**Member 1**: Python backend, FastAPI, SQLite, reconciliation, detection engine, backend tests.
**Member 2**: React frontend, dashboard, CSV upload UI, charts, alert management, integration.

Both members read `docs/ARCHITECTURE.md` on day 1 and walk through `detection.py` together on day 4, so either can answer judges' questions about any part.

| Day | Member 1 | Member 2 | Shared checkpoint |
|---|---|---|---|
| 1 | Read the problem statement; set up backend, run tests | Set up frontend, run dev server | Agree on CSV columns and API shapes (`schemas.py` ↔ `types/index.ts`) |
| 2 | Understand `reconciliation.py`; add own unit tests for the formula | Layout, sidebar, top bar; understand `useInventoryData` | Both apps run together locally |
| 3 | `csv_import.py`: try every invalid case by hand | Upload panel: steps, errors table, sample downloads | Upload of `invalid_inventory.csv` shows all errors |
| 4 | `detection.py`: walk through each finding with the scenarios | Inventory table, stock bar, filters | Joint walkthrough of the detection rules |
| 5 | Alerts route and workflow rules | Item drawer: reasons, score breakdown, alert actions | Investigate → resolve works end to end |
| 6 | Reports and settings routes | Charts: trend, priority, health; chart click-through | Overview complete with real data |
| 7 | Extend tests (edge cases you find) | Responsive pass at 1440 / 1024 / 390 | Fix every bug found by the other member |
| 8 | Regenerate synthetic data if you change scenarios; check README commands on a clean machine | Accessibility pass: keyboard, focus, contrast | Fresh-clone install test |
| 9 | Fill Slide 4 numbers from real test runs | Final screenshot for Slide 3 | Rehearse script twice, time it |
| 10 | Buffer, judge Q&A practice | Buffer, demo dry run with reset | Submit; tag the repo |
