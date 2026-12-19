from fastapi.testclient import TestClient
from main import app

client=TestClient(app)

def unique_email():
    import uuid
    return f"test-{uuid.uuid4().hex[:8]}@example.com"

def test_health():
    response=client.get("/api/v1/health")
    assert response.status_code==200
    assert response.json()["status"]=="healthy"

def test_register_login_and_me():
    email=unique_email()
    registered=client.post("/api/v1/auth/register",json={"name":"Test Agent","email":email,"password":"Secure123!"})
    assert registered.status_code==200
    token=registered.json()["access_token"]
    me=client.get("/api/v1/auth/me",headers={"Authorization":f"Bearer {token}"})
    assert me.status_code==200
    assert me.json()["email"]==email

def test_protected_unauthorized():
    response=client.get("/api/v1/customers")
    assert response.status_code==401

def test_commitment_crud():
    email=unique_email()
    reg=client.post("/api/v1/auth/register",json={"name":"Commitment Agent","email":email,"password":"Secure123!"})
    token=reg.json()["access_token"]
    headers={"Authorization":f"Bearer {token}"}
    created=client.post("/api/v1/commitments",headers=headers,json={"customer_id":"C-1042","order_id":"ORD-88213","ticket_id":"TKT-5001","promise":"Test synthetic laptop promise","owner":"Test Agent","department":"Logistics","deadline":"Dec 20, 2026 · 6:00 PM"})
    assert created.status_code==201
    commitment=created.json()
    assert commitment["status"]=="Pending"
    verified=client.post(f"/api/v1/commitments/{commitment['id']}/verify",headers=headers,json={"result":"Failed","source":"Synthetic carrier record","evidence":"Synthetic evidence shows no delivery occurred."})
    assert verified.status_code==200
    assert verified.json()["status"]=="Failed"

def test_invalid_commitment():
    email=unique_email()
    reg=client.post("/api/v1/auth/register",json={"name":"Invalid Agent","email":email,"password":"Secure123!"})
    headers={"Authorization":f"Bearer {reg.json()['access_token']}"}
    response=client.post("/api/v1/commitments",headers=headers,json={"customer_id":"missing","order_id":"missing","promise":"x","owner":"A","department":"B","deadline":"soon"})
    assert response.status_code in (404,422)
