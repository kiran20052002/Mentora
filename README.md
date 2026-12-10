# Mentora

Mentora is an AI-powered student relationship and coaching CRM for managing parent contacts, student leads, admissions, trials, students, batches, attendance, academics, fees, reports, reminders, and notifications.

## Table of Contents

- [About the Project](#about-the-project)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [API Documentation](#api-documentation)
- [Contributing](#contributing)

## About the Project

### Problem Statement

Coaching institutes often struggle to manage student inquiries, admissions, attendance, academic progress, fee payments, and parent communication across different tools. This makes everyday operations time-consuming and makes it difficult to keep track of each student's journey.

### Solution

Mentora brings all these activities together in one easy-to-use platform. Tutors and coaching institutes can manage student inquiries, track admissions, schedule trial classes, monitor attendance and academic progress, record fee payments, and stay connected with parents. It also provides smart reminders and AI-powered assistance to help tutors prioritize prospective students, draft follow-up emails, identify students who may need attention, and get answers to everyday management questions.

## Features

### Contacts and Admissions

- Manage parent contacts and linked student names
- Track student leads, sources, stages, and activity history
- Review a visual admission pipeline
- Schedule trial classes and record their outcomes
- Convert eligible leads into enrolled students
- Apply lead scores and manually override or dismiss them

### Student Operations

- Maintain enrolled student records
- Create and edit batches with schedules and capacity
- Assign or remove students from batches
- Create attendance sessions and mark Present, Late, or Absent
- Review attendance history and summaries
- Create tests, enter student marks, and view academic performance

### Fees and Payments

- Create one-time or installment-based fees
- Record external payments and payment methods
- View outstanding balances and payment history
- Filter payments by student, fee, date, method, and status
- Reverse a payment with a reason
- Download printable payment receipts
- Email receipts to the student's parent contact
- No online payment gateway is integrated

### Analytics and Reports

- View organization dashboard metrics
- Apply date ranges to admissions, attendance, trials, and revenue
- Filter reports by lead source, batch, and subject
- Explore lead conversion, fee collection, attendance, and academic reports
- Export filtered report data as CSV

### AI-Assisted Features

- Use the **Mentora Agent** for organization-scoped CRM questions
- Search authorized data for leads, trials, students, attendance, fees, and performance
- Maintain persistent chat sessions
- Review lead scores and evidence-based score explanations
- Generate lead follow-up email drafts
- Generate fee-reminder email drafts
- Answer questions about an individual student's fees
- Generate and review retention insights
- Approve, edit, or send supported AI email drafts

### Notifications and Reminders

- Receive in-app notifications
- Open notification links to related records
- Mark notifications or unread notifications as read
- Create fee and trial follow-up reminders
- Send reminder emails through configured SMTP
- Generate low-attendance alerts and weekly summaries on demand through Mentora Agent capabilities
- Receive real-time updates through Socket.IO

### Accounts and Organization

- Register and log in
- Authenticate protected API routes with JWT
- Scope CRM records to the user's organization
- View or update organization settings
- Configure institute name, currency, timezone, and related settings

## Tech Stack

### Backend

- Python 3.11+
- FastAPI
- Pydantic and Pydantic Settings
- MongoDB
- JWT and bcrypt
- Groq-compatible OpenAI API integration
- LangGraph and LangChain tools
- On-demand maintenance through the Mentora Agent
- SMTP email delivery
- Python Socket.IO

### Frontend

- React 19
- Vite 8
- React Router
- Socket.IO Client
- CSS
- Oxlint

## Getting Started

### Prerequisites

- Python 3.11 or later
- Node.js 20.19 or later
- npm
- MongoDB
- A public HTTPS backend URL
- An SMTP provider
- A Groq/OpenAI-compatible API key for AI features

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/your-username/mentora.git
   cd mentora
   ```

2. **Set up the backend**

   ```bash
   cd backend
   python -m venv .venv
   ```

   Activate the virtual environment:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   For macOS or Linux:

   ```bash
   source .venv/bin/activate
   ```

   Install the backend package:

   ```bash
   python -m pip install --upgrade pip
   python -m pip install -e .
   ```

   Create the local environment file:

   ```bash
   cp .env.example .env
   ```

   The `.env.example` file is only a template. This command creates `.env`, where your actual
   credentials and local configuration should be stored. On Windows PowerShell, you can use
   `Copy-Item .env.example .env` instead.

3. **Set up the frontend**

   Open a second terminal:

   ```bash
   cd frontend
   npm install
   cp .env.example .env
   ```

   `.env.example` is the template; `.env` is the local configuration file used by Vite.

4. **Start Mentora**

   Backend:

   ```bash
   cd backend
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

   Frontend:

   ```bash
   cd frontend
   npm run dev
   ```

   Then open:

   - Frontend: `http://localhost:5173`
   - Health check: `http://127.0.0.1:8000/health`
   - Swagger UI: `http://127.0.0.1:8000/docs`

## Environment Variables

The backend template is [`backend/.env.example`](./backend/.env.example). Configure MongoDB, SMTP, JWT, CORS, AI, and maintenance values before starting the application.

```env
CORS_ORIGINS=http://localhost:5173

JWT_SECRET_KEY=replace-with-a-long-random-secret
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

The frontend template is [`frontend/.env.example`](./frontend/.env.example):

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Do not commit `.env` files or secrets. Keep SMTP passwords, JWT secrets, MongoDB credentials, and AI API keys outside source control.

### On-Demand Maintenance Through the Agent

The Mentora Agent can process due reminders and generate low-attendance or weekly-summary notifications on explicit user request. These organization-scoped actions run synchronously and require no Redis, Celery, cron service, or background worker.

Available maintenance requests include:

- `Process due reminders`
- `Generate low-attendance alerts`
- `Generate the weekly institute summary`

Due-reminder processing checks MongoDB for reminders that are due and sends their fee or trial follow-up emails through the configured SMTP provider. It also updates reminder status and creates delivery notifications.

Low-attendance processing creates notifications for students with fewer than three marked classes or less than 75 percent attendance over the previous 30 days.

Weekly-summary processing creates one in-app summary notification per active organization user for the current ISO week. Notifications can be viewed under **Notifications** and link to the **Reports** page.

Maintenance actions are organization-scoped and deduplicated. They execute only when initiated by an authenticated Mentora Agent user.

### Deployment

Deploy the FastAPI backend on Render, the React frontend on Vercel, and MongoDB on MongoDB Atlas. Configure SMTP and Groq/OpenAI credentials through environment variables. On-demand maintenance runs when an authenticated user requests it from the Mentora Agent.

Because maintenance is user-triggered, due reminders are not sent automatically at an exact scheduled time. They are processed whenever the user explicitly asks the agent to process due reminders.

## Usage

1. Register an account and create an organization.
2. Configure organization details and currency in Organization Settings.
3. Add parent contacts and create prospective student leads.
4. Move leads through the admission pipeline and schedule trials.
5. Enroll students and assign them to batches.
6. Create attendance sessions and record test results.
7. Create fees, record payments, and download or email receipts.
8. Review dashboard metrics and export filtered reports.
9. Use the Mentora Agent to query organization CRM data, process due reminders, generate low-attendance alerts, or generate weekly institute summaries.
10. Generate follow-up or fee-reminder email drafts with AI, review and edit them, approve them, and send them through SMTP.
11. Open **Notifications** to review generated low-attendance alerts, weekly summaries, and sent-reminder updates.

## Project Structure

```text
Mentora/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # FastAPI API route modules
│   │   ├── core/             # Settings, security, and exceptions
│   │   ├── repositories/     # MongoDB and in-memory data access
│   │   ├── schemas/          # Pydantic request and response models
│   │   ├── services/         # AI, email, jobs, and notifications
│   │   └── main.py           # FastAPI and Socket.IO application
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/       # Reusable interface components
│   │   ├── context/          # Authentication state
│   │   ├── lib/              # API request helpers
│   │   ├── pages/            # Application screens
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
└── README.md
```

## API Documentation

When the backend is running:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Health check: `http://127.0.0.1:8000/health`

The API includes authentication, organizations, contacts, leads, trials, students, batches, attendance, tests, fees, payments, analytics, AI, notifications, and reminders.

## Contributing

Contributions are welcome.

1. Fork the project.
2. Create a feature branch:

   ```bash
   git checkout -b feature/AmazingFeature
   ```

3. Commit the changes:

   ```bash
   git commit -m "Add AmazingFeature"
   ```

4. Push the branch:

   ```bash
   git push origin feature/AmazingFeature
   ```

5. Open a pull request.
