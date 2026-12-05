
import hashlib
import hmac
import json
import time


# -----------------------------------------
# Helper functions
# -----------------------------------------

def create_payment(client):
    response = client.post(
        "/api/v1/payments",
        json={
            "merchant_reference": "ORDER-1001",
            "amount_minor": 500000,
            "currency": "INR"
        }
    )

    assert response.status_code == 200, response.text
    return response.json()["payment_id"]


def event(payment_id, source, event_id, status, timestamp):
    return {
        "payment_id": payment_id,
        "source": source,
        "provider": "mock_provider_a",
        "provider_event_id": event_id,
        "event_type": f"PAYMENT_{status}",
        "status": status,
        "amount_minor": 500000,
        "currency": "INR",
        "provider_reference": "gw-ref-1001",
        "occurred_at": timestamp,
        "payload": {"demo": True}
    }


# -----------------------------------------
# Payment and event tests
# -----------------------------------------

def test_provider_and_merchant_mismatch_creates_incident(
    authenticated_client
):
    client = authenticated_client

    payment_id = create_payment(client)

    provider = client.post(
        "/api/v1/events",
        json=event(
            payment_id, "PROVIDER", "evt-1",
            "SUCCEEDED", "2026-01-01T10:00:00Z"
        )
    )

    merchant = client.post(
        "/api/v1/events",
        json=event(
            payment_id, "MERCHANT", "evt-2",
            "PENDING", "2026-01-01T10:00:02Z"
        )
    )

    assert provider.status_code == 200
    assert merchant.status_code == 200
    assert len(merchant.json()["created_incidents"]) == 1

    incidents = client.get("/api/v1/incidents")

    assert incidents.status_code == 200
    assert incidents.json()[0]["status"] == "OPEN"


def test_duplicate_provider_event_is_ignored(authenticated_client):
    client = authenticated_client

    payment_id = create_payment(client)

    body = event(
        payment_id, "PROVIDER", "evt-duplicate",
        "SUCCEEDED", "2026-01-01T10:00:00Z"
    )

    first = client.post("/api/v1/events", json=body)
    second = client.post("/api/v1/events", json=body)

    assert first.status_code == second.status_code == 200
    assert second.json()["duplicate"] is True

    timeline = client.get(
        f"/api/v1/payments/{payment_id}/events"
    )

    assert timeline.status_code == 200
    assert len(timeline.json()) == 1


def test_older_event_does_not_overwrite_newer_source_status(
    authenticated_client
):
    client = authenticated_client

    payment_id = create_payment(client)

    newer = event(
        payment_id, "PROVIDER", "evt-new",
        "SUCCEEDED", "2026-01-01T10:00:10Z"
    )

    older = event(
        payment_id, "PROVIDER", "evt-old",
        "PENDING", "2026-01-01T10:00:01Z"
    )

    client.post("/api/v1/events", json=newer)
    client.post("/api/v1/events", json=older)

    response = client.get(
        f"/api/v1/payments/{payment_id}"
    )

    assert response.status_code == 200
    assert response.json()["provider_status"] == "SUCCEEDED"


def test_event_amount_must_match_payment(authenticated_client):
    client = authenticated_client

    payment_id = create_payment(client)

    body = event(
        payment_id, "PROVIDER", "evt-bad-amount",
        "SUCCEEDED", "2026-01-01T10:00:00Z"
    )

    body["amount_minor"] = 123

    response = client.post("/api/v1/events", json=body)

    assert response.status_code == 400


def test_incident_can_be_resolved_with_audit_note(
    authenticated_client
):
    client = authenticated_client

    payment_id = create_payment(client)

    client.post(
        "/api/v1/events",
        json=event(
            payment_id, "PROVIDER", "evt-p",
            "SUCCEEDED", "2026-01-01T10:00:00Z"
        )
    )

    response = client.post(
        "/api/v1/events",
        json=event(
            payment_id, "MERCHANT", "evt-m",
            "PENDING", "2026-01-01T10:00:01Z"
        )
    )

    assert response.status_code == 200

    incident_id = response.json()["created_incidents"][0]

    resolved = client.post(
        f"/api/v1/incidents/{incident_id}/resolve",
        json={
            "resolution_note": "Verified against provider status API"
        }
    )

    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"


# -----------------------------------------
# Authentication security tests
# -----------------------------------------

def test_payment_creation_requires_authentication(client):
    response = client.post(
        "/api/v1/payments",
        json={
            "merchant_reference": "UNAUTHORIZED-ORDER",
            "amount_minor": 500000,
            "currency": "INR"
        }
    )

    assert response.status_code == 401


def test_event_ingestion_requires_authentication(client):
    response = client.post(
        "/api/v1/events",
        json=event(
            "pay_test",
            "PROVIDER",
            "evt-unauthorized",
            "SUCCEEDED",
            "2026-01-01T10:00:00Z"
        )
    )

    assert response.status_code == 401


def test_queue_event_requires_authentication(client):
    response = client.post(
        "/api/v1/events/queue",
        json=event(
            "pay_test",
            "PROVIDER",
            "evt-unauthorized-queue",
            "SUCCEEDED",
            "2026-01-01T10:00:00Z"
        )
    )

    assert response.status_code == 401


# -----------------------------------------
# Webhook signature security test
# -----------------------------------------

