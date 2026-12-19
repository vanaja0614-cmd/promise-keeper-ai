import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import ensure_record_access, get_current_user
from app.database import get_db
from app.models import Memory, User
from app.schemas import MemoryOut
from app.services.hindsight_service import recall_memory, retain_memory
from app.services.resolvers import resolve_commitment, resolve_customer

router_v1 = APIRouter()
logger = logging.getLogger(__name__)


def _memory_to_v1(m: Memory) -> dict:
    return {
        "id": m.public_id,
        "customer_id": m.customer.public_id if m.customer else str(m.customer_id),
        "issue": m.issue,
        "category": m.category,
        "action": m.action,
        "department": m.department,
        "resolution_method": m.resolution_method,
        "outcome": m.outcome,
        "relevance": m.relevance,
        "lesson": m.lesson,
        "date": m.date_label,
    }


@router_v1.get("", response_model=list[MemoryOut])
@router_v1.get("/", response_model=list[MemoryOut], include_in_schema=False)
def list_memories(
    customer_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Memory)
    if customer_id:
        customer = resolve_customer(db, customer_id)
        if customer is None:
            return []
        query = query.filter(Memory.customer_id == customer.id)
    return [_memory_to_v1(m) for m in query.order_by(Memory.id).offset(offset).limit(limit).all()]


@router_v1.post("/retain/{commitment_id}", response_model=MemoryOut, status_code=201)
def retain_commitment_memory(
    commitment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    commitment = resolve_commitment(db, commitment_id)
    if commitment is None:
        raise HTTPException(status_code=404, detail="Commitment not found")
    ensure_record_access(commitment.owner_user_id, user)

    if commitment.status not in ("Fulfilled", "Failed") or commitment.verification_status.lower() != "verified":
        raise HTTPException(
            status_code=409,
            detail="Only verified fulfilled or failed commitments may be retained",
        )

    mem_public_id = f"MEM-{commitment.public_id}"
    if db.query(Memory).filter(Memory.public_id == mem_public_id).first():
        raise HTTPException(status_code=409, detail="This commitment has already been retained")

    outcome = "Successful" if commitment.status == "Fulfilled" else "Failed"
    dept = commitment.responsible_department or "Customer Care"
    memory = Memory(
        public_id=mem_public_id,
        customer_id=commitment.customer_id,
        issue=commitment.promise_description,
        category="Refund" if dept == "Billing" else "Delivery Delay",
        action=commitment.promise_description,
        department=dept,
        resolution_method=(
            "Verified successful action"
            if outcome == "Successful"
            else "Repeated promise without supporting evidence"
        ),
        outcome=outcome,
        relevance=84 if outcome == "Successful" else 88,
        lesson=(
            "Retain the verified action pattern."
            if outcome == "Successful"
            else "Avoid repeating this action without changed evidence."
        ),
        date_label=datetime.now(timezone.utc).strftime("%b %d, %Y"),
    )
    db.add(memory)
    db.commit()
    db.refresh(memory)

    try:
        cust_code = commitment.customer.public_id if commitment.customer else str(commitment.customer_id)
        retain_memory(
            customer_id=cust_code,
            content=f"Commitment {commitment.public_id} ({dept}): {commitment.promise_description}. Outcome: {outcome}. Lesson: {memory.lesson}",
            context="Verified commitment retention",
        )
    except Exception:
        logger.warning("Hindsight cloud retain unavailable for %s; stored in SQLite.", mem_public_id)

    return _memory_to_v1(memory)


@router_v1.get("/recall")
def recall_memories(
    category: str = "Delivery Delay",
    department: str | None = None,
    customer_id: str | None = None,
    query_text: str | None = Query(default=None, alias="query"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Memory).filter(Memory.category == category)
    if department:
        query = query.filter(Memory.department == department)
    resolved_cust = None
    if customer_id:
        resolved_cust = resolve_customer(db, customer_id)
        if resolved_cust:
            query = query.filter(Memory.customer_id == resolved_cust.id)
    items = query.order_by(Memory.relevance.desc()).all()

    results = [
        {
            **_memory_to_v1(item),
            "reason": f"Matches {category} and {item.department}; outcome: {item.outcome}",
        }
        for item in items
    ]

    if resolved_cust and query_text:
        try:
            cloud = recall_memory(customer_id=resolved_cust.public_id, query=query_text)
            for hit in getattr(cloud, "results", []):
                results.append(
                    {
                        "id": "HINDSIGHT-CLOUD",
                        "customer_id": resolved_cust.public_id,
                        "issue": query_text,
                        "category": category,
                        "action": getattr(hit, "text", ""),
                        "department": department or "General",
                        "resolution_method": "Hindsight Cloud Recall",
                        "outcome": "Historical",
                        "relevance": 75,
                        "lesson": getattr(hit, "text", ""),
                        "date": datetime.now(timezone.utc).strftime("%b %d, %Y"),
                        "reason": "Semantic match from Hindsight Cloud",
                    }
                )
        except Exception:
            logger.warning("Hindsight cloud recall unavailable during /api/v1/memories/recall.")

    return results
