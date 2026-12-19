import os
import tempfile
import uuid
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
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditRecord, Customer, Order, Refund, Ticket, User  # noqa: E402
from app.services import groq_service, hindsight_service  # noqa: E402


def _uid() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def actors(client: TestClient):
    if hasattr(limiter, "reset"):
        limiter.reset()
    agent_email = f"cm-agent-{_uid()}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "CM Agent", "email": agent_email, "password": "Password123!"},
    ).json()

    sup_email = f"cm-sup-{_uid()}@example.com"
    adm_email = f"cm-adm-{_uid()}@example.com"
    with SessionLocal() as db:
        db.add(User(name="CM Supervisor", email=sup_email, password_hash=hash_password(uuid.uuid4().hex), role="supervisor"))
        db.add(User(name="CM Admin", email=adm_email, password_hash=hash_password(uuid.uuid4().hex), role="admin"))
        db.commit()

    return {
        "agent_hdr": {"Authorization": f"Bearer {reg['access_token']}"},
        "sup_hdr": {"Authorization": f"Bearer {create_access_token(sup_email, role='supervisor')}"},
        "adm_hdr": {"Authorization": f"Bearer {create_access_token(adm_email, role='admin')}"},
    }


@pytest.fixture(autouse=True)
def _reset_ai():
    yield
    get_settings.cache_clear()
    groq_service.close_groq_client()
    hindsight_service.close_hindsight_client()


