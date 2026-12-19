import os
import tempfile
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

_TEMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TEMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB.name}"
os.environ["ENV"] = "test"
os.environ["SEED_DEMO_DATA"] = "true"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.core.security import create_access_token, hash_password, limiter, verify_password  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402


def _uid() -> str:
    return uuid.uuid4().hex[:8]


def _reset_limiter():
    if hasattr(limiter, "reset"):
        limiter.reset()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register_user(client: TestClient, name: str, email: str, password: str) -> dict:
    _reset_limiter()
    res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_argon2_password_hashing_and_never_plaintext():
    pw = "SuperSecurePass99!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert hashed.startswith("$argon2")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_valid_and_invalid_login_and_inactive_user(client: TestClient):
    email = f"valid-{_uid()}@example.com"
    pw = "ValidPassword123!"
    reg = _register_user(client, "Valid Agent", email, pw)
    assert reg["user"]["role"] == "agent"
    assert "password" not in reg["user"]
    assert "password_hash" not in reg["user"]

    _reset_limiter()
    ok = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert ok.status_code == 200
    assert ok.json()["token_type"] == "bearer"

    wrong_pw = client.post("/api/v1/auth/login", json={"email": email, "password": "IncorrectPassword!"})
    assert wrong_pw.status_code == 401

    missing_user = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": pw})
    assert missing_user.status_code == 401

    # Deactivated account cannot log in or use existing token
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.email == email).first()
        u.is_active = False
        db.commit()
    finally:
        db.close()

    _reset_limiter()
    inactive_login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert inactive_login.status_code == 401
    inactive_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"})
    assert inactive_me.status_code == 401


def test_missing_malformed_and_expired_tokens_rejected(client: TestClient):
    protected_endpoints = [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/customers"),
        ("GET", "/api/v1/orders"),
        ("GET", "/api/v1/tickets"),
        ("GET", "/api/v1/commitments"),
        ("GET", "/api/v1/memories"),
        ("GET", "/api/v1/lessons"),
        ("GET", "/api/v1/analytics/overview"),
        ("GET", "/api/v1/settings/preferences"),
        ("GET", "/api/customers/"),
        ("GET", "/api/orders/"),
        ("GET", "/api/refunds/"),
        ("GET", "/api/tickets/"),
        ("GET", "/api/commitments/"),
        ("GET", "/api/audit/"),
        ("GET", "/promise/check?customer_id=C-1042"),
        ("GET", "/promise/history?customer_id=C-1042"),
        ("GET", "/customer/insights?customer_id=C-1042"),
        ("GET", "/database/tables"),
    ]
    for method, path in protected_endpoints:
        assert client.request(method, path).status_code == 401, f"Missing token allowed on {path}"
        assert (
            client.request(method, path, headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401
        ), f"Malformed token allowed on {path}"

    email = f"exp-{_uid()}@example.com"
    _register_user(client, "Expired Tester", email, "Password123!")
    expired_token = create_access_token(email, role="agent", expires_delta=timedelta(seconds=-10))
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert res.status_code == 401
    assert "expired" in res.json()["detail"].lower()


def test_logout_revokes_token_immediately(client: TestClient):
    email = f"logout-{_uid()}@example.com"
    reg = _register_user(client, "Logout Agent", email, "Password123!")
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    out = client.post("/api/v1/auth/logout", headers=headers)
    assert out.status_code == 200

    # Same token must now be rejected on all endpoints
    after_me = client.get("/api/v1/auth/me", headers=headers)
    assert after_me.status_code == 401
    assert "revoked" in after_me.json()["detail"].lower()
    assert client.get("/api/v1/customers", headers=headers).status_code == 401


def test_role_based_restrictions_and_no_client_escalation(client: TestClient):
    # Attempting to pass role="admin" on register must still assign "agent"
    agent_email = f"agent-{_uid()}@example.com"
    _reset_limiter()
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Sneaky User", "email": agent_email, "password": "Password123!", "role": "admin"},
    )
    assert reg.status_code == 200
    assert reg.json()["user"]["role"] == "agent"
    agent_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Agent blocked from supervisor/admin routes
    assert client.get("/api/audit/", headers=agent_hdr).status_code == 403
    assert client.get("/api/v1/audit", headers=agent_hdr).status_code == 403
    assert client.get("/api/v1/auth/users", headers=agent_hdr).status_code == 403
    assert client.get("/database/tables", headers=agent_hdr).status_code == 403
    assert client.get("/health/database", headers=agent_hdr).status_code == 403
    assert client.delete("/api/customers/C-1017", headers=agent_hdr).status_code == 403
    assert client.delete("/api/orders/ORD-88192", headers=agent_hdr).status_code == 403

    # Create supervisor & admin accounts directly in DB (no hardcoded admin password)
    sup_email = f"sup-{_uid()}@example.com"
    adm_email = f"adm-{_uid()}@example.com"
    db = SessionLocal()
    try:
        db.add(User(name="Supervisor", email=sup_email, password_hash=hash_password(uuid.uuid4().hex), role="supervisor"))
        db.add(User(name="Admin", email=adm_email, password_hash=hash_password(uuid.uuid4().hex), role="admin"))
        db.commit()
    finally:
        db.close()

    sup_hdr = {"Authorization": f"Bearer {create_access_token(sup_email, role='supervisor')}"}
    adm_hdr = {"Authorization": f"Bearer {create_access_token(adm_email, role='admin')}"}

    # Supervisor can read audit logs, but cannot access admin-only user/system endpoints
    assert client.get("/api/audit/", headers=sup_hdr).status_code == 200
    assert client.get("/api/v1/auth/users", headers=sup_hdr).status_code == 403
    assert client.get("/database/tables", headers=sup_hdr).status_code == 403

    # Admin can access admin endpoints
    assert client.get("/api/v1/auth/users", headers=adm_hdr).status_code == 200
    assert client.get("/database/tables", headers=adm_hdr).status_code == 200
    assert client.get("/health/database", headers=adm_hdr).status_code == 200


