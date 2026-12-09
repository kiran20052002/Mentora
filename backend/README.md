# Mentora Backend

FastAPI backend for Mentora — AI-Powered Student Relationship & Coaching CRM.

## Local Development

```powershell
cd backend
Copy-Item .env.example .env
# Set MONGODB_URL in .env to your MongoDB Atlas connection string.
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

## Run Tests

```powershell
pytest
```

The backend loads environment variables from `.env`. MongoDB is required outside
tests. `.env.example` documents the required environment keys with placeholders;
never put real credentials in that tracked file. A single shared PyMongo client
uses the driver's defaults; monitor connection usage in MongoDB Atlas before
changing pool settings.

## Phase 4: Academic Management

Authenticated academic routes are scoped to the current organization:

- `/batches` provides batch CRUD and roster assignment/removal.
- `/attendance/sessions` creates and lists batch sessions. Session records are
  added once per student; existing records can be corrected with `PATCH`.
- `/attendance/history` and `/attendance/summary` support batch, student, date,
  and status filters. Present and Late count as attended.
- `/tests` assigns tests to batches; `/tests/{test_id}/results` records and
  updates marks. Results include an automatically calculated percentage.
- `/students/{student_id}/performance` returns dated test results and the
  student's average percentage.

Batch capacity is enforced when assigning students and cannot be reduced below
the current roster size. Test marks cannot exceed the assigned maximum.

## Phase 5: Fees and Manual Payments

Fee and payment endpoints require authentication and are scoped to the current
organization. They track payments received outside Mentora only; no online
payment gateway is integrated.

- `POST /fees` creates a one-time fee or a fee with a due-dated installment
  schedule whose amounts must equal the fee total. `GET /fees`, `GET /fees/{id}`,
  and `GET /students/{id}/fees` list or view fees and calculated balances.
- `POST /fees/{id}/payments` records a confirmed external payment using Cash,
  UPI, Bank Transfer, or Other. Partial payments are supported. Each request
  requires a unique `idempotency_key`; the same key and payload safely returns
  the original payment, while reuse with a different payload is rejected.
- `GET /payments` supports `student_id`, `fee_id`, `from_date`, `to_date`,
  `method`, and `status` filters. Receipts are generated as printable,
  downloadable HTML at `GET /payments/{id}/receipt`.
- `POST /payments/{id}/reverse` appends a reversal record; confirmed payment
  records are never edited or deleted. Balances, installment progress, and
  dashboard totals are calculated from the payment/reversal ledger.
- `GET /fees/summary` returns collected revenue and outstanding fees for the
  current organization.

MongoDB replica-set deployments write payment records and their fee balance
aggregate in a transaction. The in-memory test store applies both updates under
one lock.

## Phase 7: Dashboard and Analytics

Authenticated analytics endpoints are scoped to the current organization.
Date-range endpoints use inclusive `from_date` and `to_date` boundaries.

- `GET /analytics/dashboard` returns active students, new leads, admission
  conversion, upcoming trials, current outstanding balances, net collected
  revenue, attendance, and recent activities.
- Admission conversion is cohort-based: numerator is leads created in the
  selected period that are currently in `Enrolled`; denominator is all leads
  created in that period. A zero denominator yields a zero rate.
- Active student count and outstanding fees are current snapshots because
  historical lifecycle and balance snapshots are not stored. Other period
  metrics (new inquiries, conversion cohort, scheduled trials, revenue,
  attendance, and activity) use the selected date range.
- `GET /analytics/reports/{lead_sources|fees|attendance|academics}` returns
  backend-computed metrics, visualization rows, and filtered table rows.
  Reports accept `from_date`, `to_date`, `batch_id`, `subject`, and
  `lead_source` filters where those dimensions apply.
- `GET /analytics/reports/{report_type}/csv` exports the same filtered rows as
  CSV. It uses the same organization-scoped report service and protects
  spreadsheet formula-like text values.

MongoDB analytics reads include organization/date predicates and supporting
compound indexes. Lead-source conversions and payment balances are grouped
with aggregation pipelines; report tables only fetch matching report records.