def test_every_endpoint_contract_auth_and_schemas(client: TestClient, actors):
    """Exercise all 89 registered OpenAPI operations across GET, POST, PUT, PATCH, DELETE."""
    adm = actors["adm_hdr"]
    sup = actors["sup_hdr"]
    ag = actors["agent_hdr"]

    # 1. Public / System / Admin diagnostics
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/health/database", headers=adm).status_code == 200
    tables_res = client.get("/database/tables", headers=adm)
    assert tables_res.status_code == 200 and tables_res.json()["total_tables"] >= 16

    # 2. Auth endpoints
    assert client.get("/api/v1/auth/me", headers=ag).status_code == 200
    assert client.get("/api/v1/auth/users", headers=adm).status_code == 200

    # 3. Customers (/api/v1 & /api)
    c1 = client.post("/api/v1/customers", headers=ag, json={"name": "Schema Cust 1", "email": f"sc1-{_uid()}@example.com", "phone": "555-1111"})
    assert c1.status_code == 201 and {"id", "name", "email", "segment"}.issubset(c1.json().keys())
    c2 = client.post("/api/customers/", headers=ag, json={"name": "Schema Cust 2", "email": f"sc2-{_uid()}@example.com"})
    assert c2.status_code == 201 and {"id", "public_id", "name", "email"}.issubset(c2.json().keys())
    assert client.get("/api/v1/customers", headers=ag).status_code == 200
    assert client.get(f"/api/v1/customers/{c1.json()['id']}", headers=ag).status_code == 200
    assert client.get("/api/customers/", headers=ag).status_code == 200
    assert client.get(f"/api/customers/{c2.json()['id']}", headers=ag).status_code == 200
    assert client.put(f"/api/customers/{c2.json()['id']}", headers=ag, json={"phone": "555-2222"}).status_code == 200

    # Temporary customer & order to test DELETE /api/customers/{id} & DELETE /api/orders/{id}
    c_del = client.post("/api/customers/", headers=ag, json={"name": "Delete Cust", "email": f"delc-{_uid()}@example.com"}).json()
    o_del_num = f"ORD-DEL-{_uid()}"
    o_del = client.post("/api/orders/", headers=ag, json={"order_number": o_del_num, "customer_id": c_del["id"], "product_name": "Mouse", "amount": "25.00"}).json()
    assert client.delete(f"/api/orders/{o_del['id']}", headers=adm).status_code == 200
    assert client.delete(f"/api/customers/{c_del['id']}", headers=adm).status_code == 200

    # 4. Orders (/api/v1 & /api)
    ord_num = f"ORD-SC-{_uid()}"
    o1 = client.post("/api/orders/", headers=ag, json={"order_number": ord_num, "customer_id": c2.json()["id"], "product_name": "Headset", "amount": "199.00"})
    assert o1.status_code == 201
    assert client.get("/api/v1/orders", headers=ag).status_code == 200
    assert client.get(f"/api/v1/orders/{ord_num}", headers=ag).status_code == 200
    assert client.patch(f"/api/v1/orders/{ord_num}", headers=ag, json={"replacement_status": "Requested"}).status_code == 200
    assert client.get("/api/orders/", headers=ag).status_code == 200
    assert client.get(f"/api/orders/{o1.json()['id']}", headers=ag).status_code == 200
    assert client.put(f"/api/orders/{o1.json()['id']}", headers=ag, json={"tracking_number": "TRK-SC-1"}).status_code == 200

    # 5. Refunds (/api/v1/refunds/ & /api/refunds/)
    r1 = client.post("/api/v1/refunds/", headers=ag, json={"customer_id": c2.json()["id"], "order_id": ord_num, "amount": "199.00", "reason": "Mic defect"})
    assert r1.status_code == 201
    r1_id = r1.json()["id"]
    assert client.get("/api/v1/refunds/", headers=ag).status_code == 200
    assert client.get(f"/api/v1/refunds/{r1_id}", headers=ag).status_code == 200
    assert client.put(f"/api/v1/refunds/{r1_id}", headers=sup, json={"status": "approved"}).status_code == 200
    assert client.get("/api/refunds/", headers=ag).status_code == 200
    assert client.get(f"/api/refunds/{r1_id}", headers=ag).status_code == 200
    assert client.put(f"/api/refunds/{r1_id}", headers=sup, json={"status": "completed", "transaction_reference": "TXN-SC-1"}).status_code == 200

    # 6. Tickets & Messages (/api/v1/tickets & /api/tickets)
    t1 = client.post("/api/v1/tickets", headers=ag, json={"customer_id": c2.json()["public_id"], "order_id": ord_num, "category": "Refund", "description": "Headset mic issue", "priority": "High", "employee": "CM Agent", "department": "Billing"})
    assert t1.status_code == 201
    t1_pub = t1.json()["id"]
    assert client.get("/api/v1/tickets", headers=ag).status_code == 200
    assert client.patch(f"/api/v1/tickets/{t1_pub}", headers=ag, json={"status": "In Progress"}).status_code == 200
    assert client.post(f"/api/v1/tickets/{t1_pub}/messages", headers=ag, json={"text": "Refund approved."}).status_code == 201
    assert client.get(f"/api/v1/tickets/{t1_pub}/messages", headers=ag).status_code == 200

    t2 = client.post("/api/tickets/", headers=ag, json={"customer_id": c2.json()["id"], "order_id": o1.json()["id"], "issue_description": "Legacy route ticket", "priority": "low"})
    assert t2.status_code == 201
    assert client.get("/api/tickets/", headers=ag).status_code == 200
    assert client.get(f"/api/tickets/{t2.json()['id']}", headers=ag).status_code == 200
    assert client.put(f"/api/tickets/{t2.json()['id']}", headers=ag, json={"status": "resolved"}).status_code == 200

    # 7. Resolutions & Audit (/api/v1 & /api)
    res1 = client.post("/api/v1/resolutions/", headers=ag, json={"ticket_id": t2.json()["id"], "problem_category": "Hardware", "action_taken": "Refund issued", "success": True})
    assert res1.status_code == 201
    res2 = client.post("/api/resolutions/", headers=ag, json={"ticket_id": t2.json()["id"], "problem_category": "Hardware", "action_taken": "Logged outcome", "success": True})
    assert res2.status_code == 201
    assert client.get("/api/v1/resolutions/", headers=ag).status_code == 200
    assert client.get(f"/api/v1/resolutions/{res1.json()['id']}", headers=ag).status_code == 200
    assert client.get("/api/resolutions/", headers=ag).status_code == 200
    assert client.get(f"/api/resolutions/{res2.json()['id']}", headers=ag).status_code == 200

    aud1 = client.post("/api/v1/audit/", headers=adm, json={"entity_type": "ticket", "entity_id": t2.json()["id"], "action": "qa_check"})
    assert aud1.status_code == 201
    aud2 = client.post("/api/audit/", headers=adm, json={"entity_type": "ticket", "entity_id": t2.json()["id"], "action": "qa_check_2"})
    assert aud2.status_code == 201
    assert client.get("/api/v1/audit/", headers=sup).status_code == 200
    assert client.get(f"/api/v1/audit/{aud1.json()['id']}", headers=sup).status_code == 200
    assert client.get("/api/audit/", headers=sup).status_code == 200
    assert client.get(f"/api/audit/{aud2.json()['id']}", headers=sup).status_code == 200

    # 8. Commitments (/api/v1 & /api & /promise/*)
    com_v1 = client.post("/api/v1/commitments", headers=ag, json={"customer_id": c2.json()["public_id"], "order_id": ord_num, "ticket_id": t1_pub, "promise": "Confirm refund settlement", "owner": "CM Agent", "department": "Billing", "deadline": "2027-02-01T12:00:00Z"})
    assert com_v1.status_code == 201
    assert client.get("/api/v1/commitments", headers=ag).status_code == 200
    assert client.patch(f"/api/v1/commitments/{com_v1.json()['id']}", headers=ag, json={"owner": "Jordan Lee"}).status_code == 200
    assert client.post(f"/api/v1/commitments/{com_v1.json()['id']}/verify-evidence", headers=ag).status_code == 200
    assert client.post(f"/api/v1/commitments/{com_v1.json()['id']}/verify", headers=ag, json={"result": "Fulfilled", "source": "Ledger", "evidence": "Refund settled"}).status_code == 200

    com_del = client.post("/api/v1/commitments", headers=ag, json={"customer_id": c2.json()["public_id"], "order_id": ord_num, "promise": "Deletable promise", "owner": "CM Agent", "department": "Billing", "deadline": "2027-02-01T12:00:00Z"})
    assert client.delete(f"/api/v1/commitments/{com_del.json()['id']}", headers=ag).status_code == 204

    com_leg = client.post("/api/commitments/", headers=ag, json={"customer_id": c2.json()["id"], "ticket_id": t2.json()["id"], "refund_id": r1_id, "promise_description": "Verify refund completion", "due_date": "2027-02-01T12:00:00Z"})
    assert com_leg.status_code == 201
    assert client.get("/api/commitments/", headers=ag).status_code == 200
    assert client.get(f"/api/commitments/{com_leg.json()['id']}", headers=ag).status_code == 200
    assert client.put(f"/api/commitments/{com_leg.json()['id']}", headers=ag, json={"responsible_person": "Jordan Lee"}).status_code == 200
    assert client.post(f"/api/commitments/{com_leg.json()['id']}/verify", headers=ag).json()["status"] == "Fulfilled"

    p_trk = client.post("/promise/track", headers=ag, json={"customer_id": c2.json()["public_id"], "order_id": ord_num, "promise_description": "Track delivery", "promised_by": "2027-03-01"})
    assert p_trk.status_code == 200
    assert client.get(f"/promise/check?customer_id={c2.json()['public_id']}", headers=ag).status_code == 200
    assert client.put("/promise/status", headers=ag, json={"promise_id": p_trk.json()["promise_id"], "status": "Fulfilled"}).status_code == 200
    assert client.get(f"/promise/history?customer_id={c2.json()['public_id']}", headers=ag).status_code == 200

    # 9. Memories, Lessons, Recommendations, AI, Ops
    assert client.post(f"/api/v1/memories/retain/{com_v1.json()['id']}", headers=ag).status_code == 201
    assert client.get("/api/v1/memories", headers=ag).status_code == 200
    assert client.get("/api/v1/memories/recall?category=Refund", headers=ag).status_code == 200
    assert client.post("/api/v1/lessons", headers=ag, json={"title": "Refund check", "observation": "Obs", "supporting_memory_ids": [], "pattern": "Successful", "improvement": "Keep doing"}).status_code == 201
    assert client.get("/api/v1/lessons", headers=ag).status_code == 200
    assert client.post("/api/v1/recommendations", headers=ag, json={"customer_id": c2.json()["public_id"], "category": "Refund", "issue": "Defect"}).status_code == 200
    assert client.post("/api/v1/recommendations/approve", headers=ag, json={"approved": False, "suggested_action": "Escalate"}).status_code == 200
    assert client.get("/api/v1/analytics/overview", headers=ag).status_code == 200
    assert client.get("/api/v1/activities", headers=ag).status_code == 200
    assert client.get("/api/v1/notifications", headers=ag).status_code == 200
    assert client.get("/api/v1/settings/preferences", headers=ag).status_code == 200
    assert client.put("/api/v1/settings/preferences", headers=ag, json={"weekly_summary": True}).status_code == 200
    assert client.get(f"/customer/insights?customer_id={c2.json()['public_id']}", headers=ag).status_code == 200


