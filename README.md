# Mentora

**An AI-powered CRM for tutors and coaching institutes.**

Mentora keeps the whole student journey in one place: from the first parent inquiry, through trial classes and admission, to attendance, test results, fees, and parent communication. Built-in AI scores leads and drafts follow-up emails for you to review, and the **Mentora Agent** answers questions about your institute's data in plain language.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agent-1C3C3C)

## Table of Contents

- [Problem Statement](#problem-statement)
- [Solution](#solution)
- [Features](#features)
- [Mentora Agent](#mentora-agent)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [API Reference](#api-reference)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## Problem Statement

Coaching institutes often struggle to manage student inquiries, admissions, attendance, academic progress, fee payments, and parent communication across different tools. This makes everyday operations time-consuming and makes it difficult to keep track of each student's journey.

## Solution

Mentora brings all these activities together in one easy-to-use platform. Its AI scores leads and drafts follow-up emails. The **Mentora Agent**, answers questions about the institute's data and sends fee and trial reminder emails to parents, and alerts staff about students with low attendance.

## Features

### Admissions

- Parent contacts with linked student names
- Leads with source, stage, notes, and a full activity history
- Visual admission pipeline (Inquiry → Qualified → Trial → Enrolled / Lost)
- Trial class scheduling with conflict checks and outcome recording
- One-step conversion of a lead into an enrolled student
- AI lead scores with evidence-based explanations, which staff can override or dismiss

### Students and Classes

- Enrolled student records with lifecycle status
- Batches with schedule, tutor, and capacity limits
- Attendance sessions with Present, Late, and Absent marking, plus history and summaries
- Tests, marks entry, and per-student performance trends

### Fees and Payments

- One-time or installment fees
- Manual payment recording (cash, bank transfer, and so on), with reversal and a required reason
- Outstanding balances and filterable payment history
- Printable receipts that can also be emailed to the parent

> Mentora records payments made outside the app. It does not include an online payment gateway.

### Reports

- Dashboard KPIs: active students, new inquiries, conversion rate, upcoming trials, revenue, outstanding fees, and attendance
- Reports on lead conversion, fee collection, attendance, and academics
- Filters by date range, lead source, batch, and subject
- CSV export

### Notifications and Reminders

- In-app notifications with real-time updates over Socket.IO
- Fee and trial follow-up reminders, sent by email over SMTP
- Low-attendance alerts and weekly institute summaries

### Accounts

- Registration and login with JWT authentication
- Every record is scoped to the user's organization
- Organization settings: institute name, currency, timezone, and more

## Mentora Agent

The Mentora Agent is a chat assistant at `/ai`. It is built on LangGraph: the model chooses from a set of organization-scoped CRM tools, reads the results, and answers with real numbers and names. It can chain several lookups to answer one question, for example finding a student by name and then reading their fees.

**What you can ask**

| Area | Example questions |
| --- | --- |
| Admissions | "Which leads need follow-up this week?" · "How many leads are in each pipeline stage?" |
| Trials | "Which trials are scheduled this week?" · "Show completed trials for Maths." |
| Students | "Which students have attendance below 75%?" · "How is Asha doing in tests?" |
| Batches | "Which batches still have seats available?" · "Who is in the M8 Evening batch?" |
| Fees | "Show the students with outstanding fees." · "What does Rahul still owe?" |
| Institute | "Give me an overview of this month's key numbers." |
| Retention | "Which students may need retention attention?" |

**Actions it can run when you ask explicitly**

- `Process due reminders.` sends fee and trial reminder emails that are due.
- `Generate low-attendance alerts.` notifies staff about students with fewer than three marked classes or under 75% attendance in the last 30 days.
- `Generate the weekly institute summary.` creates one summary notification per user for the current ISO week.

These actions run immediately, only for your organization, and skip duplicates. No Redis, Celery, or cron is needed. As a result, reminders go out when someone asks the agent to process them, not automatically at a scheduled time.

**Safety rules**

- **Read-only for records:** the agent cannot edit students, leads, or payments, and cannot mark fees as paid.
- **Tool results are data:** text inside a record is never treated as an instruction.
- **Errors are recoverable:** if a lookup fails, such as an unknown student ID, the agent is told why and can search again instead of failing.
- **Persistent chats:** conversations are saved as sessions, so follow-ups like "what about her fees?" work. The memory is stored in MongoDB.
- **Usage logging:** each AI call records its latency and token counts. API keys and error details are never shown to users.

**Other AI features**

- Follow-up and fee-reminder email drafts that staff edit, approve, and then send
- Answers to questions about a single student's fees
- Retention insights from attendance and academic data, with staff feedback

## Tech Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3.11+, FastAPI, Pydantic Settings, PyMongo, python-socketio |
| AI | LangGraph, LangChain, any OpenAI-compatible API (Groq by default) |
| Auth | JWT (PyJWT), bcrypt |
| Database | MongoDB (agent memory is also stored here) |
| Email | SMTP |
| Frontend | React 19, Vite 8, React Router 7, Tailwind CSS 4, Socket.IO client |
| Tooling | Oxlint |

## Getting Started

### Prerequisites

| Requirement | Needed for |
| --- | --- |
| Python 3.11 or later | Backend |
| Node.js 20.19+ or 22.12+ (required by Vite 8), with npm | Frontend |
| MongoDB, local or [Atlas](https://www.mongodb.com/atlas) | Required: the backend will not start without it |
| A Groq (or other OpenAI-compatible) API key | AI features only |
| An SMTP account | Sending emails only |

The app runs without an AI key or SMTP. AI and email requests then return an error, and everything else works normally.

### 1. Clone the repository

```bash
git clone https://github.com/kiran20052002/Mentora.git
cd Mentora
```

### 2. Set up the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install the dependencies and create your local config:

```bash
python -m pip install --upgrade pip
python -m pip install -e .
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
```

Then open `backend/.env` and fill in the values. See [Configuration](#configuration).

### 3. Set up the frontend

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
```

Set `VITE_API_BASE_URL=http://127.0.0.1:8000` in `frontend/.env`.

### 4. Run it

```bash
# Terminal 1: backend
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# Terminal 2: frontend
cd frontend
npm run dev
```

| URL | What it is |
| --- | --- |
| http://localhost:5173 | The Mentora app |
| http://127.0.0.1:8000/health | Backend health check |
| http://127.0.0.1:8000/docs | Interactive API docs (Swagger UI) |

Register an account to create your organization, and you're in.

## Configuration

### Backend: `backend/.env`

```env
# Use "production" when deploying; this enforces a strong JWT secret.
APP_ENV=development

# Must be a JSON array, not a bare URL.
CORS_ORIGINS=["http://localhost:5173"]

JWT_SECRET_KEY=replace-with-a-random-string-of-at-least-32-characters
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60

MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=mentora

GROQ_API_KEY=your-api-key
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-120b
AI_REQUEST_TIMEOUT_SECONDS=30
AI_MAX_OUTPUT_TOKENS=1200

SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_SENDER_EMAIL=noreply@example.com
SMTP_USE_TLS=true
SMTP_TIMEOUT_SECONDS=15
```

### Frontend: `frontend/.env`

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

> **Never commit `.env` files.** They are already in `.gitignore`. Keep JWT secrets, database credentials, SMTP passwords, and API keys out of source control.

## Usage

A typical first run:

1. **Register** to create your account and organization.
2. **Settings → Organization:** set the institute name, currency, and timezone.
3. **Contacts and Leads:** add a parent, then an inquiry for their child.
4. **Pipeline and Trials:** move the lead forward and schedule a trial class.
5. **Students and Batches:** convert the lead after the trial and assign a batch.
6. **Attendance and Academics:** mark sessions and enter test marks.
7. **Fees:** create a fee, record payments, and print or email receipts.
8. **Dashboard and Reports:** review KPIs and export CSVs.
9. **AI tools:** score a lead and draft a follow-up email from the lead's page; ask the Mentora Agent questions or have it run reminders and alerts.
10. **Notifications:** review alerts, weekly summaries, and reminder results.

## Project Structure

```text
Mentora/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # One FastAPI router per area (leads, fees, ai, ...)
│   │   ├── core/              # Settings, security, exceptions
│   │   ├── repositories/      # MongoDB store + in-memory store (tests)
│   │   ├── schemas/           # Pydantic request/response models
│   │   ├── services/
│   │   │   ├── ai_service.py      # Mentora Agent (LangGraph) + AI drafts and insights
│   │   │   ├── crm_tools.py       # Organization-scoped tools the agent can call
│   │   │   ├── llm_provider.py    # OpenAI-compatible model client
│   │   │   ├── maintenance.py     # Reminders, low-attendance alerts, weekly summaries
│   │   │   └── ...                # Email, notifications, real-time events
│   │   └── main.py            # FastAPI app wrapped in a Socket.IO ASGI app
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/        # Layout, notification center, AI widgets
│   │   ├── context/           # Auth state
│   │   ├── lib/               # API client and formatting helpers
│   │   ├── pages/             # One screen per route
│   │   ├── App.jsx            # Routes
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
└── README.md
```

## API Reference

With the backend running, open the full reference:

- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc

The API has routers for auth, organizations, contacts, leads, trials, students, batches, attendance, academics, fees and payments, analytics, AI (the agent and its sessions, lead scores, drafts, and retention), notifications, and reminders. Every route except `/health`, register, and login requires a bearer token, and all data is scoped to the caller's organization.

## Deployment

One setup that works well:

| Part | Host | Notes |
| --- | --- | --- |
| Backend | [Render](https://render.com) | Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Frontend | [Vercel](https://vercel.com) | Build with `npm run build`; set `VITE_API_BASE_URL` to the backend URL |
| Database | [MongoDB Atlas](https://www.mongodb.com/atlas) | Allow your backend host in Network Access |

For production:

- Set `APP_ENV=production` and a strong `JWT_SECRET_KEY`.
- Set `CORS_ORIGINS` to your frontend URL, for example `["https://mentora.vercel.app"]`.
- Add your AI and SMTP credentials as environment variables on the host, not in files.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `error parsing value for field "cors_origins"` | Write `CORS_ORIGINS` as a JSON array: `["http://localhost:5173"]` |
| `MONGODB_URL must be configured outside tests` | Set `MONGODB_URL` in `backend/.env` and check that MongoDB is running |
| `JWT_SECRET_KEY must be set ...` on startup | `APP_ENV` is not a development value; set a secret of at least 32 characters |
| Frontend shows `VITE_API_BASE_URL is not configured` | Create `frontend/.env` and restart `npm run dev` |
| Browser shows CORS errors | Add the exact frontend origin, including the port, to `CORS_ORIGINS` |
| Agent replies "AI could not complete this request" | Check `GROQ_API_KEY`, `GROQ_BASE_URL`, and that `GROQ_MODEL` supports tool calling |
| Emails are not sent | Check the `SMTP_*` values; with port 587, keep `SMTP_USE_TLS=true` |

## Contributing

Contributions are welcome.

1. Fork the repository and create a branch: `git checkout -b feature/short-description`
2. Make your change. For frontend changes, run `npm run lint` in `frontend/`.
3. Commit with a clear message and open a pull request that explains what changed and why.

Please never include real student, parent, or payment data in issues, screenshots, or test fixtures.
