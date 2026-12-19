import json, os, uuid
from datetime import datetime
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

load_dotenv()
from database import Base, engine, get_db
import models, schemas
from security import create_access_token, get_current_user, hash_password, verify_password
from seed import seed_demo

Base.metadata.create_all(bind=engine)
_db = next(get_db())
try:
    seed_demo(_db)
finally:
    _db.close()
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="PromiseKeeper AI API", version="1.0.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])

@app.exception_handler(Exception)
async def secure_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "An unexpected server error occurred."})

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    try:
        seed_demo(db)
    finally:
        db.close()

@app.get("/api/v1/health")
def health():
    return {"status": "healthy", "database": "connected", "demo_seed": "enabled", "ai": "not_configured", "hindsight": "not_configured"}

@app.post("/api/v1/auth/register", response_model=schemas.TokenOut)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    if db.query(models.User).filter(models.User.email == email).first():
        raise HTTPException(409, "An account with this email already exists")
    user = models.User(name=payload.name, email=email, password_hash=hash_password(payload.password), role="agent")
    db.add(user); db.commit(); db.refresh(user)
    db.add(models.Preference(user_id=user.id)); db.commit()
    return {"access_token": create_access_token(user.email), "token_type": "bearer", "user": user}

@app.post("/api/v1/auth/login", response_model=schemas.TokenOut)
@limiter.limit("5/minute")
def login(request: Request, payload: schemas.LoginCreate, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    user = db.query(models.User).filter(models.User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {"access_token": create_access_token(user.email), "token_type": "bearer", "user": user}

@app.get("/api/v1/auth/me", response_model=schemas.UserOut)
def me(user=Depends(get_current_user)):
    return user

@app.get("/api/v1/customers", response_model=list[schemas.CustomerOut])
def customers(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(models.Customer).all()

@app.get("/api/v1/customers/{customer_id}", response_model=schemas.CustomerOut)
def customer(customer_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    item = db.query(models.Customer).filter(models.Customer.id == customer_id).first()
    if not item:
        raise HTTPException(404, "Customer not found")
    return item

def order_data(order):
    data = {column.name: getattr(order, column.name) for column in order.__table__.columns if column.name != "items"}
    data["items"] = order.items.split("|") if order.items else []
    return data

@app.get("/api/v1/orders", response_model=list[schemas.OrderOut])
def orders(customer_id: str | None = None, db: Session = Depends(get_db), user=Depends(get_current_user)):
    query = db.query(models.Order)
    if customer_id:
        query = query.filter(models.Order.customer_id == customer_id)
    return [order_data(order) for order in query.all()]

@app.get("/api/v1/orders/{order_id}", response_model=schemas.OrderOut)
def order(order_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    item = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not item:
        raise HTTPException(404, "Order not found")
    return order_data(item)

@app.patch("/api/v1/orders/{order_id}")
def update_order(order_id: str, payload: dict, db: Session = Depends(get_db), user=Depends(get_current_user)):
    item = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not item:
        raise HTTPException(404, "Order not found")
    for key in ("refund_status", "replacement_status", "status"):
        if key in payload:
            setattr(item, key, str(payload[key])[:30])
    db.commit(); db.refresh(item)
    return order_data(item)

@app.get("/api/v1/tickets", response_model=list[schemas.TicketOut])
def tickets(customer_id: str | None = None, db: Session = Depends(get_db), user=Depends(get_current_user)):
    query = db.query(models.Ticket)
    if customer_id:
        query = query.filter(models.Ticket.customer_id == customer_id)
    return query.all()

@app.post("/api/v1/tickets", response_model=schemas.TicketOut, status_code=201)
def create_ticket(payload: schemas.TicketCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not db.query(models.Customer).filter(models.Customer.id == payload.customer_id).first():
        raise HTTPException(404, "Customer not found")
    ticket = models.Ticket(id=f"TKT-{5013 + db.query(models.Ticket).count()}", customer_id=payload.customer_id, order_id=payload.order_id, category=payload.category, description=payload.description, priority=payload.priority, employee=payload.employee, department=payload.department, created=datetime.utcnow().strftime("%b %d, %Y · %I:%M %p"), status="Open")
    db.add(ticket); db.commit(); db.refresh(ticket)
    db.add(models.Activity(id=f"ACT-{uuid.uuid4().hex[:12]}", title="Complaint ticket created", detail=f"{ticket.id} · {ticket.category}", time="Just now", tone="brown")); db.commit()
    return ticket

@app.get("/api/v1/tickets/{ticket_id}/messages", response_model=list[schemas.MessageOut])
def messages(ticket_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(models.Message).filter(models.Message.ticket_id == ticket_id).all()

@app.post("/api/v1/tickets/{ticket_id}/messages", response_model=schemas.MessageOut, status_code=201)
def add_message(ticket_id: str, payload: schemas.MessageCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first():
        raise HTTPException(404, "Ticket not found")
    message = models.Message(id=f"MSG-{uuid.uuid4().hex[:12]}", ticket_id=ticket_id, sender="agent", text=payload.text, time=datetime.utcnow().strftime("%I:%M %p"))
    db.add(message); db.commit(); db.refresh(message)
    return message

def history(raw: str):
    try:
        return json.loads(raw)
    except Exception:
        return []

def commitment_data(commitment):
    data = {column.name: getattr(commitment, column.name) for column in commitment.__table__.columns if column.name != "history"}
    data["history"] = history(commitment.history)
    return data

@app.get("/api/v1/commitments", response_model=list[schemas.CommitmentOut])
def commitments(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return [commitment_data(item) for item in db.query(models.Commitment).all()]

@app.post("/api/v1/commitments", response_model=schemas.CommitmentOut, status_code=201)
def create_commitment(payload: schemas.CommitmentCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not db.query(models.Customer).filter(models.Customer.id == payload.customer_id).first():
        raise HTTPException(404, "Customer not found")
    commitment = models.Commitment(id=f"COM-{242 + db.query(models.Commitment).count()}", customer_id=payload.customer_id, order_id=payload.order_id, ticket_id=payload.ticket_id, promise=payload.promise, owner=payload.owner, department=payload.department, deadline=payload.deadline, deadline_date=payload.deadline_date, status="Pending", evidence_status="Not Checked", evidence="No synthetic business record checked yet.", created_at=datetime.utcnow().strftime("%b %d, %Y · %I:%M %p"), history='["Created as Pending"]')
    db.add(commitment); db.commit(); db.refresh(commitment)
    db.add(models.Activity(id=f"ACT-{uuid.uuid4().hex[:12]}", title="New commitment created", detail=f"{commitment.id} · {commitment.promise}", time="Just now", tone="brown")); db.commit()
    return commitment_data(commitment)

@app.patch("/api/v1/commitments/{commitment_id}", response_model=schemas.CommitmentOut)
def update_commitment(commitment_id: str, payload: schemas.CommitmentUpdate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    commitment = db.query(models.Commitment).filter(models.Commitment.id == commitment_id).first()
    if not commitment:
        raise HTTPException(404, "Commitment not found")
    if commitment.status in ("Fulfilled", "Failed", "Insufficient Evidence"):
        raise HTTPException(409, "Verified commitments cannot be edited")
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(commitment, key, value)
    values = history(commitment.history); values.append("Details updated · Just now"); commitment.history = json.dumps(values)
    db.commit(); db.refresh(commitment)
    return commitment_data(commitment)

@app.delete("/api/v1/commitments/{commitment_id}", status_code=204)
def delete_commitment(commitment_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    commitment = db.query(models.Commitment).filter(models.Commitment.id == commitment_id).first()
    if not commitment:
        raise HTTPException(404, "Commitment not found")
    if commitment.status in ("Fulfilled", "Failed"):
        raise HTTPException(409, "Verified commitments cannot be deleted")
    db.delete(commitment); db.commit()

@app.post("/api/v1/commitments/{commitment_id}/verify", response_model=schemas.CommitmentOut)
def verify_commitment(commitment_id: str, payload: schemas.VerifyRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
    commitment = db.query(models.Commitment).filter(models.Commitment.id == commitment_id).first()
    if not commitment:
        raise HTTPException(404, "Commitment not found")
    record = models.Verification(id=f"VER-{uuid.uuid4().hex[:12]}", commitment_id=commitment_id, source=payload.source, result=payload.result, evidence=payload.evidence, timestamp=datetime.utcnow().strftime("%b %d, %Y · %I:%M %p"))
    db.add(record)
    commitment.status = payload.result
    commitment.evidence_status = "Insufficient" if payload.result == "Insufficient Evidence" else "Verified"
    commitment.evidence = payload.evidence
    commitment.evidence_reference = record.id
    commitment.verified_at = record.timestamp
    values = history(commitment.history); values.append(f"Verified as {payload.result} · {record.timestamp}"); commitment.history = json.dumps(values)
    db.commit(); db.refresh(commitment)
    return commitment_data(commitment)

@app.get("/api/v1/memories", response_model=list[schemas.MemoryOut])
def memories(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(models.Memory).all()

@app.post("/api/v1/memories/retain/{commitment_id}", response_model=schemas.MemoryOut, status_code=201)
def retain(commitment_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    commitment = db.query(models.Commitment).filter(models.Commitment.id == commitment_id).first()
    if not commitment:
        raise HTTPException(404, "Commitment not found")
    if commitment.status not in ("Fulfilled", "Failed") or commitment.evidence_status != "Verified":
        raise HTTPException(409, "Only verified fulfilled or failed commitments may be retained")
    existing = db.query(models.Memory).filter(models.Memory.id == f"MEM-{commitment_id}").first()
    if existing:
        raise HTTPException(409, "This commitment has already been retained")
    outcome = "Successful" if commitment.status == "Fulfilled" else "Failed"
    memory = models.Memory(id=f"MEM-{commitment_id}", customer_id=commitment.customer_id, issue=commitment.promise, category="Refund" if commitment.department == "Billing" else "Delivery Delay", action=commitment.promise, department=commitment.department, resolution_method="Verified successful action" if outcome == "Successful" else "Repeated promise without supporting evidence", outcome=outcome, relevance=84 if outcome == "Successful" else 88, lesson="Retain the verified action pattern." if outcome == "Successful" else "Avoid repeating this action without changed evidence.", date=datetime.utcnow().strftime("%b %d, %Y"))
    db.add(memory); db.commit(); db.refresh(memory)
    return memory

@app.get("/api/v1/memories/recall")
def recall(category: str = "Delivery Delay", department: str | None = None, db: Session = Depends(get_db), user=Depends(get_current_user)):
    query = db.query(models.Memory).filter(models.Memory.category == category)
    if department:
        query = query.filter(models.Memory.department == department)
    items = query.order_by(models.Memory.relevance.desc()).all()
    return [{"id": item.id, "customer_id": item.customer_id, "issue": item.issue, "category": item.category, "action": item.action, "department": item.department, "resolution_method": item.resolution_method, "outcome": item.outcome, "relevance": item.relevance, "lesson": item.lesson, "date": item.date, "reason": f"Matches {category} and {item.department}; outcome: {item.outcome}"} for item in items]

@app.get("/api/v1/lessons", response_model=list[schemas.LessonOut])
def lessons(db: Session = Depends(get_db), user=Depends(get_current_user)):
    result=[]
    for item in db.query(models.Lesson).all():
        result.append({"id":item.id,"title":item.title,"observation":item.observation,"supporting_memory_ids":json.loads(item.supporting_memory_ids),"pattern":item.pattern,"improvement":item.improvement,"created":item.created})
    return result

@app.post("/api/v1/lessons", response_model=schemas.LessonOut, status_code=201)
def create_lesson(payload: schemas.LessonCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    item=models.Lesson(id=f"LES-{100+db.query(models.Lesson).count()}",title=payload.title,observation=payload.observation,supporting_memory_ids=json.dumps(payload.supporting_memory_ids),pattern=payload.pattern,improvement=payload.improvement,created=datetime.utcnow().strftime("%b %d, %Y"))
    db.add(item);db.commit();db.refresh(item)
    return {"id":item.id,"title":item.title,"observation":item.observation,"supporting_memory_ids":json.loads(item.supporting_memory_ids),"pattern":item.pattern,"improvement":item.improvement,"created":item.created}

@app.post("/api/v1/recommendations")
def recommend(payload: schemas.RecommendationRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
    recalled=db.query(models.Memory).filter(models.Memory.category==payload.category).order_by(models.Memory.relevance.desc()).all()
    successful=next((m for m in recalled if m.outcome=="Successful"),None)
    failed=next((m for m in recalled if m.outcome=="Failed"),None)
    action="Offer a cross-warehouse replacement only after delivery evidence is confirmed." if successful else "Escalate for evidence review before making a new promise."
    return {"suggested_action":action,"reason":"Recommendation uses available synthetic memory patterns only.","supporting_memories":[m.id for m in recalled[:3]],"successful_memory":successful.id if successful else None,"failed_memory":failed.id if failed else None,"confidence":max([m.relevance for m in recalled[:3]],default=0),"human_approval_required":True}

@app.post("/api/v1/recommendations/approve")
def approve(payload: schemas.ApprovalRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
    db.add(models.Activity(id=f"ACT-{uuid.uuid4().hex[:12]}",title="Recommendation decision",detail="Approved" if payload.approved else "Rejected",time="Just now",tone="green" if payload.approved else "red"));db.commit()
    if not payload.approved:
        return {"approved":False,"commitment":None}
    if not all([payload.customer_id,payload.order_id,payload.owner,payload.department,payload.deadline]):
        raise HTTPException(422,"customer_id, order_id, owner, department and deadline are required")
    commitment=models.Commitment(id=f"COM-{242+db.query(models.Commitment).count()}",customer_id=payload.customer_id,order_id=payload.order_id,promise=payload.suggested_action,owner=payload.owner,department=payload.department,deadline=payload.deadline,status="Pending",evidence_status="Not Checked",evidence="No synthetic business record checked yet.",created_at=datetime.utcnow().strftime("%b %d, %Y · %I:%M %p"),history='["Created from approved recommendation"]')
    db.add(commitment);db.commit();db.refresh(commitment)
    return {"approved":True,"commitment":commitment_data(commitment)}

@app.get("/api/v1/analytics/overview")
def overview(db: Session = Depends(get_db), user=Depends(get_current_user)):
    commitments=db.query(models.Commitment).all();tickets=db.query(models.Ticket).all()
    fulfilled=sum(c.status=="Fulfilled" for c in commitments);failed=sum(c.status=="Failed" for c in commitments);pending=sum(c.status=="Pending" for c in commitments)
    return {"totalCommitments":len(commitments),"fulfilled":fulfilled,"pending":pending,"failed":failed,"overdue":sum(c.status=="Overdue" for c in commitments),"activeTickets":sum(t.status != "Resolved" for t in tickets),"successRate":round(fulfilled/len(commitments)*100) if commitments else 0,"memoryCount":db.query(models.Memory).count()}

@app.get("/api/v1/activities", response_model=list[schemas.ActivityOut])
def activities(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(models.Activity).all()

@app.get("/api/v1/notifications", response_model=list[schemas.NotificationOut])
def notifications(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(models.Notification).all()

@app.get("/api/v1/settings/preferences", response_model=schemas.PreferenceOut)
def preferences(db: Session = Depends(get_db), user=Depends(get_current_user)):
    item=db.query(models.Preference).filter(models.Preference.user_id==user.id).first()
    if not item:
        item=models.Preference(user_id=user.id);db.add(item);db.commit();db.refresh(item)
    return item

@app.put("/api/v1/settings/preferences", response_model=schemas.PreferenceOut)
def update_preferences(payload: schemas.PreferenceUpdate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    item=db.query(models.Preference).filter(models.Preference.user_id==user.id).first()
    if not item:
        item=models.Preference(user_id=user.id);db.add(item)
    for key,value in payload.model_dump(exclude_unset=True).items():
        setattr(item,key,value)
    db.commit();db.refresh(item)
    return item
