# Mentora Backend

FastAPI backend for Mentora — AI-Powered Student Relationship & Coaching CRM.

## Local Development

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

## Run Tests

```powershell
pytest
```
