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

## Phase 8: AI Features

The AI provider uses Groq's OpenAI-compatible API with the `openai/gpt-oss-120b`
model. Configure the following backend-only keys in `backend/.env`:

- `GROQ_API_KEY` is required. Never expose it to the frontend or commit it.
- `GROQ_BASE_URL` defaults to `https://api.groq.com/openai/v1`.
- `GROQ_MODEL` defaults to `openai/gpt-oss-120b`.
- `AI_REQUEST_TIMEOUT_SECONDS` defaults to 30.
- `AI_MAX_OUTPUT_TOKENS` defaults to 1200.

The key is server-only. AI usage records retain feature/model, latency, token
counts, success, and sanitized error codes; prompts, outputs, and credentials
are not logged. MongoDB usage windows reserve requests atomically per
organization and month.

Approved email sending uses the new backend SMTP `EmailService` because this
repository did not contain an existing email adapter. Delivery requires
`SMTP_HOST` and `SMTP_SENDER_EMAIL`; optional settings are `SMTP_PORT`,
`SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`, and `SMTP_TIMEOUT_SECONDS`.
Email drafts cannot be sent until edited/reviewed and explicitly approved, and
the send action is a separate confirmation. SMTP credentials remain backend
only.

Authenticated AI endpoints are organization-scoped:

- `POST /ai/leads/{lead_id}/score` calculates and stores a transparent rule
  score and its input factors. `GET /ai/leads/{lead_id}/score` reads the latest
  score; `POST /ai/leads/{lead_id}/score/explanation` asks the LLM to explain
  the heuristic. The `/override` and `/dismiss` endpoints record tutor action
  and reason without erasing the original rule score.
- `POST /ai/leads/{lead_id}/follow-up/drafts` creates a personalized email
  draft using limited lead/trial interaction history. `GET /ai/drafts` lists
  organization-scoped drafts with optional lead, student, and status filters;
  `PATCH /ai/drafts/{id}` edits one; `GET /ai/drafts/{id}` reads its delivery
  status; `/approve` records approval; `/send` sends only an approved draft.
- `POST /ai/students/{student_id}/fees/answer` answers from that student's
  scoped fee records. `POST /ai/students/{student_id}/fees/{fee_id}/reminder-draft`
  creates an editable reminder. AI tools cannot write to fees or payments.
- `POST /ai/retention/insights/generate` analyzes actual attendance and
  assessment records; `GET /ai/retention/insights` reads saved insights and
  `POST /ai/retention/insights/{id}/feedback` records tutor feedback. These
  are explicitly labeled heuristic indicators, not validated predictions.
- `POST /ai/copilot` runs a LangGraph agent with only validated, read-only CRM
  tools for lead/student/trial searches, student fees, attendance, performance,
  lead scores, retention indicators, and organization fee summaries. 
- `POST /ai/agent` is the centralized agent entry point. It classifies the CRM
  intention, plans authorized tools, orchestrates them through LangGraph,
  and returns the answer together with the tools, steps, filters, and evidence.
  `POST /ai/chat` is an alias for the same agent workflow.
- Each tool enforces organization scope and bounded result limits; arbitrary
  MongoDB queries and write tools are not exposed. Results include supporting
  records and filters.

Copilot does not support write operations. Payment records are never changed by
AI. Draft approval and sending are separate authenticated human actions.

The initial lead score starts at 25 and adds stage points (Inquiry 0, Qualified
12, Trial 20, Enrolled 25, Lost -25), 10 for referral source, 5 for a preferred
batch, 10 when contact details are available, and 3 per interaction in the
last 30 days up to 15. An attended trial with an interested/follow-up/enrolled
outcome adds 15; a not-interested trial subtracts 15. The final score is clamped
to 0–100. Stored factors include all applied weights; the LLM only explains
those factors and does not calculate the score.

## Phase 6: Reminders, Email, and Notifications

Email is sent through the backend SMTP adapter. Fee reminders and trial
follow-ups use persistent MongoDB records and Celery queues; a periodic recovery
task re-enqueues pending reminders and expired worker claims. Configure
`REDIS_HOST`, `REDIS_PORT`, `REDIS_USERNAME`, and `REDIS_PASSWORD` from the
managed Redis Cloud database settings. `REDIS_PASSWORD` is the database
password (not the Redis Cloud account-management API key); `REDIS_TLS` must
remain `true`. The backend constructs a TLS Redis connection URL for
Celery. `CELERY_RESULT_BACKEND` is optional and defaults to the same managed
Redis database. Never put these backend credentials in frontend settings.

Run a Celery worker for each named queue and a separate beat scheduler:

```powershell
celery -A app.services.jobs:celery_app worker -Q fee_reminders --loglevel=INFO
celery -A app.services.jobs:celery_app worker -Q trial_followups --loglevel=INFO
celery -A app.services.jobs:celery_app worker -Q maintenance --loglevel=INFO
celery -A app.services.jobs:celery_app beat --loglevel=INFO
```

Authenticated `/notifications` endpoints provide in-app notification listing,
unread counts, and mark-as-read operations. `POST /reminders/fees` schedules an
organization-scoped fee reminder. Authenticated Socket.IO clients receive
notification and dashboard events in user- and organization-specific rooms.
The low-attendance and weekly institute summary jobs run on Celery Beat.