def test_webhook_rejects_missing_invalid_and_expired_signatures(
    client, monkeypatch
):
    secret = "test-provider-webhook-secret"
    monkeypatch.setenv("PROVIDER_WEBHOOK_SECRET", secret)

    payload = {
        "payment_id": "pay_nonexistent",
        "source": "PROVIDER",
        "provider": "mock_provider_a",
        "provider_event_id": "webhook-security-001",
        "event_type": "PAYMENT_SUCCEEDED",
        "status": "SUCCEEDED",
        "amount_minor": 25000,
        "currency": "INR",
        "provider_reference": "webhook-ref-001",
        "occurred_at": "2026-02-01T10:00:00Z",
        "payload": {}
    }

    raw_body = json.dumps(payload).encode("utf-8")
    request_id = "webhook-request-001"

    def generate_signature(timestamp):
        signed_payload = (
            timestamp.encode("utf-8")
            + b"."
            + request_id.encode("utf-8")
            + b"."
            + raw_body
        )

        return hmac.new(
            secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256
        ).hexdigest()

    timestamp = str(int(time.time()))
    valid_signature = generate_signature(timestamp)

    common_headers = {
        "X-PayShield-Timestamp": timestamp,
        "X-PayShield-Request-ID": request_id
    }

    # Missing signature must be rejected.
    missing = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers=common_headers
    )

    assert missing.status_code == 401

    # Invalid signature must be rejected.
    invalid = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers={
            **common_headers,
            "X-PayShield-Signature": "sha256=invalid"
        }
    )

    assert invalid.status_code == 401

    # Expired timestamp must be rejected.
    expired_timestamp = str(int(time.time()) - 600)

    expired = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers={
            "X-PayShield-Timestamp": expired_timestamp,
            "X-PayShield-Request-ID": request_id,
            "X-PayShield-Signature": (
                "sha256=" + generate_signature(expired_timestamp)
            )
        }
    )

    assert expired.status_code == 401

    # Valid signature reaches event validation.
    # The payment does not exist, so ingestion should fail.
    valid = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers={
            **common_headers,
            "X-PayShield-Signature": "sha256=" + valid_signature
        }
    )

    assert valid.status_code == 400


# -----------------------------------------
# Webhook helper
# -----------------------------------------

def create_signed_webhook_headers(payload, secret, request_id):
    raw_body = json.dumps(payload).encode("utf-8")
    timestamp = str(int(time.time()))

    signed_payload = (
        timestamp.encode("utf-8")
        + b"."
        + request_id.encode("utf-8")
        + b"."
        + raw_body
    )

    signature = hmac.new(
        secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256
    ).hexdigest()

    headers = {
        "X-PayShield-Timestamp": timestamp,
        "X-PayShield-Request-ID": request_id,
        "X-PayShield-Signature": "sha256=" + signature
    }

    return raw_body, headers


# -----------------------------------------
# Webhook replay protection tests
# -----------------------------------------

def test_valid_signed_webhook_is_accepted(
    authenticated_client, monkeypatch
):
    client = authenticated_client

    secret = "test-provider-webhook-secret"
    monkeypatch.setenv("PROVIDER_WEBHOOK_SECRET", secret)

    payment_id = create_payment(client)

    payload = event(
        payment_id,
        "PROVIDER",
        "webhook-success-001",
        "SUCCEEDED",
        "2026-02-01T10:00:00Z"
    )

    raw_body, headers = create_signed_webhook_headers(
        payload, secret, "request-success-001"
    )

    response = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers=headers
    )

    assert response.status_code == 200, response.text
    assert response.json()["duplicate"] is False
    assert response.json()["message"] == "Event accepted"

    timeline = client.get(
        f"/api/v1/payments/{payment_id}/events"
    )

    assert timeline.status_code == 200
    assert len(timeline.json()) == 1


def test_repeated_webhook_request_id_is_rejected(
    authenticated_client, monkeypatch
):
    client = authenticated_client

    secret = "test-provider-webhook-secret"
    monkeypatch.setenv("PROVIDER_WEBHOOK_SECRET", secret)

    payment_id = create_payment(client)

    payload = event(
        payment_id,
        "PROVIDER",
        "webhook-replay-001",
        "SUCCEEDED",
        "2026-02-01T10:00:00Z"
    )

    raw_body, headers = create_signed_webhook_headers(
        payload, secret, "request-replay-001"
    )

    first = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers=headers
    )

    second = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body,
        headers=headers
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text

    timeline = client.get(
        f"/api/v1/payments/{payment_id}/events"
    )

    assert timeline.status_code == 200
    assert len(timeline.json()) == 1


def test_duplicate_provider_event_with_new_request_id_is_ignored(
    authenticated_client, monkeypatch
):
    client = authenticated_client

    secret = "test-provider-webhook-secret"
    monkeypatch.setenv("PROVIDER_WEBHOOK_SECRET", secret)

    payment_id = create_payment(client)

    payload = event(
        payment_id,
        "PROVIDER",
        "webhook-event-duplicate-001",
        "SUCCEEDED",
        "2026-02-01T10:00:00Z"
    )

    raw_body_1, headers_1 = create_signed_webhook_headers(
        payload, secret, "request-duplicate-001"
    )

    raw_body_2, headers_2 = create_signed_webhook_headers(
        payload, secret, "request-duplicate-002"
    )

    first = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body_1,
        headers=headers_1
    )

    second = client.post(
        "/api/v1/webhooks/provider",
        content=raw_body_2,
        headers=headers_2
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()["duplicate"] is True
    assert second.json()["message"] == "Duplicate event ignored"

    timeline = client.get(
        f"/api/v1/payments/{payment_id}/events"
    )

    assert timeline.status_code == 200
    assert len(timeline.json()) == 1