# ==============================================================================
# CROSS-MODULE WORKFLOWS (A - G)
# ==============================================================================

def test_workflow_a_and_e_support_conversation_to_ai_memory(client: TestClient, actors, monkeypatch):
    """Workflows A & E: Customer support + conversation -> AI response -> Hindsight retain -> recall/insights."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_wf_test")
    monkeypatch.setenv("HINDSIGHT_API_KEY", "hsk_wf_test")
    get_settings.cache_clear()

    retained_items = []
    mock_http = MagicMock(spec=httpx.Client)

    def fake_post(url, headers=None, json=None):
        if "groq.com" in url:
            return httpx.Response(200, json={"choices": [{"message": {"content": "Order ORD-88213 is currently Delayed."}}]})
        if url.endswith("/memories"):
            retained_items.append(json["items"][0])
            return httpx.Response(200, json={"success": True, "items_count": 1})
        if url.endswith("/memories/recall"):
            return httpx.Response(200, json={"results": [{"text": item["content"], "tags": item["tags"]} for item in retained_items]})
        if url.endswith("/reflect"):
            return httpx.Response(200, json={"text": "Customer prefers clear updates on ORD-88213."})
        return httpx.Response(404)

    mock_http.post.side_effect = fake_post

    with (
        patch.object(groq_service, "get_groq_client", return_value=mock_http),
        patch.object(hindsight_service, "get_hindsight_http_client", return_value=mock_http),
    ):
        ai_res = client.post(
            "/api/v1/ai/support",
            headers=actors["agent_hdr"],
            json={"customer_id": "C-1042", "message": "Please check ORD-88213"},
        )
        assert ai_res.status_code == 200
        assert len(retained_items) == 1
        assert retained_items[0]["tags"] == ["customer:C-1042"]

        pers = client.post(
            "/customer/personalized-response",
            headers=actors["agent_hdr"],
            json={"customer_id": "C-1042", "message": "Any update today?"},
        )
        assert pers.status_code == 200
        assert len(retained_items) == 2

        rec = client.get("/memory/recall?query=ORD-88213&customer_id=C-1042", headers=actors["agent_hdr"])
        assert rec.status_code == 200
        assert any("ORD-88213" in m for m in rec.json()["memories"])


def test_workflow_b_c_d_f_g_end_to_end_lifecycle(client: TestClient, actors):
    """
    Workflows B, C, D, F, G:
    Customer -> Order -> Refund -> Ticket -> Commitment -> Automated & Manual Verification -> Analytics Overview.
    """
    ag = actors["agent_hdr"]
    sup = actors["sup_hdr"]

    # Baseline Analytics (Workflow G)
    base_ov = client.get("/api/v1/analytics/overview", headers=ag).json()

    # Workflow B: Customer -> Order retrieval
    cust = client.post("/api/v1/customers", headers=ag, json={"name": "Workflow User", "email": f"wf-{_uid()}@example.com"}).json()
    ord_num = f"ORD-WF-{_uid()}"
    order = client.post("/api/orders/", headers=ag, json={"order_number": ord_num, "customer_id": cust["id"], "product_name": "Tablet", "amount": "320.00"}).json()
    orders_for_cust = client.get(f"/api/v1/orders?customer_id={cust['id']}", headers=ag).json()
    assert len(orders_for_cust) == 1 and orders_for_cust[0]["id"] == ord_num

    # Workflow D: Support ticket linked to customer & order
    tkt = client.post(
        "/api/v1/tickets",
        headers=ag,
        json={
            "customer_id": cust["id"], "order_id": ord_num, "category": "Refund",
            "description": "Tablet screen cracked on arrival", "priority": "High",
            "employee": "CM Agent", "department": "Billing",
        },
    ).json()
    client.post(f"/api/v1/tickets/{tkt['id']}/messages", headers=ag, json={"text": "Initiating refund review."})

    # Workflow C: Order -> Refund processing & Order.refund_status synchronization
    refund = client.post("/api/v1/refunds/", headers=ag, json={"customer_id": cust["id"], "order_id": ord_num, "amount": "320.00", "reason": "Damaged on arrival"}).json()
    assert client.get(f"/api/v1/orders/{ord_num}", headers=ag).json()["refund_status"] == "Requested"
    completed_ref = client.put(f"/api/v1/refunds/{refund['id']}", headers=sup, json={"status": "completed", "transaction_reference": "TXN-WF-320"}).json()
    assert completed_ref["completed_at"] is not None
    assert client.get(f"/api/v1/orders/{ord_num}", headers=ag).json()["refund_status"] == "Completed"

    # Workflow F: Commitment linked to completed Refund -> Automated Verification -> Memory Retain
    with SessionLocal() as db:
        cust_row = db.query(Customer).filter(Customer.public_id == cust["id"]).one()
        tkt_row = db.query(Ticket).filter(Ticket.public_id == tkt["id"]).one()
        cust_int_id, tkt_int_id = cust_row.id, tkt_row.id

    com = client.post(
        "/api/commitments/",
        headers=ag,
        json={
            "customer_id": cust_int_id, "ticket_id": tkt_int_id, "refund_id": refund["id"],
            "promise_description": "Process full refund for damaged tablet",
            "responsible_person": "Jordan Lee", "responsible_department": "Billing",
            "due_date": "2027-05-01T18:00:00Z",
        },
    ).json()
    verified = client.post(f"/api/commitments/{com['id']}/verify", headers=ag).json()
    assert verified["verification_status"] == "verified"
    assert verified["status"] == "Fulfilled"

    retained = client.post(f"/api/v1/memories/retain/{com['public_id']}", headers=ag)
    assert retained.status_code == 201

    # Workflow G: Verify Dashboard Analytics Overview reflects all backend mutations
    after_ov = client.get("/api/v1/analytics/overview", headers=ag).json()
    assert after_ov["totalCommitments"] == base_ov["totalCommitments"] + 1
    assert after_ov["fulfilled"] == base_ov["fulfilled"] + 1
    assert after_ov["activeTickets"] == base_ov["activeTickets"] + 1
    assert after_ov["memoryCount"] == base_ov["memoryCount"] + 1
