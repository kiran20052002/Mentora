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
