# PayShield — Payment Incident Forensics Engine

**A full-stack fintech operations platform for payment monitoring, reconciliation, incident detection and investigation.**

PayShield is an educational payment-operations and incident-investigation MVP built to demonstrate backend engineering, event processing, financial reconciliation, auditability and full-stack development.

It models payment records, merchant/provider events, status divergence, settlement reconciliation, incident workflows, audit history and a basic double-entry ledger.

> **Important:** PayShield is a portfolio project. It does not move money, connect to real banking or UPI networks, initiate refunds, or integrate with live payment gateways. Do not use real customer or financial data.

## Key Features

- **Authentication and authorization:** JWT authentication, one-time first-admin bootstrap and role-based access for ADMIN, OPERATOR and AUDITOR.
- **Payment monitoring:** Payment registration, status tracking and event timelines.
- **Event processing:** Merchant/provider event ingestion, duplicate-event suppression and protection against older events overwriting newer status projections.
- **Incident detection:** Automatic detection of merchant/provider status divergence and incident investigation workflows.
- **Webhook security:** HMAC-SHA256 signed provider webhook verification.
- **Settlement reconciliation:** CSV imports with MATCHED, UNMATCHED, MISMATCH, INVALID and DUPLICATE classifications.
- **Exception management:** Automatic incident creation for reconciliation exceptions.
- **Duplicate-file detection:** SHA-256 based settlement file detection.
- **Audit trail:** Records important operator actions and reconciliation-created incidents.
- **Financial ledger:** Double-entry journal posting with debit/credit balance validation, account/currency checks and unique journal references.
- **Background processing:** Optional RabbitMQ queue and background worker.
- **Operations dashboard:** React interface with API-driven payment, incident and reconciliation data. No seeded or hardcoded payment/incident records.

## Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | SQLite, PostgreSQL |
| Migrations | Alembic |
| Frontend | React, Vite |
| Charts and UI | Recharts, Lucide |
| Message broker | RabbitMQ, Pika |
| Authentication | JWT |
| Webhook security | HMAC-SHA256 |
| Testing | pytest, FastAPI TestClient |
| Deployment environment | Docker, Docker Compose |

## Architecture

```text
              React + Vite Frontend
                       |
                       | HTTP / REST API
                       |
                 FastAPI Backend
                       |
          +------------+-------------+
          |            |             |
       Payments     Incidents    Reconciliation
          |            |             |
          +------------+-------------+
                       |
                 SQLAlchemy ORM
                       |
             PostgreSQL / SQLite
                       |
                  RabbitMQ
                       |
                Background Worker
```

## Project Structure

```text
payshield-fullstack/
├── app/
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── services.py
│   ├── security.py
│   └── worker.py
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── migrations/
│   └── versions/
├── tests/
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Local Installation and Setup

### Prerequisites

- Python 3.11 or 3.12
- Node.js and npm
- Git
- Docker Desktop (for Docker-based setup)

### 1. Clone the repository

```bash
git clone https://github.com/christafersanthosh/PayShield.git
cd PayShield
```

### 2. Create a Python virtual environment

**Windows CMD:**

```cmd
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install backend dependencies

```cmd
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

```cmd
copy .env.example .env
```

Edit `.env` and configure strong local values for:

- `JWT_SECRET_KEY`
- `PROVIDER_WEBHOOK_SECRET`
- `ADMIN_BOOTSTRAP_TOKEN`

Never commit `.env` or publish authentication tokens and secrets.

### 5. Apply database migrations

```cmd
alembic upgrade head
```

### 6. Start the backend

```cmd
python -m uvicorn app.main:app --reload
```

Backend:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

### 7. Start the frontend

Open a second terminal:

```cmd
cd frontend
npm ci
npm run dev
```

Frontend:

`http://localhost:5173`

If the backend uses another address, configure `VITE_API_BASE_URL` using `frontend/.env.example` as a reference.

## First Administrator Setup

The first administrator must be registered through:

`POST /api/v1/auth/register`

Provide the `X-Admin-Bootstrap-Token` header using the locally configured `ADMIN_BOOTSTRAP_TOKEN`.

After the first administrator is created, the bootstrap endpoint refuses further bootstrap registrations.

An authenticated ADMIN can create OPERATOR accounts using:

`POST /api/v1/admin/users`

Never publish bootstrap tokens, passwords, JWT signing keys, webhook secrets or real authentication tokens.

## Optional RabbitMQ Worker

The project supports optional asynchronous event processing through RabbitMQ.

Configure `RABBITMQ_URL` in `.env`, start RabbitMQ and run:

```cmd
python -m app.worker
```

The API endpoint `POST /api/v1/events/queue` publishes events to RabbitMQ.

The synchronous `POST /api/v1/events` endpoint is also available.

## Docker Compose

Configure `.env` using `.env.example`, then run:

```bash
docker compose up --build
```

The Compose configuration starts:

- PostgreSQL
- RabbitMQ
- FastAPI backend
- Background worker

The API image currently uses application startup schema bootstrap for local portfolio convenience. Alembic migrations are included and should be used and verified for database upgrades and deployments.

## Running Tests
PayShield includes automated backend tests covering authentication, payment processing, event handling, incident workflows, financial ledger operations and settlement reconciliation.

Latest verified test results from the earlier test run:
- Total tests: 25
- Passed: 25
- Failed: 0
Run the test suite locally:
pytest -v

The tests use isolated temporary SQLite databases and do not require the local `payshield.db`.

## Settlement CSV Format

The reconciliation import expects these columns:

```csv
provider_reference,amount_minor,currency,settlement_status
gateway-reference-001,10000,INR,SETTLED
```

`amount_minor` represents the currency's minor unit. For INR, the value is in paise.

For example:

- `10000` = ₹100
- `50000` = ₹500

Reconciliation results classify settlement rows as MATCHED, UNMATCHED, MISMATCH, INVALID or DUPLICATE.

Exceptions can generate incidents for operator investigation. The import process does not initiate payment or settlement actions.

## Production Considerations

PayShield is an educational MVP, not production payment infrastructure.

Before any real deployment, additional engineering and security work would be required:

- Provider-specific integrations and webhook contracts.
- PostgreSQL integration and concurrency testing.
- Transactional outbox, retry policies and dead-letter queues.
- Stronger account provisioning, password reset, MFA and rate limiting.
- File upload validation and operational controls.
- Structured logging, metrics, monitoring and backups.
- Threat modelling, dependency scanning and security reviews.
- Deployment secrets management and incident-response procedures.

## Learning Outcomes

This project demonstrates practical experience with:

- REST API development using FastAPI.
- Authentication and role-based authorization.
- Relational database design and migrations.
- Event-driven backend architecture.
- Idempotency and event ordering.
- Financial reconciliation and exception handling.
- Double-entry accounting fundamentals.
- Audit logging and incident workflows.
- React frontend integration with backend APIs.
- Docker-based application deployment.
- Automated backend testing.

## Author

**Christafer Santhosh**

GitHub: https://github.com/christafersanthosh

---

*Built as a fintech backend engineering and full-stack development portfolio project.*
