
def register(client, email="admin@example.com", password="StrongPass123!"):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": password
        },
        headers={
            "X-Admin-Bootstrap-Token": "test-bootstrap-token"
        }
    )


def login(client, email="admin@example.com", password="StrongPass123!"):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password}
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_protected_payment_list(client):
    created = register(client)
    assert created.status_code == 200
    assert created.json()["role"] == "ADMIN"

    token = login(client)
    headers = auth(token)

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.get("/api/v1/payments").status_code == 401
    assert client.get("/api/v1/payments", headers=headers).status_code == 200


def test_incident_acknowledge_investigate_resolve_and_audit(client):
    register(client)
    token = login(client)
    headers = auth(token)

    # Create payment (authentication required)
    payment_response = client.post(
        "/api/v1/payments",
        json={
            "merchant_reference": "AUTH-INC-1",
            "amount_minor": 25000,
            "currency": "INR"
        },
        headers=headers
    )

    assert payment_response.status_code == 200, payment_response.text
    payment = payment_response.json()
    pid = payment["payment_id"]

    # Prepare event payload
    def event(source, event_id, status, when):
        return {
            "payment_id": pid,
            "source": source,
            "provider": "mock_provider_a",
            "provider_event_id": event_id,
            "event_type": f"PAYMENT_{status}",
            "status": status,
            "amount_minor": 25000,
            "currency": "INR",
            "provider_reference": "auth-ref-1",
            "occurred_at": when,
            "payload": {}
        }

    # Submit provider event (authentication required)
    provider_event = client.post(
        "/api/v1/events",
        json=event(
            "PROVIDER",
            "auth-evt-1",
            "SUCCEEDED",
            "2026-02-01T10:00:00Z"
        ),
        headers=headers
    )
    assert provider_event.status_code == 200, provider_event.text

    # Submit merchant event (authentication required)
    merchant_event = client.post(
        "/api/v1/events",
        json=event(
            "MERCHANT",
            "auth-evt-2",
            "PENDING",
            "2026-02-01T10:00:01Z"
        ),
        headers=headers
    )
    assert merchant_event.status_code == 200, merchant_event.text

    mismatch = merchant_event.json()
    assert mismatch["created_incidents"], mismatch

    incident_id = mismatch["created_incidents"][0]

    # Acknowledge incident
    ack = client.post(
        f"/api/v1/incidents/{incident_id}/acknowledge",
        json={"note": "I have accepted this incident for review."},
        headers=headers
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["status"] == "ACKNOWLEDGED"

    # Investigate incident
    investigation = client.post(
        f"/api/v1/incidents/{incident_id}/investigate",
        json={"note": "Compared merchant and provider event records."},
        headers=headers
    )
    assert investigation.status_code == 200, investigation.text
    assert investigation.json()["status"] == "INVESTIGATING"

    # Resolve incident
    resolved = client.post(
        f"/api/v1/incidents/{incident_id}/resolve",
        json={
            "resolution_note": "Verified provider outcome and documented resolution."
        },
        headers=headers
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "RESOLVED"

    # Verify audit logs
    logs = client.get("/api/v1/audit-logs", headers=headers)
    assert logs.status_code == 200, logs.text

    actions = [row["action"] for row in logs.json()]
    assert {
        "ACKNOWLEDGED",
        "INVESTIGATION_NOTE",
        "MANUAL_RESOLUTION"
    }.issubset(set(actions))
def test_admin_can_create_operator_but_operator_cannot_create_users(client):
    # Register and log in as the first ADMIN.
    registration = register(client)
    assert registration.status_code == 200

    admin_token = login(client)
    admin_headers = auth(admin_token)

    # ADMIN creates an OPERATOR account.
    operator_response = client.post(
        "/api/v1/admin/users",
        json={
            "email": "operator@example.com",
            "full_name": "Test Operator",
            "password": "StrongOperator123!"
        },
        headers=admin_headers
    )

    assert operator_response.status_code == 200, operator_response.text
    assert operator_response.json()["role"] == "OPERATOR"

    # ADMIN cannot create another account with the same email.
    duplicate_response = client.post(
        "/api/v1/admin/users",
        json={
            "email": "operator@example.com",
            "full_name": "Duplicate Operator",
            "password": "StrongOperator123!"
        },
        headers=admin_headers
    )

    assert duplicate_response.status_code == 409

    # Log in as the newly created OPERATOR.
    operator_login = client.post(
        "/api/v1/auth/login",
        data={
            "username": "operator@example.com",
            "password": "StrongOperator123!"
        }
    )

    assert operator_login.status_code == 200

    operator_token = operator_login.json()["access_token"]
    operator_headers = auth(operator_token)

    # OPERATOR must not be allowed to create another user.
    forbidden_response = client.post(
        "/api/v1/admin/users",
        json={
            "email": "another@example.com",
            "full_name": "Another Operator",
            "password": "StrongAnother123!"
        },
        headers=operator_headers
    )

    assert forbidden_response.status_code == 403


