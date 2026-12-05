
def create_accounts(client, currency="INR"):
    """Create the two accounts needed for journal-entry tests."""
    accounts = [
        {
            "account_code": "PAYMENT_CLEARING",
            "account_name": "Payment Clearing Account",
            "currency": currency,
        },
        {
            "account_code": "MERCHANT_PAYABLE",
            "account_name": "Merchant Payable Account",
            "currency": currency,
        },
    ]

    for account in accounts:
        response = client.post("/api/v1/ledger/accounts", json=account)
        assert response.status_code in (200, 201), response.text


def balanced_entry():
    return {
        "reference": "TEST-PAYMENT-001",
        "description": "Test balanced payment journal",
        "currency": "INR",
        "lines": [
            {
                "account_code": "PAYMENT_CLEARING",
                "side": "DEBIT",
                "amount_minor": 500000,
            },
            {
                "account_code": "MERCHANT_PAYABLE",
                "side": "CREDIT",
                "amount_minor": 500000,
            },
        ],
    }


def test_create_ledger_accounts(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/ledger/accounts",
        json={
            "account_code": "TEST_ACCOUNT",
            "account_name": "Test Account",
            "currency": "INR",
        },
    )

    assert response.status_code in (200, 201), response.text

    accounts_response = authenticated_client.get(
        "/api/v1/ledger/accounts"
    )

    assert accounts_response.status_code == 200

    accounts = accounts_response.json()
    assert any(
        account["account_code"] == "TEST_ACCOUNT"
        for account in accounts
    )


def test_duplicate_account_code_is_rejected(authenticated_client):
    account = {
        "account_code": "DUPLICATE_ACCOUNT",
        "account_name": "Duplicate Test Account",
        "currency": "INR",
    }

    first = authenticated_client.post(
        "/api/v1/ledger/accounts", json=account
    )
    assert first.status_code in (200, 201), first.text

    second = authenticated_client.post(
        "/api/v1/ledger/accounts", json=account
    )

    assert second.status_code in (400, 409, 422), second.text


def test_balanced_journal_entry_is_posted(authenticated_client):
    create_accounts(authenticated_client)

    response = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=balanced_entry(),
    )

    assert response.status_code in (200, 201), response.text

    result = response.json()

    assert result["status"] == "POSTED"
    assert result["debit_minor"] == 500000
    assert result["credit_minor"] == 500000


def test_unbalanced_journal_entry_is_rejected(authenticated_client):
    create_accounts(authenticated_client)

    entry = balanced_entry()
    entry["lines"][1]["amount_minor"] = 400000

    response = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=entry,
    )

    assert response.status_code == 422
    assert "not balanced" in response.text.lower()


def test_invalid_account_is_rejected(authenticated_client):
    create_accounts(authenticated_client)

    entry = balanced_entry()
    entry["lines"][0]["account_code"] = "UNKNOWN_ACCOUNT"

    response = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=entry,
    )

    assert response.status_code in (400, 404, 422), response.text


def test_currency_mismatch_is_rejected(authenticated_client):
    create_accounts(authenticated_client, currency="INR")

    entry = balanced_entry()
    entry["currency"] = "USD"

    response = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=entry,
    )

    assert response.status_code in (400, 422), response.text


def test_journal_entry_appears_in_audit_logs(authenticated_client):
    create_accounts(authenticated_client)

    response = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=balanced_entry(),
    )

    assert response.status_code in (200, 201), response.text

    entry_id = response.json()["entry_id"]

    audit_response = authenticated_client.get(
        "/api/v1/audit-logs"
    )

    assert audit_response.status_code == 200

    audit_logs = audit_response.json()

    assert any(
        log.get("entity_id") == entry_id
        and log.get("action") == "POSTED"
        for log in audit_logs
    )


def test_duplicate_journal_reference_is_rejected(authenticated_client):
    create_accounts(authenticated_client)

    first = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=balanced_entry(),
    )
    assert first.status_code == 200, first.text

    duplicate = balanced_entry()
    duplicate["description"] = "Attempted duplicate reference"
    duplicate["lines"][0]["amount_minor"] = 700
    duplicate["lines"][1]["amount_minor"] = 700

    second = authenticated_client.post(
        "/api/v1/ledger/entries",
        json=duplicate,
    )

    assert second.status_code == 409, second.text
    assert "reference already exists" in second.text.lower()