def test_ownership_prevents_accessing_another_users_records(client: TestClient):
    user_a = _register_user(client, "Agent A", f"agenta-{_uid()}@example.com", "Password123!")
    user_b = _register_user(client, "Agent B", f"agentb-{_uid()}@example.com", "Password123!")
    hdr_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # Agent A creates a private customer, ticket, message, and commitment
    cust = client.post(
        "/api/v1/customers",
        headers=hdr_a,
        json={"name": "Private Customer A", "email": f"privcust-{_uid()}@example.com"},
    )
    assert cust.status_code == 201
    cust_id = cust.json()["id"]

    tkt = client.post(
        "/api/v1/tickets",
        headers=hdr_a,
        json={
            "customer_id": cust_id,
            "category": "Billing",
            "description": "Private billing dispute for A",
            "priority": "High",
            "employee": "Agent A",
            "department": "Billing",
        },
    )
    assert tkt.status_code == 201
    tkt_id = tkt.json()["id"]

    com = client.post(
        "/api/v1/commitments",
        headers=hdr_a,
        json={
            "customer_id": cust_id,
            "order_id": "ORD-88213",
            "ticket_id": tkt_id,
            "promise": "Private commitment by Agent A",
            "owner": "Agent A",
            "department": "Billing",
            "deadline": "2027-03-01T12:00:00Z",
        },
    )
    assert com.status_code == 201
    com_id = com.json()["id"]

    # Agent B must NOT see Agent A's private records in list or detail/mutation endpoints
    b_customers = [c["id"] for c in client.get("/api/v1/customers", headers=hdr_b).json()]
    assert cust_id not in b_customers
    assert client.get(f"/api/v1/customers/{cust_id}", headers=hdr_b).status_code == 403
    assert client.put(f"/api/customers/{cust_id}", headers=hdr_b, json={"name": "Hijacked"}).status_code == 403

    b_tickets = [t["id"] for t in client.get("/api/v1/tickets", headers=hdr_b).json()]
    assert tkt_id not in b_tickets
    assert client.get(f"/api/v1/tickets/{tkt_id}/messages", headers=hdr_b).status_code == 403
    assert client.post(f"/api/v1/tickets/{tkt_id}/messages", headers=hdr_b, json={"text": "Intrusion"}).status_code == 403

    b_commitments = [c["id"] for c in client.get("/api/v1/commitments", headers=hdr_b).json()]
    assert com_id not in b_commitments
    assert client.patch(f"/api/v1/commitments/{com_id}", headers=hdr_b, json={"owner": "Agent B"}).status_code == 403
    assert client.delete(f"/api/v1/commitments/{com_id}", headers=hdr_b).status_code == 403
    assert (
        client.post(
            f"/api/v1/commitments/{com_id}/verify",
            headers=hdr_b,
            json={"result": "Fulfilled", "source": "Fake", "evidence": "Unauthorized verify"},
        ).status_code
        == 403
    )
    assert client.get(f"/promise/check?customer_id={cust_id}", headers=hdr_b).status_code == 403
    assert client.get(f"/promise/history?customer_id={cust_id}", headers=hdr_b).status_code == 403
    assert client.post("/api/ai/support", headers=hdr_b, json={"customer_id": cust_id, "message": "Peek"}).status_code == 403


def test_rate_limiting_on_login_and_registration(client: TestClient):
    _reset_limiter()
    for i in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": f"bad{i}"},
        )
        assert res.status_code == 401
    sixth_login = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "bad6"},
    )
    assert sixth_login.status_code == 429

    _reset_limiter()
    for i in range(5):
        res = client.post(
            "/api/v1/auth/register",
            json={"name": f"Rate User {i}", "email": f"rate-{i}-{_uid()}@example.com", "password": "Password123!"},
        )
        assert res.status_code == 200
    sixth_reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Rate User 6", "email": f"rate-6-{_uid()}@example.com", "password": "Password123!"},
    )
    assert sixth_reg.status_code == 429
