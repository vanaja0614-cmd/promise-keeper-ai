import os
import tempfile
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

_TEMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TEMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB.name}"
os.environ["ENV"] = "test"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["AI_MAX_RETRIES"] = "0"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.core.security import create_access_token, hash_password, limiter  # noqa: E402
from app.database import SessionLocal, configure_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditRecord, Commitment, Customer, Order, Refund, Ticket, User  # noqa: E402
from app.services import groq_service, hindsight_service  # noqa: E402
from app.services.migrations import run_migrations  # noqa: E402


def _uid() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def users(client: TestClient):
    if hasattr(limiter, "reset"):
        limiter.reset()
    email_a = f"qa-agenta-{_uid()}@example.com"
    email_b = f"qa-agentb-{_uid()}@example.com"
    reg_a = client.post("/api/v1/auth/register", json={"name": "QA Agent A", "email": email_a, "password": "Password123!"}).json()
    reg_b = client.post("/api/v1/auth/register", json={"name": "QA Agent B", "email": email_b, "password": "Password123!"}).json()

    sup_email = f"qa-sup-{_uid()}@example.com"
    with SessionLocal() as db:
        db.add(User(name="QA Supervisor", email=sup_email, password_hash=hash_password(uuid.uuid4().hex), role="supervisor"))
        db.commit()

    return {
        "a_hdr": {"Authorization": f"Bearer {reg_a['access_token']}"},
        "b_hdr": {"Authorization": f"Bearer {reg_b['access_token']}"},
        "sup_hdr": {"Authorization": f"Bearer {create_access_token(sup_email, role='supervisor')}"},
        "a_email": email_a,
    }


@pytest.fixture(autouse=True)
def _clean_ai_cache():
    yield
    get_settings.cache_clear()
    groq_service.close_groq_client()
    hindsight_service.close_hindsight_client()


# ==============================================================================
# MODULE 1: CUSTOMER SUPPORT (AI)
# ==============================================================================

def test_m1_customer_support_functional(client: TestClient, users, monkeypatch):
    # Valid input (mocked Groq)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_qa_test")
    get_settings.cache_clear()
    mock_groq = MagicMock(spec=httpx.Client)
    mock_groq.post.return_value = httpx.Response(200, json={"choices": [{"message": {"content": "Order ORD-88213 is Delayed."}}]})
    with patch.object(groq_service, "get_groq_client", return_value=mock_groq):
        res = client.post("/api/v1/ai/support", headers=users["a_hdr"], json={"customer_id": "C-1042", "message": "Where is ORD-88213?"})
        assert res.status_code == 200
        assert "ORD-88213" in res.json()["ai_response"]

    # Invalid input (nonexistent customer & blank message)
    assert client.post("/api/v1/ai/support", headers=users["a_hdr"], json={"customer_id": "C-MISSING", "message": "Hi"}).status_code == 404
    assert client.post("/api/v1/ai/support", headers=users["a_hdr"], json={"customer_id": "C-1042", "message": "   "}).status_code == 422

    # Missing required fields
    assert client.post("/api/v1/ai/support", headers=users["a_hdr"], json={"customer_id": "C-1042"}).status_code == 422

    # Unauthorized
    assert client.post("/api/v1/ai/support", json={"customer_id": "C-1042", "message": "Hi"}).status_code == 401

    # Backend failure (503)
    down = MagicMock(spec=httpx.Client)
    down.post.return_value = httpx.Response(503, json={"error": "down"})
    with patch.object(groq_service, "get_groq_client", return_value=down):
        assert client.post("/api/v1/ai/support", headers=users["a_hdr"], json={"customer_id": "C-1042", "message": "Hi"}).status_code == 503

    # Persistence: AuditRecord saved for ai_support_interaction
    with SessionLocal() as db:
        assert db.query(AuditRecord).filter(AuditRecord.action == "ai_support_interaction").count() >= 1


# ==============================================================================
# MODULE 2: CUSTOMER MEMORY
# ==============================================================================

