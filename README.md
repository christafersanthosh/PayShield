# PayShield — Payment Incident Forensics Engine

PayShield is an educational payment-operations and incident-investigation MVP. It models payment records, merchant/provider event ingestion, status divergence, settlement reconciliation, incident workflows, audit history, and a basic double-entry ledger.

> **Scope:** This project does not move money, connect to a real bank/UPI rail, initiate refunds, or provide a live payment-gateway integration. Provider events are supplied through the API and signed-webhook demonstration endpoint. Do not use real customer or financial data.

## Implemented capabilities

- JWT authentication with a one-time, token-protected first-admin bootstrap.
- Role checks for ADMIN, OPERATOR, and AUDITOR workflows.
- Payment registration and event timeline.
- Duplicate provider-event suppression and protection against older events overwriting newer status projections.
- Merchant/provider status divergence detection and incident investigation actions.
- HMAC-SHA256 signed provider webhook verification.
- Settlement CSV import with MATCHED, UNMATCHED, MISMATCH, INVALID, and DUPLICATE row classifications.
- Automatic incident creation for reconciliation exceptions, including unmatched rows that have no payment record.
- SHA-256 duplicate-file detection for settlement uploads.
- Audit records for key operator actions and reconciliation-created incidents.
- Double-entry journal posting with balanced debit/credit validation, account/currency checks, and unique journal references.
- Optional RabbitMQ queue and background consumer.
- React/Vite operations interface. Dashboard data is fetched from the API; there are no seeded or hardcoded payment/incident records. Empty states remain empty until data is created.

## Technology

- Backend: Python, FastAPI, SQLAlchemy, Pydantic, Alembic
- Database: SQLite for local development/tests; PostgreSQL supported
- Frontend: React, Vite, Recharts, Lucide
- Optional async processing: RabbitMQ and Pika
- Tests: pytest and FastAPI TestClient

## Project structure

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

## Local setup — Windows CMD

Use Python 3.11 or 3.12 for the most predictable dependency compatibility.

### 1. Create and activate a virtual environment

From the `payshield-fullstack` directory:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

### 2. Install backend dependencies

```cmd
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Create local environment configuration

```cmd
copy .env.example .env
```

Edit `.env` and replace `JWT_SECRET_KEY` and `PROVIDER_WEBHOOK_SECRET` with long random values. Keep `.env` private and never commit it.

### 4. Apply database migrations

```cmd
alembic upgrade head
```

### 5. Start the backend

```cmd
python -m uvicorn app.main:app --reload
```

Backend: `http://127.0.0.1:8000`

Swagger API docs: `http://127.0.0.1:8000/docs`

### 6. Start the frontend in a second CMD window

```cmd
cd frontend
npm ci
npm run dev
```

Frontend: `http://localhost:5173`

If the frontend API is hosted elsewhere, set `VITE_API_BASE_URL` in `frontend/.env.local` using the supplied `frontend/.env.example` as a reference.

## First administrator account

The first account must be created using the `POST /api/v1/auth/register` endpoint and the `X-Admin-Bootstrap-Token` header. Set `ADMIN_BOOTSTRAP_TOKEN` in `.env` before creating the first admin. After the first admin exists, the endpoint refuses further bootstrap registrations. An authenticated ADMIN can create OPERATOR accounts using `POST /api/v1/admin/users`.

Do not publish bootstrap tokens, passwords, JWT signing keys, webhook secrets, or real tokens in screenshots or source control.

## Optional RabbitMQ worker

For local queue processing, start RabbitMQ separately and configure `RABBITMQ_URL` in `.env`. Then run:

```cmd
python -m app.worker
```

The API endpoint `POST /api/v1/events/queue` publishes events to RabbitMQ. The synchronous `POST /api/v1/events` endpoint remains available for local testing.

## Docker Compose

1. Copy `.env.example` to `.env` and set strong local secrets.
2. Start the services:

```cmd
docker compose up --build
```

The Compose configuration starts PostgreSQL, RabbitMQ, API, and worker containers. The API image currently uses the application startup schema bootstrap for local portfolio convenience; use and verify Alembic migrations for database upgrades and deployments.

## Run tests

From the project root, with the virtual environment activated:

```cmd
pytest -v
```

The tests use isolated temporary SQLite databases and do not require your local `payshield.db`.

## Settlement CSV format

Required columns:

```csv
provider_reference,amount_minor,currency,settlement_status
gateway-reference-001,10000,INR,SETTLED
```

`amount_minor` is in the currency's minor unit (for INR, paise). Reconciliation exceptions create incidents for operator review. The import endpoint does not initiate settlement, refund, or payment actions.

## Important limitations before production

This is a portfolio MVP, not production payment infrastructure. Before any real deployment, add and verify:

- Provider-specific integrations and webhook contracts.
- PostgreSQL integration tests, concurrency tests, and reliable transaction/locking behavior.
- A transactional outbox, retry policy, dead-letter queue, and worker observability.
- Stronger account provisioning, invitation flow, password reset, email verification, MFA, rate limiting, and secure session/token handling.
- File size limits, content validation, and operational controls for uploaded settlement files.
- Structured logging, metrics, monitoring, backups, retention policies, and incident-response procedures.
- Threat modelling, dependency scanning, security review, and deployment secrets management.

The project is intended for demonstration and learning. Do not use it to process real payments or store regulated financial data.
