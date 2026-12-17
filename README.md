# FieldPulse

A mobile-friendly field-sales and operations intelligence application for outlet teams.

## Run locally (Python 3.10+)

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

The app initializes `fieldpulse.db` and imports the four CSVs from `data/` on first launch.

## Main features

- Dashboard with outlet, billing, visit and BDM overview.
- Monthly billing trend from supplied billing data.
- Outlet search and outlet-level billing/visit history.
- Visit capture with BDM, outlet, purpose, duration, checklist, notes, follow-up, collection and order value.
- Browser GPS capture with a distance comparison when registered coordinates exist.
- Five-item maximum checklist enforced in the browser.

## Data assumptions and limitations

- The supplied CSV files are treated as the initial source of truth and are copied into `data/`.
- Missing coordinates, phone numbers, status, visit durations, remarks and purpose values are not fabricated.
- "No billing record" is not automatically interpreted as a confirmed dormant outlet.
- The outlet attention list is sorted by lowest recorded cumulative billing; it is a review queue, not a definitive churn score.
- The supplied files do not include invoice-level outstanding balances, payment ledgers or order transactions. New collection and order values are captured as visit-reported entries only; they do not reconcile against accounts receivable.
- Historical visits are imported once from `visit-log.csv` using the source Visit ID as a unique legacy identifier. Mixed date formats are parsed individually; rows with unparseable dates are skipped.
- Historical GPS is not available in the source log, so imported visits are explicitly marked as not GPS verified.
- GPS is a proximity signal, not proof that a business conversation occurred. GPS requires browser permission and HTTPS in deployed environments.
- The checklist is a practical generic checklist; outlet-type-specific approved checklists require business confirmation.
- Authentication, role-based authorization, offline sync, route optimization, audit trails, exports and production-grade security are not implemented.

## Next steps

1. Confirm business rules and outlet-type checklists with stakeholders.
2. Add secure BDM authentication and territory-based access control.
3. Import historical visits into normalized tables and validate mixed date formats.
4. Add server-side GPS distance validation and visit audit records.
5. Add offline visit capture and synchronization.
6. Replace SQLite with PostgreSQL for persistent multi-user hosting.
7. Add outstanding balance and order integrations when source systems are available.
