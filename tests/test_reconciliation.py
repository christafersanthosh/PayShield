
def test_settlement_csv_import_flags_missing_reference(
    authenticated_client
):
    client = authenticated_client

    payment_response = client.post(
        "/api/v1/payments",
        json={
            "merchant_reference": "ORDER-REC",
            "amount_minor": 10000,
            "currency": "INR"
        }
    )

    assert payment_response.status_code == 200

    payment = payment_response.json()

    event = {
        "payment_id": payment["payment_id"],
        "source": "PROVIDER",
        "provider": "mock_provider_a",
        "provider_event_id": "settle-evt-1",
        "event_type": "PAYMENT_SUCCEEDED",
        "status": "SUCCEEDED",
        "amount_minor": 10000,
        "currency": "INR",
        "provider_reference": "gateway-settle-1",
        "occurred_at": "2026-01-01T10:00:00Z",
        "payload": {}
    }

    event_response = client.post(
        "/api/v1/events",
        json=event
    )

    assert event_response.status_code == 200

    csv_content = (
        "provider_reference,amount_minor,currency,settlement_status\n"
        "gateway-settle-1,10000,INR,SETTLED\n"
        "missing-ref,5000,INR,SETTLED\n"
    )

    response = client.post(
        "/api/v1/reconciliation/import",
        files={
            "file": (
                "settlement.csv",
                csv_content,
                "text/csv"
            )
        }
    )

    assert response.status_code == 200
    assert response.json()["matched_rows"] == 1
    assert response.json()["exception_rows"] == 1


def test_reconciliation_exception_creates_incident(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/reconciliation/import",
        files={
            "file": (
                "unmatched-settlement.csv",
                (
                    "provider_reference,amount_minor,currency,settlement_status\n"
                    "not-found-ref,2500,INR,SETTLED\n"
                ),
                "text/csv",
            )
        },
    )

    assert response.status_code == 200, response.text

    incidents_response = authenticated_client.get("/api/v1/incidents")
    assert incidents_response.status_code == 200
    incidents = incidents_response.json()

    reconciliation_incidents = [
        item for item in incidents
        if item["incident_type"] == "RECONCILIATION_EXCEPTION"
    ]
    assert len(reconciliation_incidents) == 1
    assert reconciliation_incidents[0]["payment_id"] is None
    assert reconciliation_incidents[0]["evidence"]["result"] == "UNMATCHED"
