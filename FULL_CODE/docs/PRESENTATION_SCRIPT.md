# Presentation script (two speakers, about 5 minutes + demo)

**M1** = Member 1 (backend, detection engine). **M2** = Member 2 (frontend, dashboard).

---

### Slide 1: Team and problem (M2, ~60 s)

> Picture a supermarket manager on a Monday morning. The system says there are 90 litres of toned milk in stock. A customer asks for milk. The shelf is empty, the backroom is empty. Because the system still says 90, no replenishment order is raised, and the shelf stays empty for days.
>
> That is a phantom stock-out: stock that exists only on paper. It costs sales and customer trust, and the manager cannot see it on a normal stock report, because the report says everything is fine.
>
> We traced it to three causes: records and physical stock are not reconciled regularly; shelf and backroom are not visible separately; and sales, returns and transfers are posted late or wrongly.

### Slide 2: Our approach (M1, ~75 s)

> STOCKSENTRY compares three numbers for every product: what the system records, what the transactions say should be there, and what staff actually counted on the shelf and in the backroom.
>
> The comparison tells us *what kind* of problem it is. Shelf empty but stock in the backroom: that is a replenishment task, not a loss. Count matches the transactions but not the record: the stock is fine, the record is wrong. Nothing found anywhere while the record says 90: that is a suspected phantom stock-out.
>
> Every product then gets a priority score out of 100 from five visible factors, so the manager knows what to count first. And every alert has a workflow: investigate, then resolve with what the count actually showed. Until then we call it *suspected*, never confirmed.

### Slide 3: Design and tech stack (M2, ~60 s)

> This screenshot is our running prototype, not a mock-up. React and TypeScript on the front, FastAPI and Pandas behind it, SQLite for storage, so it runs on any laptop with no paid services.
>
> We chose explainable rules over machine learning on purpose: we have no labelled store data, and a manager has to trust why an alert fired. The stock bar you see in the table shows shelf, backroom and the units nobody could find, in one glance.

### Slide 4: Validation and honesty (M1, ~60 s)

> Worked example: toned milk. Opening 164, received 26, returns 2, sold 98, adjustments 4. Expected 90, record 90, counted zero. Finding: suspected phantom stock-out. Score 100: 35 for the empty shelf, 15 for nothing in the backroom, 25 for the size of the gap, 15 for selling 14 a day, 10 for ₹5,220 not located.
>
> What we have tested: 145 automated backend tests and ten labelled synthetic scenarios, all producing the designed finding. What we have *not* done: run it in a real store. All data is synthetic. The score is a ranking aid, not a measured probability. Our biggest risk is data quality, which is why we reject bad rows loudly instead of guessing.

### Live demo (M2 drives, M1 narrates, ~90 s)

1. Landing page: "The system says 90. The shelf says 0." Click through the live example tabs, then **Open the live dashboard**.
2. Overview: point at the KPI strip and the Verify first queue.
3. Click **Toned Milk 1L**: show the recommended action, the stock bar, the reasons and the score breakdown.
4. **Start investigation**, then **Resolve → Stock found in store**. The High-priority KPI drops from 4 unresolved to 3.
5. Click the **High** bar in Priority distribution: lands on the filtered alert list.
6. Inventory → **Import new count** → upload `invalid_inventory.csv`: show the row-by-row errors.
7. Detection Centre → **Labelled test scenarios**: 10 of 10 as designed.
8. Reports → **Export** the discrepancy CSV.

Reset before presenting: **Settings → Restore demo data**.