def test_m2_customer_memory_functional(client: TestClient, users, monkeypatch):
    # Create isolated commitment -> verify -> retain in operational memory
    c_res = client.post("/api/v1/commitments", headers=users["a_hdr"], json={
        "customer_id": "C-1042", "order_id": "ORD-88213", "promise": "QA Memory promise",
        "owner": "Dev Patel", "department": "Logistics", "deadline": "2027-01-10T12:00:00Z",
    })
    cid = c_res.json()["id"]
    client.post(f"/api/v1/commitments/{cid}/verify", headers=users["a_hdr"], json={"result": "Fulfilled", "source": "Carrier", "evidence": "Delivered"})

    # Valid retain
    ret = client.post(f"/api/v1/memories/retain/{cid}", headers=users["a_hdr"])
    assert ret.status_code == 201
    # Duplicate retain blocked (409)
    assert client.post(f"/api/v1/memories/retain/{cid}", headers=users["a_hdr"]).status_code == 409

    # Valid recall
    rec = client.get("/api/v1/memories/recall?category=Delivery%20Delay", headers=users["a_hdr"])
    assert rec.status_code == 200 and len(rec.json()) >= 1

    # Invalid / missing fields on cloud memory retain
    assert client.post("/memory/retain", headers=users["a_hdr"], json={"customer_id": "C-1042"}).status_code == 422
    assert client.get("/memory/recall?query=test&customer_id=C-NONEXISTENT", headers=users["a_hdr"]).status_code == 404

    # Unauthorized
    assert client.get("/api/v1/memories").status_code == 401

    # Backend failure (missing Hindsight key -> 503)
    monkeypatch.setenv("HINDSIGHT_API_KEY", "")
    get_settings.cache_clear()
    assert client.post("/memory/retain", headers=users["a_hdr"], json={"customer_id": "C-1042", "content": "Note"}).status_code == 503

    # Isolation between C-1042 and C-1038
    monkeypatch.setenv("HINDSIGHT_API_KEY", "hsk_qa_iso")
    get_settings.cache_clear()
    mock_hs = MagicMock(spec=httpx.Client)
    mock_hs.post.return_value = httpx.Response(200, json={"results": [{"text": "Only C-1042", "tags": ["customer:C-1042"]}, {"text": "Leak C-1038", "tags": ["customer:C-1038"]}]})
    with patch.object(hindsight_service, "get_hindsight_http_client", return_value=mock_hs):
        r = client.get("/memory/recall?query=note&customer_id=C-1042", headers=users["a_hdr"])
        assert r.status_code == 200
        assert r.json()["memories"] == ["Only C-1042"]


# ==============================================================================
# MODULE 3: ORDERS
# ==============================================================================

def test_m3_orders_functional(client: TestClient, users):
    # Create private customer for Agent A
    cust = client.post("/api/v1/customers", headers=users["a_hdr"], json={"name": "Order Cust", "email": f"ordcust-{_uid()}@example.com"}).json()
    ord_num = f"ORD-QA-{_uid()}"

    # Valid order create + retrieve + update
    created = client.post("/api/orders/", headers=users["a_hdr"], json={
        "order_number": ord_num, "customer_id": cust["id"], "product_name": "Webcam", "amount": "79.50",
    })
    assert created.status_code == 201
    fetched = client.get(f"/api/v1/orders/{ord_num}", headers=users["a_hdr"])
    assert fetched.status_code == 200 and fetched.json()["total"] == 79.5

    # Duplicate order_number -> 409
    dup = client.post("/api/orders/", headers=users["a_hdr"], json={
        "order_number": ord_num, "customer_id": cust["id"], "product_name": "Webcam", "amount": "79.50",
    })
    assert dup.status_code == 409

    # Invalid input (negative amount -> 422, missing order -> 404)
    assert client.post("/api/orders/", headers=users["a_hdr"], json={"order_number": "ORD-NEG", "customer_id": cust["id"], "product_name": "X", "amount": "-1"}).status_code == 422
    assert client.get("/api/v1/orders/ORD-NOPE", headers=users["a_hdr"]).status_code == 404

    # Missing required fields -> 422
    assert client.post("/api/orders/", headers=users["a_hdr"], json={"customer_id": cust["id"]}).status_code == 422

    # Unauthorized: unauth (401) and Agent B accessing Agent A's customer order (403)
    assert client.get("/api/v1/orders").status_code == 401
    assert client.get(f"/api/v1/orders/{ord_num}", headers=users["b_hdr"]).status_code == 403


# ==============================================================================
# MODULE 4: REFUNDS
# ==============================================================================

def test_m4_refunds_functional(client: TestClient, users):
    cust = client.post("/api/v1/customers", headers=users["a_hdr"], json={"name": "Refund Cust", "email": f"refcust-{_uid()}@example.com"}).json()
    ord_num = f"ORD-REF-{_uid()}"
    client.post("/api/orders/", headers=users["a_hdr"], json={"order_number": ord_num, "customer_id": cust["id"], "product_name": "Dock", "amount": "150.00"})

    # Valid refund request
    ref = client.post("/api/v1/refunds", headers=users["a_hdr"], json={
        "customer_id": cust["id"], "order_id": ord_num, "amount": "150.00", "reason": "Defective port",
    })
    assert ref.status_code == 201
    ref_pub = ref.json()["public_id"]

    # Duplicate refund for same order blocked (409)
    dup_ref = client.post("/api/v1/refunds", headers=users["a_hdr"], json={
        "customer_id": cust["id"], "order_id": ord_num, "amount": "150.00", "reason": "Duplicate submit",
    })
    assert dup_ref.status_code == 409

    # Invalid input: refund exceeds order total (400/422) or zero amount (422)
    assert client.post("/api/v1/refunds", headers=users["a_hdr"], json={"customer_id": cust["id"], "order_id": ord_num, "amount": "0", "reason": "Zero"}).status_code == 422

    # Missing required fields -> 422
    assert client.post("/api/v1/refunds", headers=users["a_hdr"], json={"customer_id": cust["id"]}).status_code == 422

    # Unauthorized refund prevention:
    # 1) Unauthenticated -> 401
    assert client.get("/api/v1/refunds").status_code == 401
    # 2) Agent B cannot read or modify Agent A's refund -> 403
    assert client.get(f"/api/v1/refunds/{ref_pub}", headers=users["b_hdr"]).status_code == 403
    # 3) Regular agent cannot approve/complete refund payout -> 403; Supervisor can -> 200
    assert client.put(f"/api/v1/refunds/{ref_pub}", headers=users["a_hdr"], json={"status": "completed"}).status_code == 403
    sup_done = client.put(f"/api/v1/refunds/{ref_pub}", headers=users["sup_hdr"], json={"status": "completed", "transaction_reference": "TXN-QA-1"})
    assert sup_done.status_code == 200
    assert sup_done.json()["status"] == "completed"


