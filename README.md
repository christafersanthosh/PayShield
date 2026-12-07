# PayShield — Payment Incident Forensics Engine

**A full-stack fintech operations platform for payment monitoring, reconciliation, incident detection and investigation.**

PayShield is an educational payment-operations and incident-investigation MVP built to demonstrate backend engineering, event processing, financial reconciliation, auditability and full-stack development.

It models payment records, merchant/provider events, status divergence, settlement reconciliation, incident workflows, audit history and a basic double-entry ledger.

> **Important:** PayShield is a portfolio project. It does not move money, connect to real banking or UPI networks, initiate refunds, or integrate with live payment gateways. Do not use real customer or financial data.

---

## Project Overview

PayShield provides a centralized workspace for monitoring payment records and investigating inconsistencies between merchant and payment-provider statuses.

The platform supports event ingestion, automatic incident detection, settlement CSV reconciliation, investigation history and balanced financial journal entries.

## Application Screenshots

### 1. Operations Dashboard

The dashboard provides an overview of monitored payments, provider status, pending transactions and operational incidents.

![PayShield Dashboard](docs/screenshots/dashboard.png)

### 2. Payment Monitoring

View registered payments, merchant references, transaction amounts and payment statuses.

![Transactions](docs/screenshots/transactions.png)

### 3. Payment Incident Management

Automatically identify payment status divergence between merchant and provider events.

![Payment Incidents](docs/screenshots/incidents.png)

### 4. Incident Investigation and Resolution

Review incident evidence, acknowledge cases, document investigation notes and record resolution decisions.

![Resolved Incident](docs/screenshots/incident-resolved.png)

### 5. Settlement Reconciliation

Import provider settlement CSV files and compare settlement references, amounts and currencies against internal payment records.

![Reconciliation](docs/screenshots/reconciliation.png)

### 6. Financial Ledger

Review double-entry journal records, registered accounts, total debits and total credits.

![Financial Ledger](docs/screenshots/financial-ledger.png)

### 7. Event Timeline

Inspect the sequence of merchant and provider events associated with a payment.

![Event Timeline](docs/screenshots/event-timeline.png)

### 8. Audit Trail

Review recorded operator actions, incident acknowledgements, journal postings and manual resolutions.

![Audit Trail](docs/screenshots/audit-trail-resolved.png)

### 9. Authentication

The application provides authenticated access using JWT-based authentication and role-based authorization.

![Login](docs/screenshots/login%20%282%29.png)

---

## Backend and API Screenshots

### FastAPI Interactive API Documentation

Explore and test the backend REST API through Swagger UI.

![Swagger API](docs/screenshots/swagger-api.png)

### Payment API Response

Example response from the payment registration endpoint.

![Payment API Response](docs/screenshots/payment-api-response.png)

### Backend Project Structure

The backend is organized into application modules for authentication, database models, schemas, security, services and background processing.

![Backend Structure](docs/screenshots/backend-structure.png)

### Backend Server

FastAPI application running locally using Uvicorn.

![Backend Server](docs/screenshots/backend-server.png)

### Automated Test Results

The backend test suite completed with 25 passing tests and no failures in the verified test run.

![Backend Tests](docs/screenshots/backend-tests.png)

---

## Key Features

- **Authentication and authorization:** JWT authentication, first-admin bootstrap and role-based access for ADMIN, OPERATOR and AUDITOR.
- **Payment monitoring:** Payment registration, status tracking and event timelines.
- **Event processing:** Merchant/provider event ingestion, duplicate-event suppression and protection against older events overwriting newer status projections.
- **Incident detection:** Automatic detection of merchant/provider status divergence and incident investigation workflows.
- **Webhook security:** HMAC-SHA256 signed provider webhook verification.
- **Settlement reconciliation:** CSV imports with MATCHED, UNMATCHED, MISMATCH, INVALID and DUPLICATE classifications.
- **Exception management:** Automatic incident creation for reconciliation exceptions.
- **Duplicate-file detection:** SHA-256-based settlement file detection.
- **Audit trail:** Records important operator actions and reconciliation-created incidents.
- **Financial ledger:** Double-entry journal posting with debit/credit balance validation, account/currency checks and unique journal references.
- **Background processing:** Optional RabbitMQ queue and background worker.
- **Operations dashboard:** React interface with API-driven payment, incident and reconciliation data. No seeded or hardcoded payment/incident records.

