# Slide copy draft (to be checked against the official RT-01 PDF and the template's word limits)

> DRAFT. The official problem statement and the PPT template were not available when this was written. Root causes and wording must be checked against the PDF before pasting into the template. Team ID, Team Name, Track, College and Problem ID are left for you to fill.

## Slide 1: Team & Problem

**Who is the user? One real situation they face**
A supermarket store manager responsible for on-shelf availability. Monday morning, the inventory system shows 90 units of Toned Milk 1L in stock. A customer cannot find any. The shelf is empty and so is the backroom. Because the system still reports 90 units, automatic replenishment never triggers, and the product stays unavailable until someone notices. The manager loses about 14 sales a day on this item alone and has no report that shows the gap, because every report reads from the same wrong record. (Illustrative figures from our synthetic dataset.)

**Root causes**
P1: Inventory records and actual physical stock are not reconciled consistently, so record errors persist and drive replenishment.
P2: Shelf and backroom stock are not visible separately, so an empty shelf with backroom stock looks identical to missing stock.
P3: Sales, returns, transfers and write-offs are posted late or inaccurately, so the system record drifts from what the transactions imply.

## Slide 2: Our Approach

**Solution**
STOCKSENTRY reconciles three numbers for every product: the system record, the stock expected from transactions, and the physical shelf and backroom count. It classifies each discrepancy, ranks it with an explainable 0–100 priority score, and tracks each alert until a physical check resolves it.

**Parts | Cause addressed | How it works**
Reconciliation engine | P1, P3 | Expected = opening + received + returns − sold − transfers − adjustments; compared with record and count
Shelf/backroom analysis | P2 | Separates "replenish from backroom" from "nothing found anywhere"
Discrepancy classifier | P1, P2, P3 | 8 ordered rules: phantom, record error, unaccounted, ledger anomaly, replenish, low shelf, genuine stock-out, healthy
Priority scoring | P1 | 5 visible factors: shelf availability, not located, gap size, sales velocity, value at risk
Alert workflow | P1 | Open → investigating → resolved with outcome; "suspected" until verified
Validated CSV import | P3 | Rejects missing, negative, non-numeric and duplicate rows with row numbers

**What makes it different**
A normal stock dashboard shows one number. We compare three, which tells the manager *what kind* of problem it is: move stock, fix a record, or investigate a loss. Every alert explains itself in plain language and shows its score breakdown. We never call a stock-out confirmed until a person checks.

## Slide 3: Design & Tech Stack

**Tool | Role | Why chosen**
React + TypeScript | Dashboard UI | Typed API contract, reusable components
Vite | Build tool | Fast dev server, `/api` proxy
Tailwind CSS | Styling | Consistent design tokens
Recharts | Charts | Declarative React charts
FastAPI | Backend API | Validation via Pydantic, auto docs
Pandas | CSV processing | Robust parsing of messy files
SQLAlchemy + SQLite | Storage | Zero setup, easy move to PostgreSQL
Pytest | Testing | 145 automated backend tests

**Decision | Alternative rejected | Why**
Rule-based detection | ML / Isolation Forest | No labelled data; rules are explainable and testable
FastAPI only | Node.js + Python | One backend, one language for logic
SQLite | Cloud database | Runs offline, no paid services
Reject duplicate rows | Keep first copy | Guessing could hide the real discrepancy
Snapshots kept | Overwrite data | Real trend history, audit trail

**Diagram caption**
Running STOCKSENTRY prototype on synthetic data: KPI strip, verify-first queue ranked by priority score, discrepancy trend, and the product table where the dashed red segment shows units on record that nobody could find.

## Slide 4: Validation & Honesty

**Worked example**
Input (SYN-1001 Toned Milk 1L, synthetic): opening 164, received 26, returns 2, sold 98, transfers 0, adjustments 4; record 90; shelf 0; backroom 0; price ₹58.
Step 1: expected = 164 + 26 + 2 − 98 − 0 − 4 = 90. Record matches transactions.
Step 2: count = 0 + 0 = 0; 90 units on record not located.
Step 3: shelf and backroom empty, record positive → suspected phantom stock-out.
Step 4: score = 35 (shelf empty) + 15 (nothing in backroom) + 25 (gap 90/90) + 15 (14 units/day) + 10 (₹5,220 not located) = 100 → High.
Output: "Count every location; if nothing is found, set the record from 90 to 0 so replenishment triggers, then reorder."

**Success check: metric | target | measurement**
Scenario accuracy | 10/10 labelled cases | Detection Centre + pytest (achieved on synthetic data)
Automated tests | 100% passing | `pytest` (145/145 passing)
Time to first action | under 2 minutes from upload | Timed demo walkthrough (target, not yet measured with users)
Phantom recovery rate | to be measured | Share of resolved alerts marked "stock found" or "record corrected" in a pilot (future)

**Biggest risk and mitigation**
Risk: results are only as good as the counts and transactions uploaded; bad data produces wrong alerts. Mitigation: strict row validation with row-level errors, a count tolerance setting, "suspected" wording until verified, and a resolution outcome on every alert. Second risk: score weights are not calibrated on real stores; we present the score as a ranking aid only.

**Data used and source**
Synthetic dataset generated by our script: 44 invented products (IDs SYN-1001 to SYN-1044), four weekly snapshots, ten labelled test scenarios and one deliberately invalid file. No real store data.

**AI tools used and purpose**
Fill in with the tools you actually used. If you keep this generated code: Claude (Anthropic) was used to generate the initial codebase, sample data, tests and documentation; the team reviewed, ran and tested it.

**Code link**
N/A (add the GitHub URL once the repository exists).
