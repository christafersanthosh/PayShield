
import csv
import io
import os
import json
import hashlib
import hmac

from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from uuid import uuid4
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Query,
    Request,
    Header,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import APP_NAME
from .database import Base, engine, get_db
from .models import (
    Payment,
    PaymentEvent,
    Incident,
    ReconciliationRun,
    AuditLog,
    User,
    LedgerAccount,
    JournalEntry,
    JournalLine,
    ReconciliationFile,
    WebhookReceipt,
)
from .schemas import (
    PaymentCreate,
    PaymentOut,
    EventCreate,
    EventOut,
    IncidentOut,
    ResolveIncident,
)
from .services import (
    create_payment,
    ingest_event,
    resolve_incident,
)
from .auth_schemas import (
    RegisterUser,
    UserOut,
    TokenOut,
    JournalEntryIn,
    IncidentActionIn,
)
from .security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_roles,
    verify_webhook_signature,
)


# --------------------------------------------------
# Application startup
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Convenience for this portfolio MVP.
    # Replace with Alembic migrations for production.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Authentication
# --------------------------------------------------

@app.post("/api/v1/auth/register", response_model=UserOut)
def register_first_admin(
    payload: RegisterUser,
    x_admin_bootstrap_token: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    """
    One-time, token-protected bootstrap for the first ADMIN account.
    Public self-registration is intentionally disabled after bootstrap.
    """
    bootstrap_secret = os.getenv("ADMIN_BOOTSTRAP_TOKEN")

    if not bootstrap_secret:
        raise HTTPException(
            status_code=503,
            detail="Admin bootstrap is not configured"
        )

    if not x_admin_bootstrap_token or not hmac.compare_digest(
        x_admin_bootstrap_token,
        bootstrap_secret
    ):
        raise HTTPException(
            status_code=403,
            detail="A valid admin bootstrap token is required"
        )

    if db.scalar(select(User.id).limit(1)) is not None:
        raise HTTPException(
            status_code=403,
            detail="Initial admin account has already been created"
        )

    email = payload.email.strip().lower()

    user = User(
        user_id=f"usr_{uuid4().hex}",
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="ADMIN",
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


@app.post("/api/v1/admin/users", response_model=UserOut)
def create_operator_user(
    payload: RegisterUser,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("ADMIN"))
):
    """Only an authenticated ADMIN can create an OPERATOR account."""
    email = payload.email.strip().lower()

    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    user = User(
        user_id=f"usr_{uuid4().hex}",
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="OPERATOR",
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


@app.post("/api/v1/auth/login", response_model=TokenOut)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(
            User.email == form.username.lower(),
            User.is_active == True
        )
    )

    if not user or not verify_password(
        form.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    return {
        "access_token": create_access_token(
            user.user_id,
            user.role
        ),
        "role": user.role,
    }


@app.get("/api/v1/auth/me", response_model=UserOut)
def who_am_i(
    user: User = Depends(get_current_user)
):
    return user


# --------------------------------------------------
# Incident management
# --------------------------------------------------

@app.post("/api/v1/incidents/{incident_id}/acknowledge")
def acknowledge_incident(
    incident_id: str,
    payload: IncidentActionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    incident = db.scalar(
        select(Incident).where(
            Incident.incident_id == incident_id
        )
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    if incident.status not in (
        "OPEN",
        "ACKNOWLEDGED",
        "INVESTIGATING"
    ):
        raise HTTPException(
            status_code=409,
            detail="Incident is already closed"
        )

    incident.status = "ACKNOWLEDGED"
    incident.assigned_to = payload.assignee or user.email

    notes = list(incident.investigation_notes or [])
    notes.append({
        "actor": user.email,
        "action": "ACKNOWLEDGED",
        "note": payload.note,
    })

    incident.investigation_notes = notes

    db.add(
        AuditLog(
            entity_type="INCIDENT",
            entity_id=incident_id,
            action="ACKNOWLEDGED",
            actor=user.email,
            details={"note": payload.note},
        )
    )

    db.commit()
    db.refresh(incident)

    return {
        "incident_id": incident.incident_id,
        "status": incident.status,
        "assigned_to": incident.assigned_to,
        "investigation_notes": incident.investigation_notes,
    }


@app.post("/api/v1/incidents/{incident_id}/investigate")
def investigate_incident(
    incident_id: str,
    payload: IncidentActionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    incident = db.scalar(
        select(Incident).where(
            Incident.incident_id == incident_id
        )
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    if incident.status not in (
        "OPEN",
        "ACKNOWLEDGED",
        "INVESTIGATING"
    ):
        raise HTTPException(
            status_code=409,
            detail="Incident is already closed"
        )

    incident.status = "INVESTIGATING"

    if payload.assignee:
        incident.assigned_to = payload.assignee

    notes = list(incident.investigation_notes or [])
    notes.append({
        "actor": user.email,
        "action": "INVESTIGATING",
        "note": payload.note,
    })

    incident.investigation_notes = notes

    db.add(
        AuditLog(
            entity_type="INCIDENT",
            entity_id=incident_id,
            action="INVESTIGATION_NOTE",
            actor=user.email,
            details={"note": payload.note},
        )
    )

    db.commit()
    db.refresh(incident)

    return {
        "incident_id": incident.incident_id,
        "status": incident.status,
        "assigned_to": incident.assigned_to,
        "investigation_notes": incident.investigation_notes,
    }


# --------------------------------------------------
# Ledger accounts
# --------------------------------------------------

@app.post("/api/v1/ledger/accounts")
def create_ledger_account(
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN"))
):
    code = str(payload.get("account_code", "")).strip()
    name = str(payload.get("account_name", "")).strip()
    currency = str(payload.get("currency", "INR")).upper()

    if not code or not name or len(currency) != 3:
        raise HTTPException(
            status_code=422,
            detail=(
                "account_code, account_name and "
                "a 3-letter currency are required"
            )
        )

    if db.scalar(
        select(LedgerAccount).where(
            LedgerAccount.account_code == code
        )
    ):
        raise HTTPException(
            status_code=409,
            detail="Account code already exists"
        )

    account = LedgerAccount(
        account_code=code,
        account_name=name,
        currency=currency,
    )

    db.add(account)
    db.commit()
    db.refresh(account)

    return {
        "account_code": account.account_code,
        "account_name": account.account_name,
        "currency": account.currency,
    }


@app.get("/api/v1/ledger/accounts")
def list_ledger_accounts(
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    return db.scalars(
        select(LedgerAccount).order_by(
            LedgerAccount.account_code
        )
    ).all()


# --------------------------------------------------
# Double-entry ledger
# --------------------------------------------------

@app.post("/api/v1/ledger/entries")
def post_journal_entry(
    payload: JournalEntryIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    currency = payload.currency.upper()

    existing_entry = db.scalar(
        select(JournalEntry).where(
            JournalEntry.reference == payload.reference
        )
    )

    if existing_entry:
        raise HTTPException(
            status_code=409,
            detail="A journal entry with this reference already exists"
        )

    debit = sum(
        line.amount_minor
        for line in payload.lines
        if line.side.upper() == "DEBIT"
    )

    credit = sum(
        line.amount_minor
        for line in payload.lines
        if line.side.upper() == "CREDIT"
    )

    if any(
        line.side.upper() not in ("DEBIT", "CREDIT")
        for line in payload.lines
    ):
        raise HTTPException(
            status_code=422,
            detail="Line side must be DEBIT or CREDIT"
        )

    if debit != credit:
        raise HTTPException(
            status_code=422,
            detail=(
                "Journal entry is not balanced: "
                "total debits must equal total credits"
            )
        )

    codes = {
        line.account_code
        for line in payload.lines
    }

    accounts = db.scalars(
        select(LedgerAccount).where(
            LedgerAccount.account_code.in_(codes)
        )
    ).all()

    if (
        len(accounts) != len(codes)
        or any(account.currency != currency for account in accounts)
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "All accounts must exist and use "
                "the journal currency"
            )
        )

    entry_id = f"je_{uuid4().hex}"

    entry = JournalEntry(
        entry_id=entry_id,
        reference=payload.reference,
        description=payload.description,
        currency=currency,
        created_by=user.email,
    )

    db.add(entry)

    for line in payload.lines:
        db.add(
            JournalLine(
                entry_id=entry_id,
                account_code=line.account_code,
                side=line.side.upper(),
                amount_minor=line.amount_minor,
                currency=currency,
            )
        )

    db.add(
        AuditLog(
            entity_type="JOURNAL_ENTRY",
            entity_id=entry_id,
            action="POSTED",
            actor=user.email,
            details={
                "debit_minor": debit,
                "credit_minor": credit,
            },
        )
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A journal entry with this reference already exists",
        )

    return {
        "entry_id": entry_id,
        "status": "POSTED",
        "debit_minor": debit,
        "credit_minor": credit,
        "currency": currency,
    }


@app.get("/api/v1/ledger/entries")
def list_journal_entries(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    entries = db.scalars(
        select(JournalEntry)
        .order_by(JournalEntry.created_at.desc())
        .limit(limit)
    ).all()

    output = []

    for entry in entries:
        lines = db.scalars(
            select(JournalLine).where(
                JournalLine.entry_id == entry.entry_id
            )
        ).all()

        output.append({
            "entry_id": entry.entry_id,
            "reference": entry.reference,
            "description": entry.description,
            "currency": entry.currency,
            "status": entry.status,
            "created_by": entry.created_by,
            "created_at": entry.created_at,
            "lines": [
                {
                    "account_code": line.account_code,
                    "side": line.side,
                    "amount_minor": line.amount_minor,
                }
                for line in lines
            ],
        })

    return output


# --------------------------------------------------
# Signed provider webhook
# --------------------------------------------------


@app.post("/api/v1/webhooks/provider")
async def signed_provider_webhook(
    request: Request,
    x_payshield_signature: str | None = Header(default=None),
    x_payshield_timestamp: str | None = Header(default=None),
    x_payshield_request_id: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    secret = os.getenv("PROVIDER_WEBHOOK_SECRET")

    if not secret:
        raise HTTPException(
            status_code=503,
            detail="Provider webhook secret is not configured"
        )

    raw = await request.body()

    if not x_payshield_request_id or len(x_payshield_request_id) > 120:
        raise HTTPException(
            status_code=400,
            detail="A valid webhook request ID is required"
        )

    if not verify_webhook_signature(
        raw,
        x_payshield_signature,
        secret,
        x_payshield_timestamp,
        x_payshield_request_id
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature or timestamp"
        )

    try:
        payload = EventCreate.model_validate_json(raw)
    except Exception:
        raise HTTPException(
            status_code=422,
            detail="Invalid webhook payload"
        )

    if payload.source != "PROVIDER":
        raise HTTPException(
            status_code=422,
            detail="This endpoint accepts provider events only"
        )

    try:
        existing_receipt = db.scalar(
            select(WebhookReceipt).where(
                WebhookReceipt.request_id == x_payshield_request_id
            )
        )

        if existing_receipt:
            raise HTTPException(
                status_code=409,
                detail="Webhook request has already been processed"
            )

        event, duplicate, incidents = ingest_event(
            db,
            payload,
            commit=False
        )

        db.add(
            WebhookReceipt(
                request_id=x_payshield_request_id
            )
        )

        db.commit()
        db.refresh(event)

        for incident in incidents:
            db.refresh(incident)

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Duplicate webhook request or event"
        )

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        db.rollback()
        raise

    return {
        "event_id": event.event_id,
        "duplicate": duplicate,
        "created_incidents": [
            incident.incident_id for incident in incidents
        ],
        "message": (
            "Duplicate event ignored"
            if duplicate
            else "Event accepted"
        ),
    }

@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "payshield"
    }


# --------------------------------------------------
# Payments
# --------------------------------------------------

@app.get("/api/v1/payments", response_model=list[PaymentOut])
def list_payments(
    limit: int = 100,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    limit = max(1, min(limit, 500))

    return db.scalars(
        select(Payment)
        .order_by(Payment.created_at.desc())
        .limit(limit)
    ).all()


@app.post("/api/v1/payments", response_model=PaymentOut)
def register_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    return create_payment(
        db,
        payload.merchant_reference,
        payload.amount_minor,
        payload.currency
    )


@app.get("/api/v1/payments/{payment_id}", response_model=PaymentOut)
def get_payment(
    payment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    payment = db.scalar(
        select(Payment).where(
            Payment.payment_id == payment_id
        )
    )

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return payment


# --------------------------------------------------
# General event ingestion
# --------------------------------------------------

@app.post("/api/v1/events")
def receive_event(
    payload: EventCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    try:
        event, duplicate, incidents = ingest_event(db, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    return {
        "event_id": event.event_id,
        "duplicate": duplicate,
        "created_incidents": [
            incident.incident_id for incident in incidents
        ],
        "message": (
            "Duplicate event ignored"
            if duplicate
            else "Event accepted"
        ),
    }


@app.get(
    "/api/v1/payments/{payment_id}/events",
    response_model=list[EventOut]
)
def payment_timeline(
    payment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    payment = db.scalar(
        select(Payment).where(
            Payment.payment_id == payment_id
        )
    )

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return db.scalars(
        select(PaymentEvent)
        .where(PaymentEvent.payment_id == payment_id)
        .order_by(
            PaymentEvent.occurred_at,
            PaymentEvent.id
        )
    ).all()


# --------------------------------------------------
# Incident queries and resolution
# --------------------------------------------------

@app.get("/api/v1/incidents", response_model=list[IncidentOut])
def list_incidents(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    query = (
        select(Incident)
        .order_by(Incident.created_at.desc())
        .limit(limit)
    )

    if status:
        query = query.where(
            Incident.status == status.upper()
        )

    return db.scalars(query).all()


@app.get(
    "/api/v1/incidents/{incident_id}",
    response_model=IncidentOut
)
def get_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    incident = db.scalar(
        select(Incident).where(
            Incident.incident_id == incident_id
        )
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident


@app.post(
    "/api/v1/incidents/{incident_id}/resolve",
    response_model=IncidentOut
)
def resolve(
    incident_id: str,
    payload: ResolveIncident,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    incident = db.scalar(
        select(Incident).where(
            Incident.incident_id == incident_id
        )
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    try:
        return resolve_incident(
            db,
            incident,
            payload.resolution_note,
            user.email
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        )


# --------------------------------------------------
# Settlement reconciliation
# --------------------------------------------------

@app.post("/api/v1/reconciliation/import")
async def import_settlement(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    if (
        not file.filename
        or not file.filename.lower().endswith(".csv")
    ):
        raise HTTPException(
            status_code=400,
            detail="Upload a CSV file"
        )

    raw = await file.read()

    digest = hashlib.sha256(raw).hexdigest()

    prior_file = db.scalar(
        select(ReconciliationFile).where(
            ReconciliationFile.sha256 == digest
        )
    )

    if prior_file:
        raise HTTPException(
            status_code=409,
            detail=(
                "This exact settlement file was already imported "
                f"as {prior_file.filename}"
            )
        )

    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))

        required = {
            "provider_reference",
            "amount_minor",
            "currency",
            "settlement_status",
        }

        if (
            not reader.fieldnames
            or not required.issubset(set(reader.fieldnames))
        ):
            raise ValueError(
                f"CSV must contain columns: {', '.join(sorted(required))}"
            )

        rows = list(reader)

    except (
        UnicodeDecodeError,
        csv.Error,
        ValueError
    ) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid CSV: {exc}"
        )

    results = []
    matched = 0
    seen_references = set()

    for row_number, row in enumerate(rows, start=2):
        reference = (
            row.get("provider_reference") or ""
        ).strip()

        try:
            amount = int(row.get("amount_minor") or "")
            currency = (
                row.get("currency") or ""
            ).strip().upper()

        except ValueError:
            results.append({
                "row": row_number,
                "result": "INVALID",
                "provider_reference": reference,
                "currency": (row.get("currency") or "").strip().upper(),
                "settlement_status": (row.get("settlement_status") or "").strip().upper(),
                "reason": "amount_minor must be an integer",
            })
            continue

        if reference and reference in seen_references:
            results.append({
                "row": row_number,
                "result": "DUPLICATE",
                "provider_reference": reference,
                "amount_minor": amount,
                "currency": currency,
                "settlement_status": (row.get("settlement_status") or "").strip().upper(),
                "reason": (
                    "Provider reference repeats within "
                    "this settlement file"
                ),
            })
            continue

        if reference:
            seen_references.add(reference)

        payment = (
            db.scalar(
                select(Payment).where(
                    Payment.provider_reference == reference
                )
            )
            if reference
            else None
        )

        if (
            payment
            and payment.amount_minor == amount
            and payment.currency == currency
        ):
            matched += 1

            results.append({
                "row": row_number,
                "payment_id": payment.payment_id,
                "provider_reference": reference,
                "amount_minor": amount,
                "currency": currency,
                "settlement_status": (row.get("settlement_status") or "").strip().upper(),
                "result": "MATCHED",
            })

        elif not payment:
            results.append({
                "row": row_number,
                "result": "UNMATCHED",
                "provider_reference": reference,
                "amount_minor": amount,
                "currency": currency,
                "settlement_status": (row.get("settlement_status") or "").strip().upper(),
                "reason": (
                    "No payment with this provider reference"
                ),
            })

        else:
            results.append({
                "row": row_number,
                "payment_id": payment.payment_id,
                "provider_reference": reference,
                "amount_minor": amount,
                "currency": currency,
                "settlement_status": (row.get("settlement_status") or "").strip().upper(),
                "result": "MISMATCH",
                "reason": "Amount or currency differs",
            })

    run_id = f"rec_{uuid4().hex}"
    run = ReconciliationRun(
        run_id=run_id,
        filename=file.filename[:200],
        total_rows=len(rows),
        matched_rows=matched,
        exception_rows=len(rows) - matched,
        results=results,
    )

    db.add(run)

    for item in results:
        if item["result"] == "MATCHED":
            continue

        result_type = item["result"]
        reason = item.get("reason", "Settlement row requires review")
        incident = Incident(
            incident_id=f"inc_{uuid4().hex}",
            payment_id=item.get("payment_id"),
            incident_type="RECONCILIATION_EXCEPTION",
            severity="HIGH" if result_type == "MISMATCH" else "MEDIUM",
            status="OPEN",
            summary=f"Settlement row {item['row']} is {result_type}: {reason}"[:300],
            evidence={
                "reconciliation_run_id": run_id,
                "row": item["row"],
                "result": result_type,
                "provider_reference": item.get("provider_reference"),
                "amount_minor": item.get("amount_minor"),
                "currency": item.get("currency"),
                "settlement_status": item.get("settlement_status"),
                "reason": reason,
            },
        )
        db.add(incident)
        db.add(
            AuditLog(
                entity_type="INCIDENT",
                entity_id=incident.incident_id,
                action="CREATED_FROM_RECONCILIATION",
                actor=user.email,
                details={
                    "reconciliation_run_id": run_id,
                    "row": item["row"],
                    "result": result_type,
                },
            )
        )

    db.add(
        ReconciliationFile(
            sha256=digest,
            filename=file.filename[:200]
        )
    )

    db.commit()
    db.refresh(run)

    return {
        "run_id": run.run_id,
        "total_rows": run.total_rows,
        "matched_rows": run.matched_rows,
        "exception_rows": run.exception_rows,
    }


@app.get("/api/v1/reconciliation/runs/{run_id}")
def get_reconciliation_run(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    run = db.scalar(
        select(ReconciliationRun).where(
            ReconciliationRun.run_id == run_id
        )
    )

    if not run:
        raise HTTPException(
            status_code=404,
            detail="Reconciliation run not found"
        )

    return {
        "run_id": run.run_id,
        "filename": run.filename,
        "total_rows": run.total_rows,
        "matched_rows": run.matched_rows,
        "exception_rows": run.exception_rows,
        "results": run.results,
        "created_at": run.created_at,
    }


# --------------------------------------------------
# Optional RabbitMQ event queue
# --------------------------------------------------

@app.post("/api/v1/events/queue", status_code=202)
def queue_event(
    payload: EventCreate,
    user: User = Depends(require_roles("ADMIN", "OPERATOR"))
):
    """Optional RabbitMQ ingestion path."""

    try:
        import pika

        url = os.getenv("RABBITMQ_URL", "")

        if not url:
            raise HTTPException(
                status_code=503,
                detail="RabbitMQ is not configured"
            )

        params = pika.URLParameters(url)
        connection = pika.BlockingConnection(params)

        try:
            channel = connection.channel()

            channel.queue_declare(
                queue="payshield.payment_events",
                durable=True
            )

            channel.basic_publish(
                exchange="",
                routing_key="payshield.payment_events",
                body=payload.model_dump_json().encode(),
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json"
                ),
            )

        finally:
            connection.close()

        return {
            "status": "QUEUED",
            "queue": "payshield.payment_events",
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to enqueue event"
        )


# --------------------------------------------------
# Analytics
# --------------------------------------------------

@app.get("/api/v1/analytics")
def analytics(
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    payments = db.scalars(select(Payment)).all()
    incidents = db.scalars(select(Incident)).all()

    return {
        "total_payments": len(payments),

        "open_incidents": sum(
            1
            for item in incidents
            if item.status in (
                "OPEN",
                "ACKNOWLEDGED",
                "INVESTIGATING",
                "PENDING_REVIEW",
            )
        ),

        "resolved_incidents": sum(
            1
            for item in incidents
            if item.status in (
                "RESOLVED",
                "AUTO_RESOLVED",
            )
        ),

        "provider_successes": sum(
            1
            for item in payments
            if item.provider_status == "SUCCEEDED"
        ),

        "provider_pending": sum(
            1
            for item in payments
            if item.provider_status in (
                "PENDING",
                "UNKNOWN",
            )
        ),

        "provider_failures": sum(
            1
            for item in payments
            if item.provider_status == "FAILED"
        ),

        "note": (
            "Counts are calculated from the current application database."
        ),
    }


# --------------------------------------------------
# Provider list
# --------------------------------------------------

@app.get("/api/v1/providers")
def list_providers(
    user: User = Depends(
        require_roles("ADMIN", "OPERATOR", "AUDITOR")
    )
):
    # No provider integrations are configured in this MVP.
    return []


# --------------------------------------------------
# Audit logs
# --------------------------------------------------

@app.get("/api/v1/audit-logs")
def list_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_roles("ADMIN", "AUDITOR")
    )
):
    limit = max(1, min(limit, 500))

    rows = db.scalars(
        select(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    ).all()

    return [
        {
            "id": row.id,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "action": row.action,
            "actor": row.actor,
            "details": row.details,
            "created_at": row.created_at,
        }
        for row in rows
    ]
