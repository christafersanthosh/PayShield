from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

Status = Literal["PENDING", "SUCCEEDED", "FAILED", "REFUNDED", "UNKNOWN"]

class PaymentCreate(BaseModel):
    merchant_reference: str = Field(min_length=1, max_length=100)
    amount_minor: int = Field(gt=0, description="Amount in minor currency units; INR uses paise")
    currency: str = Field(default="INR", min_length=3, max_length=3)

class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    payment_id: str
    merchant_reference: str
    amount_minor: int
    currency: str
    merchant_status: str
    provider_status: str
    provider: str
    provider_reference: str | None
    created_at: datetime
    updated_at: datetime

class EventCreate(BaseModel):
    payment_id: str
    source: Literal["MERCHANT", "PROVIDER"]
    provider: str = Field(min_length=1, max_length=60)
    provider_event_id: str = Field(min_length=1, max_length=120)
    event_type: str = Field(min_length=1, max_length=60)
    status: Status
    amount_minor: int = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    provider_reference: str | None = None
    occurred_at: datetime
    payload: dict = Field(default_factory=dict)

class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    event_id: str
    payment_id: str
    source: str
    provider: str
    provider_event_id: str
    event_type: str
    status: str
    amount_minor: int
    currency: str
    provider_reference: str | None
    occurred_at: datetime
    received_at: datetime

class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    incident_id: str
    payment_id: str | None
    incident_type: str
    severity: str
    status: str
    summary: str
    evidence: dict
    resolution_note: str | None
    created_at: datetime
    resolved_at: datetime | None
    assigned_to: str | None = None
    investigation_notes: list = Field(default_factory=list)

class ResolveIncident(BaseModel):
    resolution_note: str = Field(min_length=5, max_length=1000)
    actor: str = Field(default="demo-operator", min_length=2, max_length=100)
