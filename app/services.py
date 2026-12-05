from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .models import Payment, PaymentEvent, Incident, AuditLog
from .schemas import EventCreate

def normalise_time(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)

def create_payment(db: Session, merchant_reference: str, amount_minor: int, currency: str) -> Payment:
    payment = Payment(
        payment_id=f"pay_{uuid4().hex}",
        merchant_reference=merchant_reference,
        amount_minor=amount_minor,
        currency=currency.upper(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment

def ingest_event(
    db: Session,
    data: EventCreate,
    commit: bool = True
) -> tuple[PaymentEvent, bool, list[Incident]]:
    payment = db.scalar(select(Payment).where(Payment.payment_id == data.payment_id).with_for_update())
    if payment is None:
        raise ValueError("Payment not found")

    existing = db.scalar(select(PaymentEvent).where(
        PaymentEvent.source == data.source,
        PaymentEvent.provider == data.provider,
        PaymentEvent.provider_event_id == data.provider_event_id,
    ))
    if existing:
        return existing, True, []

    if data.amount_minor != payment.amount_minor or data.currency.upper() != payment.currency:
        raise ValueError("Event amount/currency does not match the registered payment")

    occurred = normalise_time(data.occurred_at)
    event = PaymentEvent(
        event_id=f"evt_{uuid4().hex}",
        payment_id=data.payment_id,
        source=data.source,
        provider=data.provider,
        provider_event_id=data.provider_event_id,
        event_type=data.event_type,
        status=data.status,
        amount_minor=data.amount_minor,
        currency=data.currency.upper(),
        provider_reference=data.provider_reference,
        occurred_at=occurred,
        payload=data.payload,
    )
    db.add(event)
    try:
        db.flush()
    except IntegrityError:
        # Concurrent delivery of the same provider event: the database unique constraint wins.
        db.rollback()
        existing = db.scalar(select(PaymentEvent).where(
            PaymentEvent.source == data.source,
            PaymentEvent.provider == data.provider,
            PaymentEvent.provider_event_id == data.provider_event_id,
        ))
        if existing:
            return existing, True, []
        raise

    # Only update the projection for events newer than the latest event from the same source.
    latest = db.scalar(
        select(PaymentEvent)
        .where(PaymentEvent.payment_id == data.payment_id, PaymentEvent.source == data.source)
        .order_by(PaymentEvent.occurred_at.desc(), PaymentEvent.id.desc())
        .limit(1)
    )
    if latest and latest.event_id == event.event_id:
        if data.source == "MERCHANT":
            payment.merchant_status = data.status
        else:
            payment.provider_status = data.status
            payment.provider = data.provider
            if data.provider_reference:
                payment.provider_reference = data.provider_reference

    db.flush()
    incidents = []
    if payment.merchant_status != "UNKNOWN" and payment.provider_status != "UNKNOWN":
        if payment.merchant_status != payment.provider_status:
            open_incident = db.scalar(select(Incident).where(
                Incident.payment_id == payment.payment_id,
                Incident.incident_type == "STATUS_DIVERGENCE",
                Incident.status.in_(["OPEN", "ACKNOWLEDGED", "INVESTIGATING", "PENDING_REVIEW"]),
            ))
            if not open_incident:
                incident = Incident(
                    incident_id=f"inc_{uuid4().hex}",
                    payment_id=payment.payment_id,
                    incident_type="STATUS_DIVERGENCE",
                    severity="HIGH",
                    summary=f"Merchant status {payment.merchant_status} differs from provider status {payment.provider_status}",
                    evidence={
                        "merchant_status": payment.merchant_status,
                        "provider_status": payment.provider_status,
                        "triggering_event_id": event.event_id,
                    },
                )
                db.add(incident)
                incidents.append(incident)
        else:
            # Automatically close only if the two current projections agree again.
            open_incidents = db.scalars(select(Incident).where(
                Incident.payment_id == payment.payment_id,
                Incident.incident_type == "STATUS_DIVERGENCE",
                Incident.status.in_(["OPEN", "ACKNOWLEDGED", "INVESTIGATING", "PENDING_REVIEW"]),
            )).all()
            for incident in open_incidents:
                incident.status = "PENDING_REVIEW"
                incident.resolution_note = "Source statuses converged after a newer event; operator review is still required."
                incident.resolved_at = None
                db.add(AuditLog(
                    entity_type="INCIDENT",
                    entity_id=incident.incident_id,
                    action="PENDING_REVIEW",
                    actor="system",
                    details={"reason": "Merchant and provider status converged"},
                ))
    if commit:
         db.commit()
         db.refresh(event)

         for incident in incidents:
             db.refresh(incident)

    return event, False, incidents

def resolve_incident(db: Session, incident: Incident, note: str, actor: str) -> Incident:
    if incident.status not in ("OPEN", "ACKNOWLEDGED", "INVESTIGATING", "PENDING_REVIEW"):
        raise ValueError("Incident is already closed")
    incident.status = "RESOLVED"
    incident.resolution_note = note
    incident.resolved_at = datetime.now(timezone.utc)
    db.add(AuditLog(
        entity_type="INCIDENT",
        entity_id=incident.incident_id,
        action="MANUAL_RESOLUTION",
        actor=actor,
        details={"resolution_note": note},
    ))
    db.commit()
    db.refresh(incident)
    return incident