# ==============================================================================
# MODULE 5: TICKETS
# ==============================================================================

def test_m5_tickets_functional(client: TestClient, users):
    tkt = client.post("/api/v1/tickets", headers=users["a_hdr"], json={
        "customer_id": "C-1042", "order_id": "ORD-88213", "category": "Tracking",
        "description": "Tracking link not updating", "priority": "High", "employee": "Maya Lopez", "department": "Customer Care",
    })
    assert tkt.status_code == 201
    tkt_id = tkt.json()["id"]

    # Update ticket status via v1 PATCH
    upd = client.patch(f"/api/v1/tickets/{tkt_id}", headers=users["a_hdr"], json={"status": "Resolved"})
    assert upd.status_code == 200 and upd.json()["status"] == "Resolved"

    # Retrieve ticket history & messages
    assert client.get(f"/api/v1/tickets/{tkt_id}/messages", headers=users["a_hdr"]).status_code == 200
    assert client.post(f"/api/v1/tickets/{tkt_id}/messages", headers=users["a_hdr"], json={"text": "Resolved with carrier."}).status_code == 201

    # Invalid / missing fields / unauthorized
    assert client.post("/api/v1/tickets", headers=users["a_hdr"], json={"customer_id": "C-1042"}).status_code == 422
    assert client.get("/api/v1/tickets").status_code == 401
    assert client.patch(f"/api/v1/tickets/{tkt_id}", headers=users["b_hdr"], json={"status": "Open"}).status_code == 403


# ==============================================================================
# MODULE 6: COMMITMENT VERIFICATION
# ==============================================================================

def test_m6_commitments_functional(client: TestClient, users):
    # Blank promise rejected (422)
    assert client.post("/api/v1/commitments", headers=users["a_hdr"], json={
        "customer_id": "C-1042", "order_id": "ORD-88213", "promise": "     ",
        "owner": "Dev Patel", "department": "Logistics", "deadline": "2027-01-15T12:00:00Z",
    }).status_code == 422

    # Valid commitment create -> verify -> lock against duplicate verification/edit
    c = client.post("/api/v1/commitments", headers=users["a_hdr"], json={
        "customer_id": "C-1042", "order_id": "ORD-88213", "promise": "Deliver replacement charger",
        "owner": "Dev Patel", "department": "Logistics", "deadline": "2027-01-15T12:00:00Z",
    })
    assert c.status_code == 201
    cid = c.json()["id"]

    v = client.post(f"/api/v1/commitments/{cid}/verify", headers=users["a_hdr"], json={
        "result": "Fulfilled", "source": "Carrier scan", "evidence": "Signed delivery scan.",
    })
    assert v.status_code == 200 and v.json()["status"] == "Fulfilled"

    # Cannot edit or delete after verification (409)
    assert client.patch(f"/api/v1/commitments/{cid}", headers=users["a_hdr"], json={"owner": "Other"}).status_code == 409
    assert client.delete(f"/api/v1/commitments/{cid}", headers=users["a_hdr"]).status_code == 409

    # Missing fields / unauthorized
    assert client.post("/api/v1/commitments", headers=users["a_hdr"], json={"customer_id": "C-1042"}).status_code == 422
    assert client.get("/api/v1/commitments").status_code == 401
    assert client.get(f"/api/commitments/{cid}", headers=users["b_hdr"]).status_code == 403

    # Persistence: verified commitment remains Fulfilled in DB
    with SessionLocal() as db:
        saved = db.query(Commitment).filter(Commitment.public_id == cid).one()
        assert saved.status == "Fulfilled"


# ==============================================================================
# MODULE 7: AUTHENTICATION
# ==============================================================================

def test_m7_authentication_functional(client: TestClient):
    if hasattr(limiter, "reset"):
        limiter.reset()
    email = f"qa-auth-{_uid()}@example.com"

    # Invalid / missing registration fields
    assert client.post("/api/v1/auth/register", json={"name": "A", "email": "not-email", "password": "short"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"email": email}).status_code == 422

    # Valid registration
    reg = client.post("/api/v1/auth/register", json={"name": "Auth QA", "email": email, "password": "Password123!"})
    assert reg.status_code == 200

    # Duplicate registration -> 409
    assert client.post("/api/v1/auth/register", json={"name": "Auth QA", "email": email, "password": "Password123!"}).status_code == 409

    # Invalid login -> 401
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword!"}).status_code == 401

    # Valid login -> protected access -> logout -> revoked
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login.status_code == 200
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=hdr).status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401
    assert client.get("/api/v1/customers").status_code == 401

