# Likely judge questions and answers

**1. Isn't this just a stock report with colours?**
No. A stock report shows one number (the system record). We compare three: record, transaction-derived expected stock, and the physical shelf and backroom counts. That comparison is what separates a replenishment gap from a record error from genuinely missing stock. A normal report cannot tell those apart.

**2. Why not use machine learning?**
We have no labelled data on real phantom stock-outs, so we could neither train nor honestly validate a model. Rules are explainable (each alert lists its reasons), testable with known inputs, and good enough to rank what to count first. Anomaly detection such as Isolation Forest could be added later as a *second opinion* once there is history, but it would not replace the rules.

**3. How do you know the score is right?**
We don't claim it is a probability. It is a transparent ranking: five capped factors, each shown with its points. We tested that it behaves sensibly (a phantom outranks a replenishment of the same product; a fast seller outranks a slow one; scores stay within 0–100). Calibrating the weights needs real store outcomes.

**4. Where does the physical count come from?**
From a cycle count or shelf audit, entered in the CSV. STOCKSENTRY does not count stock itself. In a real deployment the count could come from handheld scanners or shelf-scan apps; the import format stays the same.

**5. What if the shelf is empty because it's just been sold out?**
Then the record should also be near zero and the finding is *genuine stock-out* (reorder), not phantom. If the backroom has stock, it is *replenish from backroom*. Only "record positive, nothing found anywhere" is flagged as a suspected phantom.

**6. What happens with bad data?**
Rows with missing values, text in number columns, fractions, negative counts or duplicate product IDs are rejected and listed by row number. We never guess a value, because a guessed number would produce a wrong alert.

**7. How does an alert become "confirmed"?**
Only through the workflow: someone investigates and resolves it with the outcome of the physical check (stock found, record corrected, loss confirmed with a note, or no discrepancy on recount).

**8. Does it scale?**
For one store, yes: a few thousand rows import in well under a second on SQLite. For a chain we would move to PostgreSQL and add store IDs; the engine code would not change.

**9. What did you actually test?**
145 automated backend tests, 80 of them security tests (all passing) and ten labelled synthetic scenarios (10/10 produce the designed finding). We also ran the app in a browser at desktop, tablet and phone widths. We have not tested with real stores or users.

**10. What is the value-at-risk figure?**
Units on record but not located × unit price. It is labelled an estimate: some of those units may be found on recount.

**11. Why SQLite and not a cloud database?**
Zero setup for judges and for us; one file. The SQLAlchemy layer means switching to PostgreSQL is a configuration change.

**12. What would you build next?**
Store IDs for multi-store use, sign-in with roles, scheduled cycle-count suggestions for high-velocity items, and calibration of score weights against resolved-alert outcomes.

**13. Which AI tools did you use?**
Answer truthfully with the tools you actually used (see the slide). Be ready to explain every part of the code yourselves.