---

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

---

## System Architecture

The application follows a modular full-stack architecture. The React frontend communicates with the FastAPI backend through REST APIs. The backend coordinates payment processing, event ingestion, incident management, reconciliation and ledger operations.

```mermaid
flowchart TB
    U[Admin / Operator / Auditor]

    subgraph Frontend["Frontend Layer"]
        UI[React + Vite Dashboard]
    end

    subgraph Backend["Backend Layer - FastAPI"]
        API[REST API Layer]
        AUTH[Authentication and RBAC]
        PAY[Payment Management]
        EVT[Event Processing]
        INC[Incident Management]
        REC[Settlement Reconciliation]
        LED[Financial Ledger]
        AUD[Audit Logging]
    end

    subgraph Processing["Background Processing"]
        MQ[RabbitMQ]
        WORKER[Background Worker]
    end

    subgraph Data["Data Layer"]
        ORM[SQLAlchemy ORM]
        DB[(SQLite / PostgreSQL)]
    end

    U --> UI
    UI <-->|HTTP / JSON| API
    API --> AUTH
    API --> PAY
    API --> EVT
    API --> INC
    API --> REC
    API --> LED

    PAY --> ORM
    EVT --> ORM
    INC --> ORM
    REC --> ORM
    LED --> ORM
    AUTH --> ORM
    AUD --> ORM

    EVT -. Optional queued events .-> MQ
    MQ --> WORKER
    WORKER --> ORM
    ORM --> DB
    INC --> AUD
    REC --> AUD
    LED --> AUD
```

### Payment Incident Workflow

```mermaid
flowchart TD
    A[Payment Registered] --> B[Merchant Event Received]
    B --> C[Provider Event Received]
    C --> D[Compare Payment Statuses]
    D --> E{Statuses Match?}
    E -->|Yes| F[Update Payment Projection]
    E -->|No| G[Create Payment Incident]
    G --> H[Operator Reviews Evidence]
    H --> I[Acknowledge and Investigate]
    I --> J[Record Investigation Notes]
    J --> K[Resolve Incident]
    K --> L[Write Audit Record]
```

### Settlement Reconciliation Workflow

```mermaid
flowchart TD
    A[Upload Settlement CSV] --> B[Validate CSV Rows]
    B --> C[Find Internal Payment]
    C --> D[Compare Reference, Amount and Currency]
    D --> E{Values Match?}
    E -->|Yes| F[MATCHED]
    E -->|No| G[Classify Exception]
    G --> H[Create Reconciliation Incident if Applicable]
    F --> I[Record Reconciliation Result]
    H --> I
```

---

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
├── docs/
│   └── screenshots/
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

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

---

## First Administrator Setup

The first administrator must be registered through:

`POST /api/v1/auth/register`

Provide the `X-Admin-Bootstrap-Token` header using the locally configured `ADMIN_BOOTSTRAP_TOKEN`.

After the first administrator is created, the bootstrap endpoint refuses further bootstrap registrations.

An authenticated ADMIN can create OPERATOR accounts using:

`POST /api/v1/admin/users`

Never publish bootstrap tokens, passwords, JWT signing keys, webhook secrets or real authentication tokens.

---

## Optional RabbitMQ Worker

The project supports optional asynchronous event processing through RabbitMQ.

Configure `RABBITMQ_URL` in `.env`, start RabbitMQ and run:

```cmd
python -m app.worker
```

The API endpoint `POST /api/v1/events/queue` publishes events to RabbitMQ.

The synchronous `POST /api/v1/events` endpoint is also available.

---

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

---

## Running Tests

PayShield includes automated backend tests covering authentication, payment processing, event handling, incident workflows, financial ledger operations and settlement reconciliation.

**Latest verified test results:**

| Metric | Result |
|---|---:|
| Total tests | 25 |
| Passed | 25 |
| Failed | 0 |

Run the test suite locally:

```cmd
python -m pytest -v
```

The tests use isolated temporary SQLite databases and do not require the local `payshield.db`.

---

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

---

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

---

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

---

## Author

**Christafer Santhosh**

GitHub: [christafersanthosh](https://github.com/christafersanthosh)

Repository: [PayShield — Payment Incident Forensics Engine](https://github.com/christafersanthosh/PayShield)

---

*Built as a fintech backend engineering and full-stack development portfolio project.*
