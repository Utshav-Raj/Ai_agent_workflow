# AI Workflow Automation Agent

## Problem Statement
Hackathon teams and operations users lose time moving between dashboards, spreadsheets, email threads, and scheduling tools. The goal of this project is to turn natural language requests such as “Analyze this CSV and provide top trends”, “Schedule a meeting tomorrow”, or “Summarize and send today’s reports” into traceable, real-world workflow execution.

## Solution
This project is a full-stack AI workflow automation platform built for the DeepFrog AI Solutions track. A user signs in with email/password plus OTP-based MFA, submits a natural language command from the React dashboard, and the backend publishes that request to RabbitMQ with a unique task identifier and idempotency key. A separate worker service consumes the queue, uses Claude `claude-sonnet-4-20250514` through the Anthropic API for intent recognition and dynamic tool selection, executes the selected tool chain, logs every step into `action_logs`, and writes the final result back to PostgreSQL for the frontend to poll and display.

### Integrated tools
- `analyze_csv`: reads a shared CSV path, computes dataset size, numeric summaries, categorical trends, and top correlations.
- `schedule_task`: parses a natural-language datetime and stores an internal scheduled item with full traceability.
- `summarize_and_send`: creates a concise summary and sends it over SMTP while persisting an encrypted delivery record.

### Security highlights
- Email/password login with OTP MFA delivered through email.
- JWT access token plus long-lived refresh token rotation.
- Basic RBAC with `general_user` and `admin`.
- PII encrypted at rest using Fernet-backed encryption plus deterministic hashing for email lookup.
- Frontend-facing APIs return masked email values rather than raw PII.
- Optional Google OAuth login path via Google ID token verification.

### Scalability and architecture
- `backend` and `worker` are separate services.
- RabbitMQ provides atomic task consumption and safe queue ACK semantics.
- Run two workers in parallel with `docker compose up --build --scale worker=2`.
- Task idempotency is enforced with unique idempotency keys and DB-backed task claims.
- All services run on a single Docker network and discover each other by service name.

### Observability
- Loki + Promtail + Grafana centralize container logs.
- Prometheus scrapes backend and queue metrics.
- Tempo receives OpenTelemetry traces from the backend and workers.
- Each task stores a trace ID and per-step action log so async job lifecycles remain auditable.

## Tech Stack
- Backend: FastAPI, SQLAlchemy, PostgreSQL
- Worker: Python, RabbitMQ, Anthropic API, Pandas
- Frontend: React, Vite, Tailwind CSS
- Auth/Security: JWT, bcrypt, Fernet, SMTP OTP, optional Google OAuth
- Observability: Loki, Promtail, Prometheus, Tempo, Grafana
- Containerisation: Docker, Docker Compose

## Project Structure
```text
project/
├── backend/                  # FastAPI API service + shared domain code
│   ├── app/
│   │   ├── api/              # Route handlers/controllers
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── services/         # Business logic
│   │   ├── core/             # Config, security, DB singleton, queue, logging
│   │   └── main.py
│   └── Dockerfile
├── worker/                   # Separate queue consumer service
│   ├── worker.py
│   └── Dockerfile
├── frontend/                 # React + Tailwind web client
│   ├── src/
│   └── Dockerfile
├── observability/            # Loki, Promtail, Prometheus, Tempo, Grafana configs
├── docker-compose.yml
└── README.md
```

## How the Workflow Runs
1. The user authenticates with email/password and verifies an OTP sent to email.
2. The dashboard uploads CSV files to a shared storage volume when needed and submits a natural-language command.
3. The backend stores an encrypted task record, creates an initial action log, and publishes the task ID to RabbitMQ.
4. One of the worker instances claims the task atomically, starts a trace, and sends the command plus tool definitions to Claude.
5. Claude selects one or more tools. The worker executes them, logging `intent_recognition`, `tool_selected`, `tool_executed`, `completed`, or `failed` steps to PostgreSQL.
6. The frontend polls the task detail endpoint and renders the full step-by-step action trace.

## REST API Overview
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/verify-otp`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/google`
- `GET /api/v1/auth/me`
- `POST /api/v1/files/upload-csv`
- `POST /api/v1/tasks`
- `GET /api/v1/tasks`
- `GET /api/v1/tasks/{task_id}`
- `GET /api/v1/admin/overview`
- `GET /api/v1/admin/users`
- `GET /api/v1/admin/tasks`

## How to Run
1. Clone the repo.
2. Copy `.env.example` to `.env`.
3. Fill in at least these values in `.env`: `ANTHROPIC_API_KEY`, `JWT_SECRET`, `ENCRYPTION_KEY`. SMTP defaults already point to Mailpit for local development.
4. Start the full stack with parallel workers:
   ```bash
   docker compose up --build --scale worker=2
   ```
5. Open the main services:
   - Frontend: [http://localhost:3003](http://localhost:3003)
   - API docs: [http://localhost:8001/docs](http://localhost:8001/docs)
   - Grafana: [http://localhost:3001](http://localhost:3001) (`admin` / `admin`)
   - RabbitMQ UI: [http://localhost:15673](http://localhost:15673) (`guest` / `guest`)
   - Mailpit UI: [http://localhost:8025](http://localhost:8025)
6. Sign in with the bootstrapped admin account from `.env` or register a new general user.

## Demo Notes
- To test CSV analysis, upload a `.csv` file from the dashboard and use the generated shared path in your prompt.
- To test email-based OTP and report delivery, inspect Mailpit.
- To test admin RBAC, use the bootstrapped admin credentials.
- To test observability, open the embedded Grafana page or search by `trace_id` from a task detail screen.

## Environment Variables
- `ANTHROPIC_API_KEY`: Anthropic API key for Claude tool-use.
- `JWT_SECRET`: secret used to sign access and refresh tokens.
- `ENCRYPTION_KEY`: secret used to derive the Fernet encryption key for PII-at-rest.
- `GOOGLE_CLIENT_ID`: enables the Google login button in the frontend and backend verification flow.
- `SMTP_*`: local Mailpit defaults work out of the box, but real SMTP credentials can be substituted.

## Verification Checklist Against Hackathon Requirements
- Mandatory:
  - Natural language intent recognition via Claude `claude-sonnet-4-20250514`
  - Dynamic tool selection
  - Multi-step action logging and full traceability
  - Three tools implemented
  - Login, MFA OTP, JWT auth, RBAC, encrypted PII, single `docker-compose.yml`, MVC structure, singleton DB manager, REST API, README
- Advantage:
  - Refresh tokens
  - Queue-backed event-driven architecture
  - Parallel workers
  - Atomic task claim flow
  - Observability stack with logs plus tracing
- Amazing:
  - Google OAuth endpoint and frontend integration
  - The codebase is structured so it can be deployed to Minikube next; Kubernetes manifests can be added in a follow-up if required

## Notes for Judges
- If `ANTHROPIC_API_KEY` is not supplied, the worker falls back to a deterministic mock planner for local development. The production path uses Claude whenever the key is present.
- PII is stored encrypted in PostgreSQL. The UI only receives masked email fields for account and admin views.
- The backend and worker share an uploads volume so CSV analysis works across containers without leaking data through the frontend URL.
