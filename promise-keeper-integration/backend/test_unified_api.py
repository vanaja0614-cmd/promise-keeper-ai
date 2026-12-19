import os
import tempfile
import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

_TEMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TEMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB.name}"
os.environ["ENV"] = "test"
os.environ["SEED_DEMO_DATA"] = "true"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.main import app  # noqa: E402


def _unique_email() -> str:
    return f"agent-{uuid.uuid4().hex[:8]}@example.com"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def auth_headers(client: TestClient) -> dict[str, str]:
    email = _unique_email()
    res = client.post(
        "/api/v1/auth/register",
        json={"name": "Integration Lead", "email": email, "password": "StrongPassword123!"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_root(client: TestClient):
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"


def test_auth_protection_login_and_me(client: TestClient):
    assert client.get("/api/v1/customers").status_code == 401
    assert client.get("/api/customers/").status_code == 401
    assert client.get("/promise/check?customer_id=C-1042").status_code == 401

    email = _unique_email()
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Tester Two", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 200

    login = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    bad_login = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong"})
    assert bad_login.status_code == 401


def test_admin_diagnostic_routes_require_admin(client: TestClient, auth_headers: dict[str, str]):
    assert client.get("/database/tables", headers=auth_headers).status_code == 403
    assert client.get("/health/database", headers=auth_headers).status_code == 403


def test_customers_orders_and_refunds_parity(client: TestClient, auth_headers: dict[str, str]):
    c_v1 = client.get("/api/v1/customers", headers=auth_headers)
    assert c_v1.status_code == 200
    assert len(c_v1.json()) >= 5

    c_legacy = client.get("/api/customers/", headers=auth_headers)
    assert c_legacy.status_code == 200
    assert len(c_legacy.json()) == len(c_v1.json())

    assert client.get("/api/v1/customers/C-1042", headers=auth_headers).status_code == 200
    assert client.get("/api/customers/1", headers=auth_headers).status_code == 200

    o_v1 = client.get("/api/v1/orders?customer_id=C-1042", headers=auth_headers)
    assert o_v1.status_code == 200
    assert len(o_v1.json()) >= 2

    patched = client.patch(
        "/api/v1/orders/ORD-88213",
        headers=auth_headers,
        json={"replacement_status": "Shipped"},
    )
    assert patched.status_code == 200
    assert patched.json()["replacement_status"] == "Shipped"

    refunds = client.get("/api/refunds/", headers=auth_headers)
    assert refunds.status_code == 200
    assert len(refunds.json()) >= 1


def test_tickets_and_messages(client: TestClient, auth_headers: dict[str, str]):
    msgs = client.get("/api/v1/tickets/TKT-5001/messages", headers=auth_headers)
    assert msgs.status_code == 200
    assert len(msgs.json()) >= 2

    posted = client.post(
        "/api/v1/tickets/TKT-5001/messages",
        headers=auth_headers,
        json={"text": "Checking carrier status now."},
    )
    assert posted.status_code == 201
    assert posted.json()["text"] == "Checking carrier status now."

    created = client.post(
        "/api/v1/tickets",
        headers=auth_headers,
        json={
            "customer_id": "C-1042",
            "order_id": "ORD-88213",
            "category": "Delivery Delay",
            "description": "Package delayed beyond SLA.",
            "priority": "High",
            "employee": "Maya Lopez",
            "department": "Logistics",
        },
    )
    assert created.status_code == 201
    assert created.json()["customer_id"] == "C-1042"


def test_commitments_automated_and_manual_verification(client: TestClient, auth_headers: dict[str, str]):
    created = client.post(
        "/api/v1/commitments",
        headers=auth_headers,
        json={
            "customer_id": "C-1042",
            "order_id": "ORD-88213",
            "ticket_id": "TKT-5001",
            "promise": "Send updated carrier tracking link",
            "owner": "Dev Patel",
            "department": "Logistics",
            "deadline": "2027-01-15T18:00:00Z",
        },
    )
    assert created.status_code == 201
    com_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/commitments/{com_id}",
        headers=auth_headers,
        json={"owner": "Maya Lopez"},
    )
    assert updated.status_code == 200
    assert updated.json()["owner"] == "Maya Lopez"

    verified = client.post(
        f"/api/v1/commitments/{com_id}/verify",
        headers=auth_headers,
        json={
            "result": "Fulfilled",
            "source": "Carrier synthetic record",
            "evidence": "Carrier tracking link delivered and confirmed.",
        },
    )
    assert verified.status_code == 200
    assert verified.json()["status"] == "Fulfilled"

    # Verified commitment cannot be edited or deleted
    assert client.patch(f"/api/v1/commitments/{com_id}", headers=auth_headers, json={"owner": "X"}).status_code == 409
    assert client.delete(f"/api/v1/commitments/{com_id}", headers=auth_headers).status_code == 409

    # Automated refund-linked verification (/api/commitments/{id}/verify)
    auto_com = client.post(
        "/api/commitments/",
        headers=auth_headers,
        json={
            "customer_id": 3,
            "ticket_id": 1,
            "refund_id": 1,
            "promise_description": "Verify completed espresso machine refund",
            "responsible_person": "Jordan Lee",
            "responsible_department": "Billing",
            "due_date": "2026-05-20T18:00:00Z",
        },
    )
    # Ticket 1 belongs to customer 1, so ownership guard returns 400
    assert auto_com.status_code == 400

    auto_com_ok = client.post(
        "/api/commitments/",
        headers=auth_headers,
        json={
            "customer_id": 3,
            "refund_id": 1,
            "promise_description": "Verify completed espresso machine refund",
            "responsible_person": "Jordan Lee",
            "responsible_department": "Billing",
            "due_date": "2026-05-20T18:00:00Z",
        },
    )
    assert auto_com_ok.status_code == 201
    auto_id = auto_com_ok.json()["id"]
    auto_verified = client.post(f"/api/commitments/{auto_id}/verify", headers=auth_headers)
    assert auto_verified.status_code == 200
    assert auto_verified.json()["verification_status"] == "verified"
    assert auto_verified.json()["status"] == "Fulfilled"

    # Memory retain from verified v1 commitment
    retained = client.post(f"/api/v1/memories/retain/{com_id}", headers=auth_headers)
    assert retained.status_code == 201
    assert retained.json()["id"] == f"MEM-{com_id}"


def test_promise_tracking_and_overdue_routes(client: TestClient, auth_headers: dict[str, str]):
    tracked = client.post(
        "/promise/track",
        headers=auth_headers,
        json={
            "customer_id": "C-1042",
            "order_id": "ORD-88213",
            "promise_description": "Confirm expedited replacement dispatch",
            "promised_by": "2025-01-01",
        },
    )
    assert tracked.status_code == 200
    pid = tracked.json()["promise_id"]

    checked = client.get("/promise/check?customer_id=C-1042", headers=auth_headers)
    assert checked.status_code == 200
    assert checked.json()["overdue_count"] >= 1

    status_upd = client.put(
        "/promise/status",
        headers=auth_headers,
        json={"promise_id": pid, "status": "Missed"},
    )
    assert status_upd.status_code == 200

    hist = client.get("/promise/history?customer_id=C-1042", headers=auth_headers)
    assert hist.status_code == 200
    assert hist.json()["total_promises"] >= 1


def test_memories_lessons_recommendations_and_ops(client: TestClient, auth_headers: dict[str, str]):
    recalled = client.get("/api/v1/memories/recall?category=Delivery%20Delay", headers=auth_headers)
    assert recalled.status_code == 200
    assert len(recalled.json()) >= 1

    lesson = client.post(
        "/api/v1/lessons",
        headers=auth_headers,
        json={
            "title": "Verify carrier scan before promising ETA",
            "observation": "Repeat carrier promises failed without scan confirmation.",
            "supporting_memory_ids": ["MEM-0871"],
            "pattern": "Failed",
            "improvement": "Check alternate warehouse inventory first.",
        },
    )
    assert lesson.status_code == 201

    rec = client.post(
        "/api/v1/recommendations",
        headers=auth_headers,
        json={"customer_id": "C-1042", "category": "Delivery Delay", "issue": "Laptop delayed"},
    )
    assert rec.status_code == 200
    assert rec.json()["human_approval_required"] is True

    app_res = client.post(
        "/api/v1/recommendations/approve",
        headers=auth_headers,
        json={
            "approved": True,
            "suggested_action": rec.json()["suggested_action"],
            "customer_id": "C-1042",
            "order_id": "ORD-88213",
            "owner": "Dev Patel",
            "department": "Logistics",
            "deadline": "2027-02-01T12:00:00Z",
        },
    )
    assert app_res.status_code == 200
    assert app_res.json()["approved"] is True

    assert client.get("/api/v1/analytics/overview", headers=auth_headers).status_code == 200
    assert client.get("/api/v1/activities", headers=auth_headers).status_code == 200
    assert client.get("/api/v1/notifications", headers=auth_headers).status_code == 200
    assert client.get("/api/v1/settings/preferences", headers=auth_headers).status_code == 200
    assert client.put(
        "/api/v1/settings/preferences",
        headers=auth_headers,
        json={"notifications": False},
    ).status_code == 200
    assert client.get("/api/audit/", headers=auth_headers).status_code == 403
    assert client.get("/api/resolutions/", headers=auth_headers).status_code == 200


def test_ai_support_unconfigured_and_mocked(client: TestClient, auth_headers: dict[str, str]):
    # Without GROQ_API_KEY, returns clean 503
    unconf = client.post(
        "/api/ai/support",
        headers=auth_headers,
        json={"customer_id": "C-1042", "message": "Where is my laptop?"},
    )
    assert unconf.status_code == 503

    # With mocked Groq generator, returns grounded response and logs audit
    with patch("app.services.support_ai_service.generate_ai_response", return_value="Your order ORD-88213 is currently Delayed."):
        ok = client.post(
            "/api/ai/support",
            headers=auth_headers,
            json={"customer_id": "C-1042", "message": "Where is my laptop?"},
        )
        assert ok.status_code == 200
        assert ok.json()["customer_public_id"] == "C-1042"
        assert "ORD-88213" in ok.json()["ai_response"]

    # Cloud Hindsight routes return 503 cleanly when HINDSIGHT_API_KEY is unconfigured
    assert client.get("/memory/recall?query=laptop&customer_id=C-1042", headers=auth_headers).status_code == 503
    assert client.post(
        "/memory/retain",
        headers=auth_headers,
        json={"customer_id": "C-1042", "content": "Prefers email"},
    ).status_code == 503
    assert client.get("/memory/reflect?query=summary&customer_id=C-1042", headers=auth_headers).status_code == 503
